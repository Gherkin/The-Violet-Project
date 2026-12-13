//! Integration tests against a real MariaDB loaded with `gameserver/schema.sql`.
//!
//! Set `TVP_TEST_DATABASE_URL` (for example
//! `mysql://root:tibia@127.0.0.1:3307/tibia`). Without it the tests are
//! skipped, unless `TVP_TEST_REQUIRE_DB` is set (CI sets it), in which case
//! they fail. Tests use random names and numbers and never delete data, so
//! they can share one database and run in parallel.

use axum::{
    Router,
    body::Body,
    http::{Method, Request, StatusCode, header},
};
use http_body_util::BodyExt;
use serde_json::{Value, json};
use sqlx::MySqlPool;
use tower::ServiceExt;
use tvp_api::{AppState, router};
use tvp_core::game;

const TOKEN: &str = "test-token-0123456789";

struct Ctx {
    app: Router,
    pool: MySqlPool,
}

async fn ctx() -> Option<Ctx> {
    let url = match std::env::var("TVP_TEST_DATABASE_URL") {
        Ok(u) => u,
        Err(_) => {
            assert!(
                std::env::var_os("TVP_TEST_REQUIRE_DB").is_none(),
                "TVP_TEST_REQUIRE_DB is set but TVP_TEST_DATABASE_URL is not"
            );
            eprintln!("TVP_TEST_DATABASE_URL not set; skipping");
            return None;
        }
    };
    let pool = MySqlPool::connect(&url).await.expect("connect to test db");
    let app = router(AppState {
        pool: pool.clone(),
        admin_token: TOKEN.into(),
    });
    Some(Ctx { app, pool })
}

impl Ctx {
    async fn call(&self, method: Method, uri: &str, body: Option<Value>) -> (StatusCode, Value) {
        self.call_with_token(method, uri, body, Some(TOKEN)).await
    }

    async fn call_with_token(
        &self,
        method: Method,
        uri: &str,
        body: Option<Value>,
        token: Option<&str>,
    ) -> (StatusCode, Value) {
        let mut req = Request::builder().method(method).uri(uri);
        if let Some(t) = token {
            req = req.header(header::AUTHORIZATION, format!("Bearer {t}"));
        }
        let req = match body {
            Some(b) => req
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(b.to_string())),
            None => req.body(Body::empty()),
        }
        .unwrap();
        let resp = self.app.clone().oneshot(req).await.unwrap();
        let status = resp.status();
        let bytes = resp.into_body().collect().await.unwrap().to_bytes();
        let value = if bytes.is_empty() {
            Value::Null
        } else {
            serde_json::from_slice(&bytes)
                .unwrap_or_else(|_| Value::String(String::from_utf8_lossy(&bytes).into_owned()))
        };
        (status, value)
    }

    async fn new_account(&self) -> u32 {
        let (s, v) = self
            .call(
                Method::POST,
                "/api/v1/accounts",
                Some(json!({ "password": "secret-password" })),
            )
            .await;
        assert_eq!(s, StatusCode::CREATED, "{v}");
        v["number"].as_u64().unwrap() as u32
    }

    async fn new_player(&self, account: u32, vocation: u8) -> String {
        let name = random_name();
        let (s, v) = self
            .call(
                Method::POST,
                "/api/v1/players",
                Some(json!({ "account": account, "name": name, "vocation": vocation, "sex": 1 })),
            )
            .await;
        assert_eq!(s, StatusCode::CREATED, "{v}");
        name
    }
}

/// A valid, very likely unused name like "Test Qwhfkzpa".
fn random_name() -> String {
    let nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let mut x = nanos ^ (u128::from(std::process::id()) << 64);
    let mut s = String::from("Test Q");
    for _ in 0..12 {
        s.push(char::from(b'a' + (x % 26) as u8));
        x /= 26;
        x ^= x << 7;
    }
    s
}

fn path(name: &str) -> String {
    format!("/api/v1/players/{}", name.replace(' ', "%20"))
}

#[tokio::test]
async fn health_is_open_and_the_rest_needs_the_token() {
    let Some(c) = ctx().await else { return };

    let (s, _) = c
        .call_with_token(Method::GET, "/api/v1/health", None, None)
        .await;
    assert_eq!(s, StatusCode::OK);

    let (s, v) = c
        .call_with_token(Method::GET, "/api/v1/meta", None, None)
        .await;
    assert_eq!(s, StatusCode::UNAUTHORIZED);
    assert_eq!(v["error"], "unauthorized");

    let (s, _) = c
        .call_with_token(
            Method::GET,
            "/api/v1/meta",
            None,
            Some("wrong-token-0123456789"),
        )
        .await;
    assert_eq!(s, StatusCode::UNAUTHORIZED);

    let (s, v) = c.call(Method::GET, "/api/v1/meta", None).await;
    assert_eq!(s, StatusCode::OK);
    assert_eq!(
        v["vocations"].as_array().unwrap().len(),
        game::VOCATIONS.len()
    );
    assert!(
        v["towns"]
            .as_array()
            .unwrap()
            .iter()
            .any(|t| t["name"] == "Thais")
    );
}

#[tokio::test]
async fn create_and_update_account() {
    let Some(c) = ctx().await else { return };

    let number = c.new_account().await;
    let (stored,): (String,) = sqlx::query_as("SELECT `password` FROM `accounts` WHERE `id` = ?")
        .bind(number)
        .fetch_one(&c.pool)
        .await
        .unwrap();
    assert_eq!(stored, game::password_hash("secret-password"));

    let (s, v) = c
        .call(
            Method::PATCH,
            &format!("/api/v1/accounts/{number}"),
            Some(json!({
                "email": "someone@example.com",
                "type": 4,
                "premium_days_add": 30,
                "password": "another-password"
            })),
        )
        .await;
    assert_eq!(s, StatusCode::OK, "{v}");
    assert_eq!(v["email"], "someone@example.com");
    assert_eq!(v["type"], 4);
    assert!(v["premium_ends_at"].as_u64().unwrap() > 0);

    let (stored,): (String,) = sqlx::query_as("SELECT `password` FROM `accounts` WHERE `id` = ?")
        .bind(number)
        .fetch_one(&c.pool)
        .await
        .unwrap();
    assert_eq!(stored, game::password_hash("another-password"));

    // Explicit number that is taken.
    let (s, v) = c
        .call(
            Method::POST,
            "/api/v1/accounts",
            Some(json!({ "number": number, "password": "secret-password" })),
        )
        .await;
    assert_eq!(s, StatusCode::CONFLICT);
    assert_eq!(v["error"], "account_exists");

    // Bad input.
    let (s, v) = c
        .call(
            Method::POST,
            "/api/v1/accounts",
            Some(json!({ "password": "short" })),
        )
        .await;
    assert_eq!(s, StatusCode::BAD_REQUEST);
    assert_eq!(v["error"], "bad_request");

    let (s, v) = c.call(Method::GET, "/api/v1/accounts/1", None).await;
    assert_eq!(s, StatusCode::NOT_FOUND);
    assert_eq!(v["error"], "account_not_found");

    let (s, v) = c
        .call(
            Method::GET,
            "/api/v1/accounts?email=someone%40example",
            None,
        )
        .await;
    assert_eq!(s, StatusCode::OK);
    assert!(v.as_array().unwrap().iter().any(|a| a["number"] == number));
}

#[tokio::test]
async fn create_player_with_rook_stats() {
    let Some(c) = ctx().await else { return };
    let account = c.new_account().await;
    let name = c.new_player(account, 4).await;

    let (s, v) = c.call(Method::GET, &path(&name), None).await;
    assert_eq!(s, StatusCode::OK, "{v}");
    assert_eq!(v["level"], 8);
    assert_eq!(v["experience"], 4200);
    assert_eq!(v["health_max"], 185);
    assert_eq!(v["mana_max"], 35);
    assert_eq!(v["cap"], 470);
    assert_eq!(v["position"], json!({ "x": 0, "y": 0, "z": 0 }));
    assert_eq!(v["outfit"]["looktype"], 128);
    assert_eq!(v["online"], false);

    // Lookup ignores case.
    let (s, _) = c.call(Method::GET, &path(&name.to_lowercase()), None).await;
    assert_eq!(s, StatusCode::OK);

    // The account lists it.
    let (_, v) = c
        .call(Method::GET, &format!("/api/v1/accounts/{account}"), None)
        .await;
    assert_eq!(v["characters"][0]["name"], name.as_str());

    // No vocation starts at level 1.
    let rook = c.new_player(account, 0).await;
    let (_, v) = c.call(Method::GET, &path(&rook), None).await;
    assert_eq!(v["level"], 1);
    assert_eq!(v["health_max"], 150);
}

#[tokio::test]
async fn create_player_errors() {
    let Some(c) = ctx().await else { return };
    let account = c.new_account().await;
    let name = c.new_player(account, 1).await;

    let cases = [
        (
            json!({ "account": account, "name": name, "vocation": 1, "sex": 0 }),
            StatusCode::CONFLICT,
            "name_taken",
        ),
        (
            json!({ "account": account, "name": "lower case", "vocation": 1, "sex": 0 }),
            StatusCode::BAD_REQUEST,
            "bad_request",
        ),
        (
            json!({ "account": account, "name": random_name(), "vocation": 9, "sex": 0 }),
            StatusCode::BAD_REQUEST,
            "bad_request",
        ),
        (
            json!({ "account": account, "name": random_name(), "vocation": 1, "sex": 0, "town": 999 }),
            StatusCode::BAD_REQUEST,
            "bad_request",
        ),
        (
            json!({ "account": 1, "name": random_name(), "vocation": 1, "sex": 0 }),
            StatusCode::NOT_FOUND,
            "account_not_found",
        ),
    ];
    for (body, status, code) in cases {
        let (s, v) = c
            .call(Method::POST, "/api/v1/players", Some(body.clone()))
            .await;
        assert_eq!(s, status, "{body} -> {v}");
        assert_eq!(v["error"], code, "{body} -> {v}");
    }
}

#[tokio::test]
async fn update_player() {
    let Some(c) = ctx().await else { return };
    let account = c.new_account().await;
    let name = c.new_player(account, 4).await;
    let new_name = random_name();

    let (s, v) = c
        .call(
            Method::PATCH,
            &path(&name),
            Some(json!({
                "name": new_name,
                "level": 50,
                "group": 4,
                "town": 2,
                "position": { "x": 32360, "y": 31782, "z": 7 },
                "skills": { "sword": 70, "shielding": 65 },
                "magic_level": 4,
                "balance": 1000
            })),
        )
        .await;
    assert_eq!(s, StatusCode::OK, "{v}");
    let stats = game::stats_for_level(50, 4).unwrap();
    assert_eq!(v["name"], new_name.as_str());
    assert_eq!(v["level"], 50);
    assert_eq!(v["experience"], game::exp_for_level(50));
    assert_eq!(v["health_max"], stats.health_max);
    assert_eq!(v["health"], stats.health_max);
    assert_eq!(v["group"], 4);
    assert_eq!(v["town"], 2);
    assert_eq!(v["position"]["x"], 32360);
    assert_eq!(v["skills"]["sword"], 70);
    assert_eq!(v["skills"]["axe"], 10);
    assert_eq!(v["magic_level"], 4);
    assert_eq!(v["balance"], 1000);

    let (s, _) = c.call(Method::GET, &path(&name), None).await;
    assert_eq!(s, StatusCode::NOT_FOUND);

    let (s, v) = c
        .call(
            Method::PATCH,
            &path(&new_name),
            Some(json!({ "town": 999 })),
        )
        .await;
    assert_eq!(s, StatusCode::BAD_REQUEST, "{v}");
}

#[tokio::test]
async fn online_player_cannot_be_edited() {
    let Some(c) = ctx().await else { return };
    let account = c.new_account().await;
    let name = c.new_player(account, 3).await;
    let (_, v) = c.call(Method::GET, &path(&name), None).await;
    let id = v["id"].as_u64().unwrap();

    sqlx::query("INSERT INTO `players_online` VALUES (?)")
        .bind(id)
        .execute(&c.pool)
        .await
        .unwrap();

    let (_, v) = c.call(Method::GET, &path(&name), None).await;
    assert_eq!(v["online"], true);
    let (s, v) = c
        .call(Method::PATCH, &path(&name), Some(json!({ "level": 20 })))
        .await;
    assert_eq!(s, StatusCode::CONFLICT, "{v}");
    assert_eq!(v["error"], "player_online");

    // Account edits other than premium still work while a character is online.
    let account_path = format!("/api/v1/accounts/{account}");
    let (s, v) = c
        .call(
            Method::PATCH,
            &account_path,
            Some(json!({ "email": "online@example.com" })),
        )
        .await;
    assert_eq!(s, StatusCode::OK, "{v}");
    for body in [
        json!({ "premium_days_add": 1 }),
        json!({ "premium_ends_at": 0 }),
    ] {
        let (s, v) = c.call(Method::PATCH, &account_path, Some(body)).await;
        assert_eq!(s, StatusCode::CONFLICT, "{v}");
        assert_eq!(v["error"], "account_online");
    }

    sqlx::query("DELETE FROM `players_online` WHERE `player_id` = ?")
        .bind(id)
        .execute(&c.pool)
        .await
        .unwrap();
    let (s, v) = c
        .call(Method::PATCH, &path(&name), Some(json!({ "level": 20 })))
        .await;
    assert_eq!(s, StatusCode::OK, "{v}");
    assert_eq!(v["level"], 20);
}

#[tokio::test]
async fn list_players_by_account_and_name() {
    let Some(c) = ctx().await else { return };
    let account = c.new_account().await;
    let a = c.new_player(account, 1).await;
    let b = c.new_player(account, 2).await;

    let (s, v) = c
        .call(
            Method::GET,
            &format!("/api/v1/players?account={account}"),
            None,
        )
        .await;
    assert_eq!(s, StatusCode::OK);
    let names: Vec<&str> = v
        .as_array()
        .unwrap()
        .iter()
        .map(|p| p["name"].as_str().unwrap())
        .collect();
    assert_eq!(names.len(), 2);
    assert!(names.contains(&a.as_str()) && names.contains(&b.as_str()));

    let suffix = &a[6..];
    let (_, v) = c
        .call(Method::GET, &format!("/api/v1/players?name={suffix}"), None)
        .await;
    assert!(
        v.as_array()
            .unwrap()
            .iter()
            .any(|p| p["name"] == a.as_str())
    );

    let (s, v) = c
        .call(Method::GET, "/api/v1/players?account=notanumber", None)
        .await;
    assert_eq!(s, StatusCode::BAD_REQUEST);
    assert_eq!(v["error"], "bad_request");
}

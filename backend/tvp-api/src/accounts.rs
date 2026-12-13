//! `/api/v1/accounts`.
//!
//! The game server never writes the `accounts` row when a player logs out,
//! so email, password and type can be changed while a character is online.
//! Premium cannot: `Player.addPremiumTime` (`!buypremium`, `/addpremiumdays`)
//! adds to the premium end loaded at login and writes it back, which would
//! drop a change made by the API. Premium changes get 409 `account_online`.
//! The check reads `players_online`, so it misses characters in ghost mode,
//! all characters when `allowClones` is on, and a login racing the request
//! (see "Online players" in `backend/README.md`).

use axum::{
    Json,
    extract::{Path, State},
    http::StatusCode,
};
use rand::RngExt;
use sqlx::{FromRow, MySqlConnection};
use tvp_core::{
    dto::{Account, AccountDetail, AccountQuery, CreateAccount, UpdateAccount},
    game, validate,
};

use crate::{
    AppState,
    error::{ApiError, ApiJson, ApiQuery, ApiResult, check},
    players,
    util::{contains_pattern, is_duplicate, now_unix, page, to_u8, to_u32},
};

const SECONDS_PER_DAY: u64 = 86_400;
/// How many random numbers to try before giving up on a free one.
const RANDOM_NUMBER_TRIES: usize = 20;

#[derive(FromRow)]
struct AccountRow {
    id: i32,
    email: String,
    #[sqlx(rename = "type")]
    account_type: i32,
    premium_ends_at: u32,
    creation: i32,
}

impl From<AccountRow> for Account {
    fn from(r: AccountRow) -> Self {
        Self {
            number: to_u32(r.id),
            email: r.email,
            account_type: to_u8(r.account_type),
            premium_ends_at: u64::from(r.premium_ends_at),
            creation: i64::from(r.creation),
        }
    }
}

fn not_found(number: u32) -> ApiError {
    ApiError::not_found(
        "account_not_found",
        format!("account {number} does not exist"),
    )
}

async fn load(
    conn: &mut MySqlConnection,
    number: u32,
    for_update: bool,
) -> Result<Option<AccountRow>, sqlx::Error> {
    let q = if for_update {
        "SELECT `id`, `email`, `type`, `premium_ends_at`, `creation` FROM `accounts` WHERE `id` = ? FOR UPDATE"
    } else {
        "SELECT `id`, `email`, `type`, `premium_ends_at`, `creation` FROM `accounts` WHERE `id` = ?"
    };
    sqlx::query_as(q).bind(number).fetch_optional(conn).await
}

pub async fn list(
    State(state): State<AppState>,
    ApiQuery(q): ApiQuery<AccountQuery>,
) -> ApiResult<Json<Vec<Account>>> {
    let (limit, offset) = page(q.limit, q.offset);
    let pattern = q.email.as_deref().map(contains_pattern);
    let rows: Vec<AccountRow> = sqlx::query_as(
        "SELECT `id`, `email`, `type`, `premium_ends_at`, `creation` FROM `accounts` \
         WHERE (? IS NULL OR `email` LIKE ?) ORDER BY `id` LIMIT ? OFFSET ?",
    )
    .bind(&pattern)
    .bind(&pattern)
    .bind(limit)
    .bind(offset)
    .fetch_all(&state.pool)
    .await?;
    Ok(Json(rows.into_iter().map(Account::from).collect()))
}

pub async fn show(
    State(state): State<AppState>,
    Path(number): Path<u32>,
) -> ApiResult<Json<AccountDetail>> {
    let mut conn = state.pool.acquire().await?;
    let row = load(&mut conn, number, false)
        .await?
        .ok_or_else(|| not_found(number))?;
    let characters = players::summaries_for_account(&mut conn, number).await?;
    Ok(Json(AccountDetail {
        account: row.into(),
        characters,
    }))
}

pub async fn create(
    State(state): State<AppState>,
    ApiJson(req): ApiJson<CreateAccount>,
) -> ApiResult<(StatusCode, Json<AccountDetail>)> {
    if let Some(n) = req.number {
        check(validate::account_number(n))?;
    }
    check(validate::password(&req.password))?;
    let email = req.email.unwrap_or_default();
    check(validate::email(&email))?;
    let account_type = req.account_type.unwrap_or(1);
    check(validate::account_type(account_type))?;

    let now = now_unix();
    let premium_ends_at = match req.premium_days {
        Some(d) if d > 0 => premium_end(0, now, d),
        _ => 0,
    };
    let hash = game::password_hash(&req.password);
    let creation = i32::try_from(now).unwrap_or(i32::MAX);

    let insert = |number: u32| {
        sqlx::query(
            "INSERT INTO `accounts` (`id`, `password`, `type`, `premium_ends_at`, `email`, `creation`) \
             VALUES (?, ?, ?, ?, ?, ?)",
        )
        .bind(number)
        .bind(&hash)
        .bind(account_type)
        .bind(premium_ends_at)
        .bind(&email)
        .bind(creation)
    };

    let number = match req.number {
        Some(n) => match insert(n).execute(&state.pool).await {
            Ok(_) => n,
            Err(e) if is_duplicate(&e) => {
                return Err(ApiError::conflict(
                    "account_exists",
                    format!("account {n} already exists"),
                ));
            }
            Err(e) => return Err(e.into()),
        },
        None => {
            let mut chosen = None;
            for _ in 0..RANDOM_NUMBER_TRIES {
                let n: u32 = rand::rng().random_range(1_000_000..=9_999_999);
                match insert(n).execute(&state.pool).await {
                    Ok(_) => {
                        chosen = Some(n);
                        break;
                    }
                    Err(e) if is_duplicate(&e) => continue,
                    Err(e) => return Err(e.into()),
                }
            }
            chosen.ok_or_else(|| {
                ApiError::conflict(
                    "no_free_number",
                    "could not find a free account number; give one explicitly",
                )
            })?
        }
    };

    tracing::info!(account = number, "account created");
    let mut conn = state.pool.acquire().await?;
    let row = load(&mut conn, number, false)
        .await?
        .ok_or_else(|| not_found(number))?;
    Ok((
        StatusCode::CREATED,
        Json(AccountDetail {
            account: row.into(),
            characters: Vec::new(),
        }),
    ))
}

pub async fn update(
    State(state): State<AppState>,
    Path(number): Path<u32>,
    ApiJson(req): ApiJson<UpdateAccount>,
) -> ApiResult<Json<AccountDetail>> {
    if let Some(p) = &req.password {
        check(validate::password(p))?;
    }
    if let Some(e) = &req.email {
        check(validate::email(e))?;
    }
    if let Some(t) = req.account_type {
        check(validate::account_type(t))?;
    }
    if let Some(end) = req.premium_ends_at
        && end > u64::from(u32::MAX)
    {
        return Err(ApiError::bad_request("premium_ends_at is too large"));
    }

    let mut tx = state.pool.begin().await?;
    let mut row = load(&mut tx, number, true)
        .await?
        .ok_or_else(|| not_found(number))?;
    let characters = players::summaries_for_account(&mut tx, number).await?;
    let changes_premium = req.premium_ends_at.is_some() || req.premium_days_add.is_some();
    if changes_premium && let Some(c) = characters.iter().find(|c| c.online) {
        return Err(ApiError::conflict(
            "account_online",
            format!(
                "{} is online; premium scripts would overwrite the change. Log them out first.",
                c.name
            ),
        ));
    }

    if let Some(e) = req.email {
        row.email = e;
    }
    if let Some(t) = req.account_type {
        row.account_type = i32::from(t);
    }
    if let Some(end) = req.premium_ends_at {
        row.premium_ends_at = u32::try_from(end).unwrap_or(u32::MAX);
    }
    if let Some(days) = req.premium_days_add {
        row.premium_ends_at = premium_end(u64::from(row.premium_ends_at), now_unix(), days);
    }

    sqlx::query(
        "UPDATE `accounts` SET `email` = ?, `type` = ?, `premium_ends_at` = ? WHERE `id` = ?",
    )
    .bind(&row.email)
    .bind(row.account_type)
    .bind(row.premium_ends_at)
    .bind(number)
    .execute(&mut *tx)
    .await?;
    if let Some(p) = &req.password {
        sqlx::query("UPDATE `accounts` SET `password` = ? WHERE `id` = ?")
            .bind(game::password_hash(p))
            .bind(number)
            .execute(&mut *tx)
            .await?;
    }
    tx.commit().await?;

    tracing::info!(
        account = number,
        password_changed = req.password.is_some(),
        "account updated"
    );
    Ok(Json(AccountDetail {
        account: row.into(),
        characters,
    }))
}

/// Adds `days` to the premium end, counting from now if it has run out.
fn premium_end(current_end: u64, now: u64, days: u32) -> u32 {
    let start = current_end.max(now);
    let end = start.saturating_add(u64::from(days) * SECONDS_PER_DAY);
    u32::try_from(end).unwrap_or(u32::MAX)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn premium_counts_from_now_when_expired() {
        assert_eq!(premium_end(0, 1000, 1), 1000 + 86_400);
        assert_eq!(premium_end(500, 1000, 1), 1000 + 86_400);
    }

    #[test]
    fn premium_extends_running_premium() {
        assert_eq!(premium_end(5000, 1000, 2), 5000 + 2 * 86_400);
    }
}

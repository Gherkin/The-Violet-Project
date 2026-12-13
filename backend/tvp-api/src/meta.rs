use axum::{Json, extract::State};
use tvp_core::{
    dto::{Meta, Named},
    game,
};

use crate::{AppState, error::ApiResult};

pub async fn health(State(state): State<AppState>) -> ApiResult<Json<serde_json::Value>> {
    sqlx::query("SELECT 1").execute(&state.pool).await?;
    Ok(Json(serde_json::json!({ "status": "ok" })))
}

pub async fn get_meta(State(state): State<AppState>) -> ApiResult<Json<Meta>> {
    let towns: Vec<(i32, String)> =
        sqlx::query_as("SELECT `id`, `name` FROM `towns` ORDER BY `id`")
            .fetch_all(&state.pool)
            .await?;

    let named = |t: &[(u8, &str)]| {
        t.iter()
            .map(|(id, name)| Named {
                id: u32::from(*id),
                name: (*name).to_string(),
            })
            .collect()
    };

    Ok(Json(Meta {
        vocations: game::VOCATIONS
            .iter()
            .map(|v| Named {
                id: u32::from(v.id),
                name: v.name.to_string(),
            })
            .collect(),
        groups: named(game::GROUPS),
        account_types: named(game::ACCOUNT_TYPES),
        sexes: named(game::SEXES),
        towns: towns
            .into_iter()
            .map(|(id, name)| Named {
                id: crate::util::to_u32(id),
                name,
            })
            .collect(),
    }))
}

/// True if a town with this id is in the `towns` table.
pub async fn town_exists(conn: &mut sqlx::MySqlConnection, town: u32) -> Result<bool, sqlx::Error> {
    let row: Option<(i32,)> = sqlx::query_as("SELECT `id` FROM `towns` WHERE `id` = ?")
        .bind(town)
        .fetch_optional(conn)
        .await?;
    Ok(row.is_some())
}

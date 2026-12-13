//! HTTP API for the game's accounts and players.
//!
//! It works directly on the game server's MariaDB tables (see
//! `gameserver/schema.sql`). See `backend/README.md` for the endpoints.

mod accounts;
mod auth;
pub mod config;
mod error;
mod meta;
mod players;
mod util;

use std::sync::Arc;

use axum::{Router, middleware, routing::get};
use sqlx::MySqlPool;

#[derive(Clone)]
pub struct AppState {
    pub pool: MySqlPool,
    pub admin_token: Arc<str>,
}

/// All routes. `/api/v1/health` needs no token; everything else does.
pub fn router(state: AppState) -> Router {
    let admin = Router::new()
        .route("/meta", get(meta::get_meta))
        .route("/accounts", get(accounts::list).post(accounts::create))
        .route(
            "/accounts/{number}",
            get(accounts::show).patch(accounts::update),
        )
        .route("/players", get(players::list).post(players::create))
        .route("/players/{name}", get(players::show).patch(players::update))
        .route_layer(middleware::from_fn_with_state(
            state.clone(),
            auth::require_admin,
        ));

    let api = Router::new()
        .route("/health", get(meta::health))
        .merge(admin);

    Router::new().nest("/api/v1", api).with_state(state)
}

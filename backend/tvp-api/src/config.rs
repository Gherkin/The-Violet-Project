//! Settings from environment variables. The database variables have the
//! same names the game server uses (`TVP_MYSQL_*`), so one compose file can
//! set both.

use std::net::SocketAddr;

use sqlx::mysql::MySqlConnectOptions;

pub struct Config {
    pub db: MySqlConnectOptions,
    pub admin_token: String,
    pub bind: SocketAddr,
}

/// Admin tokens shorter than this are refused, to catch placeholders.
pub const MIN_TOKEN_LEN: usize = 16;

impl Config {
    pub fn from_env() -> Result<Self, String> {
        Self::from_lookup(|k| std::env::var(k).ok())
    }

    pub fn from_lookup(get: impl Fn(&str) -> Option<String>) -> Result<Self, String> {
        let var = |k: &str, default: &str| get(k).unwrap_or_else(|| default.to_string());

        let port: u16 = var("TVP_MYSQL_PORT", "3306")
            .parse()
            .map_err(|_| "TVP_MYSQL_PORT is not a port number".to_string())?;
        let db = MySqlConnectOptions::new()
            .host(&var("TVP_MYSQL_HOST", "127.0.0.1"))
            .port(port)
            .username(&var("TVP_MYSQL_USER", "root"))
            .password(&var("TVP_MYSQL_PASS", ""))
            .database(&var("TVP_MYSQL_DATABASE", "tibia"));

        let admin_token = get("TVP_API_ADMIN_TOKEN").ok_or("TVP_API_ADMIN_TOKEN is not set")?;
        if admin_token.len() < MIN_TOKEN_LEN {
            return Err(format!(
                "TVP_API_ADMIN_TOKEN must be at least {MIN_TOKEN_LEN} characters"
            ));
        }

        let bind = var("TVP_API_BIND", "127.0.0.1:8080")
            .parse()
            .map_err(|_| "TVP_API_BIND is not an address like 127.0.0.1:8080".to_string())?;

        Ok(Self {
            db,
            admin_token,
            bind,
        })
    }
}

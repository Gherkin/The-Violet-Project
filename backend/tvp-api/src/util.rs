use std::time::{SystemTime, UNIX_EPOCH};

use tvp_core::dto::{DEFAULT_LIMIT, MAX_LIMIT};

pub fn now_unix() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

/// Clamps a signed database integer into an unsigned API field.
pub fn to_u32(v: i32) -> u32 {
    u32::try_from(v).unwrap_or(0)
}

pub fn to_u16(v: i32) -> u16 {
    u16::try_from(v).unwrap_or(0)
}

pub fn to_u8(v: i32) -> u8 {
    u8::try_from(v).unwrap_or(0)
}

/// Page size and offset for list endpoints.
pub fn page(limit: Option<u32>, offset: Option<u32>) -> (i64, i64) {
    let limit = limit.unwrap_or(DEFAULT_LIMIT).clamp(1, MAX_LIMIT);
    (i64::from(limit), i64::from(offset.unwrap_or(0)))
}

/// A `LIKE` pattern matching `s` anywhere, with `%`, `_` and `\` in `s`
/// taken literally.
pub fn contains_pattern(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('%');
    for c in s.chars() {
        if matches!(c, '%' | '_' | '\\') {
            out.push('\\');
        }
        out.push(c);
    }
    out.push('%');
    out
}

/// True if the error is MySQL "duplicate entry" (a UNIQUE or PRIMARY KEY clash).
pub fn is_duplicate(e: &sqlx::Error) -> bool {
    e.as_database_error()
        .is_some_and(|d| d.is_unique_violation())
}

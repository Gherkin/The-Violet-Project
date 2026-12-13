//! Input checks shared by the API (which enforces them) and the CLI (which
//! uses them to fail early with the same message).

use crate::game;

/// Account numbers are `accounts.id`, a signed `int(11)`.
pub const MAX_ACCOUNT_NUMBER: u32 = i32::MAX as u32;
pub const MIN_PASSWORD_LEN: usize = 8;
pub const MAX_PASSWORD_LEN: usize = 255;
pub const MIN_NAME_LEN: usize = 2;
pub const MAX_NAME_LEN: usize = 29;

pub fn account_number(n: u32) -> Result<(), String> {
    if n == 0 || n > MAX_ACCOUNT_NUMBER {
        return Err(format!(
            "account number must be between 1 and {MAX_ACCOUNT_NUMBER}"
        ));
    }
    Ok(())
}

pub fn password(p: &str) -> Result<(), String> {
    let len = p.chars().count();
    if len < MIN_PASSWORD_LEN {
        return Err(format!(
            "password must be at least {MIN_PASSWORD_LEN} characters"
        ));
    }
    if len > MAX_PASSWORD_LEN {
        return Err(format!(
            "password must be at most {MAX_PASSWORD_LEN} characters"
        ));
    }
    Ok(())
}

/// Empty clears the email. Otherwise it must look like an address.
pub fn email(e: &str) -> Result<(), String> {
    if e.is_empty() {
        return Ok(());
    }
    if e.len() > 255 {
        return Err("email must be at most 255 bytes".into());
    }
    match e.split_once('@') {
        Some((local, domain))
            if !local.is_empty()
                && domain.contains('.')
                && !domain.starts_with('.')
                && !domain.ends_with('.')
                && !e.chars().any(char::is_whitespace) =>
        {
            Ok(())
        }
        _ => Err(format!("'{e}' is not a valid email address")),
    }
}

/// Character names: 2 to 29 characters, ASCII letters, words separated by
/// single spaces, each word starting with a capital letter.
pub fn player_name(name: &str) -> Result<(), String> {
    let len = name.chars().count();
    if !(MIN_NAME_LEN..=MAX_NAME_LEN).contains(&len) {
        return Err(format!(
            "name must be {MIN_NAME_LEN} to {MAX_NAME_LEN} characters"
        ));
    }
    if !name.chars().all(|c| c.is_ascii_alphabetic() || c == ' ') {
        return Err("name may only contain letters and spaces".into());
    }
    for word in name.split(' ') {
        let Some(first) = word.chars().next() else {
            return Err(
                "name must not start or end with a space, or have two spaces in a row".into(),
            );
        };
        if !first.is_ascii_uppercase() {
            return Err(format!(
                "each word must start with a capital letter: '{word}'"
            ));
        }
    }
    Ok(())
}

pub fn level(l: u32) -> Result<(), String> {
    if !(game::MIN_LEVEL..=game::MAX_LEVEL).contains(&l) {
        return Err(format!(
            "level must be between {} and {}",
            game::MIN_LEVEL,
            game::MAX_LEVEL
        ));
    }
    Ok(())
}

pub fn vocation(id: u8) -> Result<(), String> {
    game::vocation(id)
        .map(|_| ())
        .ok_or_else(|| format!("unknown vocation {id}"))
}

pub fn group(id: u8) -> Result<(), String> {
    game::group_name(id)
        .map(|_| ())
        .ok_or_else(|| format!("unknown group {id}"))
}

pub fn account_type(id: u8) -> Result<(), String> {
    game::account_type_name(id)
        .map(|_| ())
        .ok_or_else(|| format!("unknown account type {id}"))
}

pub fn sex(id: u8) -> Result<(), String> {
    game::sex_name(id)
        .map(|_| ())
        .ok_or_else(|| format!("unknown sex {id}"))
}

/// Skill levels: the server starts every skill at 10.
pub fn skill(name: &str, value: u32) -> Result<(), String> {
    if !(10..=1000).contains(&value) {
        return Err(format!("{name} must be between 10 and 1000"));
    }
    Ok(())
}

pub fn magic_level(value: u32) -> Result<(), String> {
    if value > 1000 {
        return Err("magic level must be at most 1000".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names() {
        assert!(player_name("Foo Bar").is_ok());
        assert!(player_name("GM Violet").is_ok());
        assert!(player_name("Ab").is_ok());
        assert!(player_name("foo").is_err());
        assert!(player_name("Foo  Bar").is_err());
        assert!(player_name(" Foo").is_err());
        assert!(player_name("Foo ").is_err());
        assert!(player_name("Foo bar").is_err());
        assert!(player_name("Foo1").is_err());
        assert!(player_name("A").is_err());
        assert!(player_name(&"A".repeat(30)).is_err());
    }

    #[test]
    fn emails() {
        assert!(email("").is_ok());
        assert!(email("a@b.se").is_ok());
        assert!(email("a@b").is_err());
        assert!(email("@b.se").is_err());
        assert!(email("a b@c.se").is_err());
    }

    #[test]
    fn passwords() {
        assert!(password("12345678").is_ok());
        assert!(password("1234567").is_err());
    }

    #[test]
    fn account_numbers() {
        assert!(account_number(1).is_ok());
        assert!(account_number(0).is_err());
        assert!(account_number(MAX_ACCOUNT_NUMBER + 1).is_err());
    }
}

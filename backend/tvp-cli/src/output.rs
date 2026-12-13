//! Plain-text output of API results.

use std::time::{SystemTime, UNIX_EPOCH};

use tvp_core::{
    dto::{Account, AccountDetail, Meta, Player, PlayerSummary},
    game,
};

pub fn now_unix() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

/// Prints rows as left-aligned columns under a header.
pub fn table(header: &[&str], rows: &[Vec<String>]) {
    let mut widths: Vec<usize> = header.iter().map(|h| h.len()).collect();
    for row in rows {
        for (i, cell) in row.iter().enumerate() {
            widths[i] = widths[i].max(cell.chars().count());
        }
    }
    let line = |cells: Vec<String>| {
        let mut s = String::new();
        for (i, c) in cells.iter().enumerate() {
            if i + 1 == cells.len() {
                s.push_str(c);
            } else {
                s.push_str(&format!("{c:<w$}  ", w = widths[i]));
            }
        }
        println!("{}", s.trim_end());
    };
    line(header.iter().map(|h| (*h).to_string()).collect());
    for row in rows {
        line(row.clone());
    }
}

fn fields(pairs: &[(&str, String)]) {
    let w = pairs.iter().map(|(k, _)| k.len()).max().unwrap_or(0);
    for (k, v) in pairs {
        println!("{k:<w$}  {v}");
    }
}

pub fn vocation_name(id: u8) -> String {
    game::vocation(id).map_or_else(|| format!("? ({id})"), |v| v.name.to_string())
}

fn named(name: Option<&str>, id: u8) -> String {
    name.map_or_else(|| format!("? ({id})"), str::to_string)
}

/// "2027-01-12 (30 days left)", "expired 2026-11-01" or "none".
pub fn premium(end: u64) -> String {
    if end == 0 {
        return "none".into();
    }
    let now = now_unix();
    if end <= now {
        return format!("expired {}", date(end));
    }
    let days = (end - now).div_ceil(86_400);
    format!("until {} ({days} days left)", date(end))
}

/// A unix time as a UTC date, YYYY-MM-DD.
pub fn date(unix: u64) -> String {
    // Howard Hinnant's civil_from_days.
    let z = (unix / 86_400) as i64 + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let y = yoe + era * 400 + i64::from(m <= 2);
    format!("{y:04}-{m:02}-{d:02}")
}

pub fn account_list(accounts: &[Account]) {
    let rows: Vec<Vec<String>> = accounts
        .iter()
        .map(|a| {
            vec![
                a.number.to_string(),
                named(game::account_type_name(a.account_type), a.account_type),
                premium(a.premium_ends_at),
                a.email.clone(),
            ]
        })
        .collect();
    table(&["NUMBER", "TYPE", "PREMIUM", "EMAIL"], &rows);
}

pub fn account_detail(a: &AccountDetail) {
    let acc = &a.account;
    fields(&[
        ("Account", acc.number.to_string()),
        (
            "Type",
            named(game::account_type_name(acc.account_type), acc.account_type),
        ),
        (
            "Email",
            if acc.email.is_empty() {
                "-".into()
            } else {
                acc.email.clone()
            },
        ),
        ("Premium", premium(acc.premium_ends_at)),
        (
            "Created",
            if acc.creation > 0 {
                date(acc.creation as u64)
            } else {
                "-".into()
            },
        ),
    ]);
    println!();
    if a.characters.is_empty() {
        println!("No characters.");
    } else {
        player_list(&a.characters);
    }
}

pub fn player_list(players: &[PlayerSummary]) {
    let rows: Vec<Vec<String>> = players
        .iter()
        .map(|p| {
            vec![
                p.name.clone(),
                p.level.to_string(),
                vocation_name(p.vocation),
                named(game::group_name(p.group), p.group),
                p.account.to_string(),
                if p.online {
                    "online".into()
                } else {
                    String::new()
                },
            ]
        })
        .collect();
    table(
        &["NAME", "LEVEL", "VOCATION", "GROUP", "ACCOUNT", ""],
        &rows,
    );
}

pub fn player_detail(p: &Player, meta: Option<&Meta>) {
    let town = meta
        .and_then(|m| m.towns.iter().find(|t| t.id == p.town))
        .map_or_else(|| p.town.to_string(), |t| format!("{} ({})", t.name, t.id));
    let pos = if p.position.x == 0 && p.position.y == 0 && p.position.z == 0 {
        "temple (0,0,0)".to_string()
    } else {
        format!("{},{},{}", p.position.x, p.position.y, p.position.z)
    };
    let s = &p.skills;
    fields(&[
        ("Name", p.name.clone()),
        (
            "Status",
            if p.online {
                "online".into()
            } else {
                "offline".into()
            },
        ),
        ("Account", p.account.to_string()),
        ("Group", named(game::group_name(p.group), p.group)),
        ("Vocation", vocation_name(p.vocation)),
        ("Sex", named(game::sex_name(p.sex), p.sex)),
        ("Level", format!("{} ({} exp)", p.level, p.experience)),
        ("Health", format!("{}/{}", p.health, p.health_max)),
        ("Mana", format!("{}/{}", p.mana, p.mana_max)),
        ("Magic level", p.magic_level.to_string()),
        ("Capacity", format!("{} oz", p.cap)),
        ("Soul", p.soul.to_string()),
        ("Town", town),
        ("Position", pos),
        (
            "Skills",
            format!(
                "fist {}  club {}  sword {}  axe {}  dist {}  shielding {}  fishing {}",
                s.fist, s.club, s.sword, s.axe, s.dist, s.shielding, s.fishing
            ),
        ),
        ("Bank", format!("{} gp", p.balance)),
        (
            "Last login",
            if p.last_login > 0 {
                date(p.last_login)
            } else {
                "never".into()
            },
        ),
    ]);
}

pub fn meta(m: &Meta) {
    let section = |title: &str, items: &[tvp_core::dto::Named]| {
        println!("{title}:");
        for i in items {
            println!("  {:>3}  {}", i.id, i.name);
        }
    };
    section("Vocations", &m.vocations);
    section("Groups", &m.groups);
    section("Account types", &m.account_types);
    section("Sexes", &m.sexes);
    section("Towns", &m.towns);
}

#[cfg(test)]
mod tests {
    use super::date;

    #[test]
    fn dates() {
        assert_eq!(date(0), "1970-01-01");
        assert_eq!(date(951_782_400), "2000-02-29");
        assert_eq!(date(1_797_158_715), "2026-12-13");
    }
}

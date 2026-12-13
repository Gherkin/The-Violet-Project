//! Game rules copied from the C++ server in `gameserver/`.

use sha1::{Digest, Sha1};

/// One row of `gameserver/data/XML/vocations.xml`.
///
/// A unit test checks this table against the XML file.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Vocation {
    pub id: u8,
    pub name: &'static str,
    pub gain_hp: u32,
    pub gain_mana: u32,
    /// Capacity gained per level, in oz. The `cap` column is in oz too
    /// (`IOLoginData` multiplies it by 100 on load and divides on save).
    pub gain_cap: u32,
    pub soul_max: u32,
    pub from_voc: u8,
}

const fn voc(
    id: u8,
    name: &'static str,
    gain_hp: u32,
    gain_mana: u32,
    gain_cap: u32,
    soul_max: u32,
    from_voc: u8,
) -> Vocation {
    Vocation {
        id,
        name,
        gain_hp,
        gain_mana,
        gain_cap,
        soul_max,
        from_voc,
    }
}

pub const VOCATIONS: &[Vocation] = &[
    voc(0, "None", 5, 5, 10, 100, 0),
    voc(1, "Sorcerer", 5, 30, 10, 100, 1),
    voc(2, "Druid", 5, 30, 10, 100, 2),
    voc(3, "Paladin", 10, 15, 20, 100, 3),
    voc(4, "Knight", 15, 5, 25, 100, 4),
    voc(5, "Master Sorcerer", 5, 30, 10, 200, 1),
    voc(6, "Elder Druid", 5, 30, 10, 200, 2),
    voc(7, "Royal Paladin", 10, 15, 20, 200, 3),
    voc(8, "Elite Knight", 15, 5, 25, 200, 4),
];

pub fn vocation(id: u8) -> Option<&'static Vocation> {
    VOCATIONS.iter().find(|v| v.id == id)
}

/// Groups from `gameserver/data/XML/groups.xml`, stored in `players.group_id`.
pub const GROUPS: &[(u8, &str)] = &[
    (1, "player"),
    (2, "tutor"),
    (3, "senior tutor"),
    (4, "gamemaster"),
    (5, "community manager"),
    (6, "god"),
];

/// `AccountType_t` from `gameserver/src/enums.h`, stored in `accounts.type`.
pub const ACCOUNT_TYPES: &[(u8, &str)] = &[
    (1, "normal"),
    (2, "tutor"),
    (3, "senior tutor"),
    (4, "gamemaster"),
    (5, "community manager"),
    (6, "god"),
];

/// `PlayerSex_t` from `gameserver/src/enums.h`, stored in `players.sex`.
pub const SEXES: &[(u8, &str)] = &[(0, "female"), (1, "male")];

pub fn group_name(id: u8) -> Option<&'static str> {
    lookup_name(GROUPS, id)
}

pub fn account_type_name(id: u8) -> Option<&'static str> {
    lookup_name(ACCOUNT_TYPES, id)
}

pub fn sex_name(id: u8) -> Option<&'static str> {
    lookup_name(SEXES, id)
}

fn lookup_name(table: &[(u8, &'static str)], id: u8) -> Option<&'static str> {
    table.iter().find(|(i, _)| *i == id).map(|(_, n)| *n)
}

/// Finds an id in a table by its id ("4") or its name, ignoring case and
/// treating '_' and '-' as spaces ("gamemaster", "senior_tutor").
pub fn parse_named(table: &[(u8, &str)], input: &str) -> Option<u8> {
    if let Ok(id) = input.parse::<u8>() {
        return table.iter().any(|(i, _)| *i == id).then_some(id);
    }
    let wanted = normalize(input);
    table
        .iter()
        .find(|(_, name)| normalize(name) == wanted)
        .map(|(id, _)| *id)
}

/// Like [`parse_named`], for vocations.
pub fn parse_vocation(input: &str) -> Option<u8> {
    let table: Vec<(u8, &str)> = VOCATIONS.iter().map(|v| (v.id, v.name)).collect();
    parse_named(&table, input)
}

fn normalize(s: &str) -> String {
    s.trim()
        .chars()
        .map(|c| if c == '_' || c == '-' { ' ' } else { c })
        .collect::<String>()
        .to_lowercase()
}

/// Look type of the citizen outfit for each sex (`data/XML/outfits.xml`).
pub fn default_looktype(sex: u8) -> u16 {
    if sex == 1 { 128 } else { 136 }
}

/// Head, body, legs and feet colours of a new character (the values Znote
/// AAC uses in `znote/htdocs/config.php`).
pub const DEFAULT_OUTFIT_COLORS: [u8; 4] = [78, 68, 58, 76];

/// The same outfit for the other sex. The basic outfits are 128–134 (male)
/// and 136–142 (female), in the same order (`data/XML/outfits.xml`).
/// Other look types (GM outfits, monsters) are kept.
pub fn looktype_for_sex(looktype: u16, sex: u8) -> u16 {
    match (looktype, sex) {
        (136..=142, 1) => looktype - 8,
        (128..=134, 0) => looktype + 8,
        _ => looktype,
    }
}

pub const MIN_LEVEL: u32 = 1;
/// A limit to catch typos. The server allows more.
pub const MAX_LEVEL: u32 = 2000;

/// Experience needed for a level: `Player::getExpForLevel` in
/// `gameserver/src/player.h`. The C++ code relies on unsigned wrap-around
/// for low levels; signed math gives the same result.
pub fn exp_for_level(level: u32) -> u64 {
    let lv = i128::from(level);
    let v = (((lv - 6) * lv + 17) * lv - 12) / 6 * 100;
    v as u64
}

/// Maximum health, mana and capacity for a level and vocation.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct LevelStats {
    pub health_max: u32,
    pub mana_max: u32,
    /// In oz, as stored in `players.cap`.
    pub cap: u32,
}

/// Level 1 values: the column defaults of `players` in `schema.sql`.
pub const LEVEL_ONE: LevelStats = LevelStats {
    health_max: 150,
    mana_max: 0,
    cap: 400,
};

/// The level up to which a character normally has no vocation.
pub const ROOK_LEVEL: u32 = 8;

/// Stats of a character that played without vocation up to level 8 and with
/// `vocation_id` after that, the normal path in 7.72.
///
/// Each level-up adds the gains of the vocation the character had at that
/// moment, as `Player::addExperience` in `gameserver/src/player.cpp` does.
/// That function also has a special case (+5 mana when leaving level 6 with
/// a mana gain above 15). On this path level 6 always uses the no-vocation
/// gain of 5, so the special case never applies here.
pub fn stats_for_level(level: u32, vocation_id: u8) -> Option<LevelStats> {
    let main = vocation(vocation_id)?;
    let none = vocation(0)?;
    let mut s = LEVEL_ONE;
    for from in 1..level {
        let v = if from < ROOK_LEVEL { none } else { main };
        s.health_max += v.gain_hp;
        s.mana_max += v.gain_mana;
        s.cap += v.gain_cap;
    }
    Some(s)
}

/// The password hash the server compares with `accounts.password`:
/// lowercase hex SHA1, no salt (`transformToSHA1` in `gameserver/src/tools.cpp`).
pub fn password_hash(password: &str) -> String {
    let digest = Sha1::digest(password.as_bytes());
    digest.iter().map(|b| format!("{b:02x}")).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exp_matches_server_formula() {
        assert_eq!(exp_for_level(1), 0);
        assert_eq!(exp_for_level(2), 100);
        assert_eq!(exp_for_level(8), 4200);
        assert_eq!(exp_for_level(100), 15_694_800);
    }

    #[test]
    fn level_8_is_classic_rook_stats() {
        let s = stats_for_level(8, 4).unwrap();
        assert_eq!(
            s,
            LevelStats {
                health_max: 185,
                mana_max: 35,
                cap: 470
            }
        );
    }

    #[test]
    fn vocation_gains_start_after_level_8() {
        let s = stats_for_level(10, 4).unwrap();
        assert_eq!(s.health_max, 185 + 2 * 15);
        assert_eq!(s.mana_max, 35 + 2 * 5);
        assert_eq!(s.cap, 470 + 2 * 25);
    }

    #[test]
    fn password_hash_matches_seed_account() {
        // schema.sql seeds account 1234567 with this hash; it is SHA1("tibia").
        assert_eq!(
            password_hash("tibia"),
            "41da8bef22aaef9d7c5821fa0f0de7cccc4dda4d"
        );
    }

    #[test]
    fn parse_named_accepts_ids_and_names() {
        assert_eq!(parse_named(GROUPS, "4"), Some(4));
        assert_eq!(parse_named(GROUPS, "GameMaster"), Some(4));
        assert_eq!(parse_named(GROUPS, "senior_tutor"), Some(3));
        assert_eq!(parse_named(GROUPS, "9"), None);
        assert_eq!(parse_vocation("elite-knight"), Some(8));
    }

    /// Checks [`VOCATIONS`] against the server's vocations.xml.
    #[test]
    fn vocations_match_server_xml() {
        let path = concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../gameserver/data/XML/vocations.xml"
        );
        let text = std::fs::read_to_string(path).expect("read vocations.xml");
        let doc = roxmltree::Document::parse(&text).expect("parse vocations.xml");
        let mut seen = 0;
        for node in doc.descendants().filter(|n| n.has_tag_name("vocation")) {
            let attr = |name: &str| node.attribute(name).unwrap_or_else(|| panic!("{name}"));
            let num = |name: &str| attr(name).parse::<u32>().unwrap();
            let id = attr("id").parse::<u8>().unwrap();
            let v = vocation(id).unwrap_or_else(|| panic!("vocation {id} missing in VOCATIONS"));
            assert_eq!(v.name, attr("name"), "vocation {id} name");
            assert_eq!(v.gain_hp, num("gainhp"), "vocation {id} gainhp");
            assert_eq!(v.gain_mana, num("gainmana"), "vocation {id} gainmana");
            assert_eq!(v.gain_cap, num("gaincap"), "vocation {id} gaincap");
            assert_eq!(v.soul_max, num("soulmax"), "vocation {id} soulmax");
            assert_eq!(
                u32::from(v.from_voc),
                num("fromvoc"),
                "vocation {id} fromvoc"
            );
            seen += 1;
        }
        assert_eq!(seen, VOCATIONS.len(), "vocation count");
    }
}

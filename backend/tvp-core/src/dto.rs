//! JSON request and response bodies of the HTTP API (`/api/v1`).
//!
//! Ids (vocation, group, account type, sex, town) are sent as numbers, the
//! same values the database stores. `GET /api/v1/meta` lists their names.

use serde::{Deserialize, Serialize};

/// Body of every error response.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ErrorBody {
    /// Stable machine-readable code, for example `player_online`.
    pub error: String,
    pub message: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Named {
    pub id: u32,
    pub name: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Meta {
    pub vocations: Vec<Named>,
    pub groups: Vec<Named>,
    pub account_types: Vec<Named>,
    pub sexes: Vec<Named>,
    pub towns: Vec<Named>,
}

// ---------------------------------------------------------------- accounts

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Account {
    /// The account number players log in with (`accounts.id`).
    pub number: u32,
    pub email: String,
    #[serde(rename = "type")]
    pub account_type: u8,
    /// Unix time; 0 or a past time means no premium.
    pub premium_ends_at: u64,
    /// Unix time the account was created; 0 if unknown.
    pub creation: i64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AccountDetail {
    #[serde(flatten)]
    pub account: Account,
    pub characters: Vec<PlayerSummary>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct CreateAccount {
    /// Leave out to get a random unused 7-digit number.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub number: Option<u32>,
    pub password: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub email: Option<String>,
    /// Defaults to 1 (normal).
    #[serde(default, rename = "type", skip_serializing_if = "Option::is_none")]
    pub account_type: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub premium_days: Option<u32>,
}

/// Fields left out are not changed.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct UpdateAccount {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub password: Option<String>,
    /// An empty string clears the email.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub email: Option<String>,
    #[serde(default, rename = "type", skip_serializing_if = "Option::is_none")]
    pub account_type: Option<u8>,
    /// Adds days to the current premium, or to now if it has run out.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub premium_days_add: Option<u32>,
    /// Sets the end time directly (unix time). 0 removes premium.
    /// Applied before `premium_days_add` if both are given.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub premium_ends_at: Option<u64>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct AccountQuery {
    /// Substring match on the email.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub email: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub limit: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub offset: Option<u32>,
}

// ----------------------------------------------------------------- players

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PlayerSummary {
    pub id: u32,
    pub name: String,
    pub account: u32,
    pub level: u32,
    pub vocation: u8,
    pub group: u8,
    pub online: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct Position {
    pub x: u16,
    pub y: u16,
    pub z: u8,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct Skills {
    pub fist: u32,
    pub club: u32,
    pub sword: u32,
    pub axe: u32,
    pub dist: u32,
    pub shielding: u32,
    pub fishing: u32,
}

/// Skill names as used in JSON and on the command line.
pub const SKILL_NAMES: &[&str] = &[
    "fist",
    "club",
    "sword",
    "axe",
    "dist",
    "shielding",
    "fishing",
];

#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct Outfit {
    pub looktype: u16,
    pub head: u8,
    pub body: u8,
    pub legs: u8,
    pub feet: u8,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Player {
    pub id: u32,
    pub name: String,
    pub account: u32,
    pub group: u8,
    pub vocation: u8,
    pub sex: u8,
    pub level: u32,
    pub experience: u64,
    pub health: u32,
    pub health_max: u32,
    pub mana: u32,
    pub mana_max: u32,
    pub magic_level: u32,
    pub soul: u32,
    /// In oz.
    pub cap: u32,
    pub town: u32,
    /// 0,0,0 means the temple of `town` at next login.
    pub position: Position,
    pub skills: Skills,
    pub outfit: Outfit,
    /// Gold in the bank.
    pub balance: u64,
    pub stamina_minutes: u32,
    pub last_login: u64,
    pub online: bool,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct CreatePlayer {
    pub account: u32,
    pub name: String,
    pub vocation: u8,
    pub sex: u8,
    /// Defaults to 1.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub town: Option<u32>,
    /// Defaults to 8, or 1 for no vocation.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub level: Option<u32>,
}

/// Skills to change; others are kept.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct SkillsPatch {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub fist: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub club: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub sword: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub axe: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dist: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub shielding: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub fishing: Option<u32>,
}

impl SkillsPatch {
    /// Sets one skill by name; returns false for an unknown name.
    pub fn set(&mut self, name: &str, value: u32) -> bool {
        let slot = match name {
            "fist" => &mut self.fist,
            "club" => &mut self.club,
            "sword" => &mut self.sword,
            "axe" => &mut self.axe,
            "dist" | "distance" => &mut self.dist,
            "shielding" | "shield" => &mut self.shielding,
            "fishing" => &mut self.fishing,
            _ => return false,
        };
        *slot = Some(value);
        true
    }

    /// The changed skills as (name, value).
    pub fn entries(&self) -> Vec<(&'static str, u32)> {
        [
            ("fist", self.fist),
            ("club", self.club),
            ("sword", self.sword),
            ("axe", self.axe),
            ("dist", self.dist),
            ("shielding", self.shielding),
            ("fishing", self.fishing),
        ]
        .into_iter()
        .filter_map(|(n, v)| v.map(|v| (n, v)))
        .collect()
    }
}

/// Fields left out are not changed. Refused while the player is online.
///
/// Changing `level` or `vocation` also sets experience to the start of the
/// level and recomputes max health, max mana and capacity. Changing a skill
/// or the magic level resets its progress towards the next level.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct UpdatePlayer {
    /// New name.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub name: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub level: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub vocation: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub group: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub sex: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub town: Option<u32>,
    /// 0,0,0 sends the player to the temple of their town.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub position: Option<Position>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub skills: Option<SkillsPatch>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub magic_level: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub balance: Option<u64>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct PlayerQuery {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub account: Option<u32>,
    /// Substring match on the name.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub name: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub limit: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub offset: Option<u32>,
}

/// Default and maximum page size of list endpoints.
pub const DEFAULT_LIMIT: u32 = 100;
pub const MAX_LIMIT: u32 = 1000;

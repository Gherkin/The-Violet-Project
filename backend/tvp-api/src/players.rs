//! `/api/v1/players`.
//!
//! The game server keeps an online player in memory and writes the whole
//! `players` row when the player logs out, so any database edit made while
//! the player is online is lost. Edits are therefore refused while the
//! player is in `players_online`. That table is only kept up to date with
//! `allowClones = false` in config.lua (the default), and a player in ghost
//! mode is removed from it while still online (see "Online players" in
//! `backend/README.md`).

use axum::{
    Json,
    extract::{Path, State},
    http::StatusCode,
};
use sqlx::{FromRow, MySqlConnection};
use tvp_core::{
    dto::{
        CreatePlayer, Outfit, Player, PlayerQuery, PlayerSummary, Position, Skills, UpdatePlayer,
    },
    game, validate,
};

use crate::{
    AppState,
    error::{ApiError, ApiJson, ApiQuery, ApiResult, check},
    meta::town_exists,
    util::{contains_pattern, is_duplicate, page, to_u8, to_u16, to_u32},
};

/// A `players` row with the columns the API reads or writes. Field types
/// match the column types in `gameserver/schema.sql`, as sqlx requires.
#[derive(FromRow, Clone)]
struct PlayerRow {
    id: i32,
    name: String,
    account_id: i32,
    group_id: i32,
    level: i32,
    vocation: i32,
    health: i32,
    healthmax: i32,
    experience: u64,
    lookbody: i32,
    lookfeet: i32,
    lookhead: i32,
    looklegs: i32,
    looktype: i32,
    maglevel: i32,
    mana: i32,
    manamax: i32,
    manaspent: u64,
    soul: u32,
    town_id: i32,
    posx: i32,
    posy: i32,
    posz: i32,
    cap: i32,
    sex: i32,
    lastlogin: u64,
    balance: u64,
    stamina: u16,
    skill_fist: u32,
    skill_fist_tries: u64,
    skill_club: u32,
    skill_club_tries: u64,
    skill_sword: u32,
    skill_sword_tries: u64,
    skill_axe: u32,
    skill_axe_tries: u64,
    skill_dist: u32,
    skill_dist_tries: u64,
    skill_shielding: u32,
    skill_shielding_tries: u64,
    skill_fishing: u32,
    skill_fishing_tries: u64,
    /// 1 if the player is in `players_online`.
    online: i64,
}

const COLUMNS: &str = "p.`id`, p.`name`, p.`account_id`, p.`group_id`, p.`level`, p.`vocation`, \
    p.`health`, p.`healthmax`, p.`experience`, p.`lookbody`, p.`lookfeet`, p.`lookhead`, \
    p.`looklegs`, p.`looktype`, p.`maglevel`, p.`mana`, p.`manamax`, p.`manaspent`, p.`soul`, \
    p.`town_id`, p.`posx`, p.`posy`, p.`posz`, p.`cap`, p.`sex`, p.`lastlogin`, p.`balance`, \
    p.`stamina`, p.`skill_fist`, p.`skill_fist_tries`, p.`skill_club`, p.`skill_club_tries`, \
    p.`skill_sword`, p.`skill_sword_tries`, p.`skill_axe`, p.`skill_axe_tries`, p.`skill_dist`, \
    p.`skill_dist_tries`, p.`skill_shielding`, p.`skill_shielding_tries`, p.`skill_fishing`, \
    p.`skill_fishing_tries`, CAST(po.`player_id` IS NOT NULL AS SIGNED) AS `online`";

const FROM: &str =
    "FROM `players` AS p LEFT JOIN `players_online` AS po ON po.`player_id` = p.`id`";

impl From<PlayerRow> for Player {
    fn from(r: PlayerRow) -> Self {
        Self {
            id: to_u32(r.id),
            name: r.name,
            account: to_u32(r.account_id),
            group: to_u8(r.group_id),
            vocation: to_u8(r.vocation),
            sex: to_u8(r.sex),
            level: to_u32(r.level),
            experience: r.experience,
            health: to_u32(r.health),
            health_max: to_u32(r.healthmax),
            mana: to_u32(r.mana),
            mana_max: to_u32(r.manamax),
            magic_level: to_u32(r.maglevel),
            soul: r.soul,
            cap: to_u32(r.cap),
            town: to_u32(r.town_id),
            position: Position {
                x: to_u16(r.posx),
                y: to_u16(r.posy),
                z: to_u8(r.posz),
            },
            skills: Skills {
                fist: r.skill_fist,
                club: r.skill_club,
                sword: r.skill_sword,
                axe: r.skill_axe,
                dist: r.skill_dist,
                shielding: r.skill_shielding,
                fishing: r.skill_fishing,
            },
            outfit: Outfit {
                looktype: to_u16(r.looktype),
                head: to_u8(r.lookhead),
                body: to_u8(r.lookbody),
                legs: to_u8(r.looklegs),
                feet: to_u8(r.lookfeet),
            },
            balance: r.balance,
            stamina_minutes: u32::from(r.stamina),
            last_login: r.lastlogin,
            online: r.online != 0,
        }
    }
}

fn not_found(name: &str) -> ApiError {
    ApiError::not_found(
        "player_not_found",
        format!("player '{name}' does not exist"),
    )
}

/// Loads a player by name. MySQL compares names without case.
async fn load(
    conn: &mut MySqlConnection,
    name: &str,
    for_update: bool,
) -> Result<Option<PlayerRow>, sqlx::Error> {
    let lock = if for_update { " FOR UPDATE" } else { "" };
    let sql = format!("SELECT {COLUMNS} {FROM} WHERE p.`name` = ?{lock}");
    sqlx::query_as(sqlx::AssertSqlSafe(sql))
        .bind(name)
        .fetch_optional(conn)
        .await
}

async fn load_by_id(conn: &mut MySqlConnection, id: i32) -> Result<Option<PlayerRow>, sqlx::Error> {
    let sql = format!("SELECT {COLUMNS} {FROM} WHERE p.`id` = ?");
    sqlx::query_as(sqlx::AssertSqlSafe(sql))
        .bind(id)
        .fetch_optional(conn)
        .await
}

pub async fn summaries_for_account(
    conn: &mut MySqlConnection,
    account: u32,
) -> Result<Vec<PlayerSummary>, sqlx::Error> {
    let rows: Vec<(i32, String, i32, i32, i32, i32, i64)> = sqlx::query_as(
        "SELECT p.`id`, p.`name`, p.`account_id`, p.`level`, p.`vocation`, p.`group_id`, \
         CAST(po.`player_id` IS NOT NULL AS SIGNED) \
         FROM `players` AS p LEFT JOIN `players_online` AS po ON po.`player_id` = p.`id` \
         WHERE p.`account_id` = ? ORDER BY p.`name`",
    )
    .bind(account)
    .fetch_all(conn)
    .await?;
    Ok(rows.into_iter().map(summary).collect())
}

fn summary(r: (i32, String, i32, i32, i32, i32, i64)) -> PlayerSummary {
    PlayerSummary {
        id: to_u32(r.0),
        name: r.1,
        account: to_u32(r.2),
        level: to_u32(r.3),
        vocation: to_u8(r.4),
        group: to_u8(r.5),
        online: r.6 != 0,
    }
}

pub async fn list(
    State(state): State<AppState>,
    ApiQuery(q): ApiQuery<PlayerQuery>,
) -> ApiResult<Json<Vec<PlayerSummary>>> {
    let (limit, offset) = page(q.limit, q.offset);
    let pattern = q.name.as_deref().map(contains_pattern);
    let rows: Vec<(i32, String, i32, i32, i32, i32, i64)> = sqlx::query_as(
        "SELECT p.`id`, p.`name`, p.`account_id`, p.`level`, p.`vocation`, p.`group_id`, \
         CAST(po.`player_id` IS NOT NULL AS SIGNED) \
         FROM `players` AS p LEFT JOIN `players_online` AS po ON po.`player_id` = p.`id` \
         WHERE (? IS NULL OR p.`account_id` = ?) AND (? IS NULL OR p.`name` LIKE ?) \
         ORDER BY p.`name` LIMIT ? OFFSET ?",
    )
    .bind(q.account)
    .bind(q.account)
    .bind(&pattern)
    .bind(&pattern)
    .bind(limit)
    .bind(offset)
    .fetch_all(&state.pool)
    .await?;
    Ok(Json(rows.into_iter().map(summary).collect()))
}

pub async fn show(
    State(state): State<AppState>,
    Path(name): Path<String>,
) -> ApiResult<Json<Player>> {
    let mut conn = state.pool.acquire().await?;
    let row = load(&mut conn, &name, false)
        .await?
        .ok_or_else(|| not_found(&name))?;
    Ok(Json(row.into()))
}

pub async fn create(
    State(state): State<AppState>,
    ApiJson(req): ApiJson<CreatePlayer>,
) -> ApiResult<(StatusCode, Json<Player>)> {
    check(validate::account_number(req.account))?;
    check(validate::player_name(&req.name))?;
    check(validate::vocation(req.vocation))?;
    check(validate::sex(req.sex))?;
    let town = req.town.unwrap_or(1);
    let level = req.level.unwrap_or(if req.vocation == 0 {
        1
    } else {
        game::ROOK_LEVEL
    });
    check(validate::level(level))?;

    let voc = game::vocation(req.vocation).expect("validated");
    let stats = game::stats_for_level(level, req.vocation).expect("validated");
    let [head, body, legs, feet] = game::DEFAULT_OUTFIT_COLORS;

    let mut tx = state.pool.begin().await?;
    let account: Option<(i32,)> =
        sqlx::query_as("SELECT `id` FROM `accounts` WHERE `id` = ? FOR UPDATE")
            .bind(req.account)
            .fetch_optional(&mut *tx)
            .await?;
    if account.is_none() {
        return Err(ApiError::not_found(
            "account_not_found",
            format!("account {} does not exist", req.account),
        ));
    }
    if !town_exists(&mut tx, town).await? {
        return Err(ApiError::bad_request(format!("unknown town {town}")));
    }

    // Position 0,0,0: the server puts the player in the temple of their
    // town at first login (IOLoginData::loadPlayer).
    let result = sqlx::query(
        "INSERT INTO `players` (`name`, `group_id`, `account_id`, `level`, `vocation`, \
         `health`, `healthmax`, `experience`, `lookbody`, `lookfeet`, `lookhead`, `looklegs`, \
         `looktype`, `maglevel`, `mana`, `manamax`, `manaspent`, `soul`, `town_id`, \
         `posx`, `posy`, `posz`, `conditions`, `cap`, `sex`) \
         VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 0, ?, ?, 0, 0, 0, '', ?, ?)",
    )
    .bind(&req.name)
    .bind(req.account)
    .bind(level)
    .bind(req.vocation)
    .bind(stats.health_max)
    .bind(stats.health_max)
    .bind(game::exp_for_level(level))
    .bind(body)
    .bind(feet)
    .bind(head)
    .bind(legs)
    .bind(game::default_looktype(req.sex))
    .bind(stats.mana_max)
    .bind(stats.mana_max)
    .bind(voc.soul_max)
    .bind(town)
    .bind(stats.cap)
    .bind(req.sex)
    .execute(&mut *tx)
    .await;

    let id = match result {
        Ok(r) => i32::try_from(r.last_insert_id()).unwrap_or(0),
        Err(e) if is_duplicate(&e) => {
            return Err(ApiError::conflict(
                "name_taken",
                format!("the name '{}' is taken", req.name),
            ));
        }
        Err(e) => return Err(e.into()),
    };
    let row = load_by_id(&mut tx, id)
        .await?
        .ok_or_else(|| not_found(&req.name))?;
    tx.commit().await?;

    tracing::info!(player = %req.name, account = req.account, "player created");
    Ok((StatusCode::CREATED, Json(row.into())))
}

pub async fn update(
    State(state): State<AppState>,
    Path(name): Path<String>,
    ApiJson(req): ApiJson<UpdatePlayer>,
) -> ApiResult<Json<Player>> {
    validate_update(&req)?;

    let mut tx = state.pool.begin().await?;
    // FOR UPDATE serialises concurrent API edits of the same player. It does
    // not stop the game server: its login reads without locks.
    let row = load(&mut tx, &name, true)
        .await?
        .ok_or_else(|| not_found(&name))?;
    if row.online != 0 {
        return Err(ApiError::conflict(
            "player_online",
            format!(
                "{} is online; the server would overwrite the change at logout. Log them out first.",
                row.name
            ),
        ));
    }
    if let Some(town) = req.town
        && !town_exists(&mut tx, town).await?
    {
        return Err(ApiError::bad_request(format!("unknown town {town}")));
    }

    let new = apply_update(row, &req);

    let result = sqlx::query(
        "UPDATE `players` SET `name` = ?, `group_id` = ?, `level` = ?, `vocation` = ?, \
         `health` = ?, `healthmax` = ?, `experience` = ?, `looktype` = ?, `maglevel` = ?, \
         `mana` = ?, `manamax` = ?, `manaspent` = ?, `town_id` = ?, \
         `posx` = ?, `posy` = ?, `posz` = ?, `cap` = ?, `sex` = ?, `balance` = ?, \
         `skill_fist` = ?, `skill_fist_tries` = ?, `skill_club` = ?, `skill_club_tries` = ?, \
         `skill_sword` = ?, `skill_sword_tries` = ?, `skill_axe` = ?, `skill_axe_tries` = ?, \
         `skill_dist` = ?, `skill_dist_tries` = ?, `skill_shielding` = ?, \
         `skill_shielding_tries` = ?, `skill_fishing` = ?, `skill_fishing_tries` = ? \
         WHERE `id` = ?",
    )
    .bind(&new.name)
    .bind(new.group_id)
    .bind(new.level)
    .bind(new.vocation)
    .bind(new.health)
    .bind(new.healthmax)
    .bind(new.experience)
    .bind(new.looktype)
    .bind(new.maglevel)
    .bind(new.mana)
    .bind(new.manamax)
    .bind(new.manaspent)
    .bind(new.town_id)
    .bind(new.posx)
    .bind(new.posy)
    .bind(new.posz)
    .bind(new.cap)
    .bind(new.sex)
    .bind(new.balance)
    .bind(new.skill_fist)
    .bind(new.skill_fist_tries)
    .bind(new.skill_club)
    .bind(new.skill_club_tries)
    .bind(new.skill_sword)
    .bind(new.skill_sword_tries)
    .bind(new.skill_axe)
    .bind(new.skill_axe_tries)
    .bind(new.skill_dist)
    .bind(new.skill_dist_tries)
    .bind(new.skill_shielding)
    .bind(new.skill_shielding_tries)
    .bind(new.skill_fishing)
    .bind(new.skill_fishing_tries)
    .bind(new.id)
    .execute(&mut *tx)
    .await;
    match result {
        Ok(_) => {}
        Err(e) if is_duplicate(&e) => {
            return Err(ApiError::conflict(
                "name_taken",
                format!("the name '{}' is taken", new.name),
            ));
        }
        Err(e) => return Err(e.into()),
    }

    let row = load_by_id(&mut tx, new.id)
        .await?
        .ok_or_else(|| not_found(&new.name))?;
    tx.commit().await?;

    tracing::info!(player = %name, new_name = %row.name, "player updated");
    Ok(Json(row.into()))
}

fn validate_update(req: &UpdatePlayer) -> ApiResult<()> {
    if let Some(n) = &req.name {
        check(validate::player_name(n))?;
    }
    if let Some(l) = req.level {
        check(validate::level(l))?;
    }
    if let Some(v) = req.vocation {
        check(validate::vocation(v))?;
    }
    if let Some(g) = req.group {
        check(validate::group(g))?;
    }
    if let Some(s) = req.sex {
        check(validate::sex(s))?;
    }
    if let Some(m) = req.magic_level {
        check(validate::magic_level(m))?;
    }
    if let Some(skills) = &req.skills {
        for (name, value) in skills.entries() {
            check(validate::skill(name, value))?;
        }
    }
    if let Some(b) = req.balance
        && i64::try_from(b).is_err()
    {
        return Err(ApiError::bad_request("balance is too large"));
    }
    Ok(())
}

/// Applies an update to a row. Inputs are already validated.
fn apply_update(mut r: PlayerRow, req: &UpdatePlayer) -> PlayerRow {
    if let Some(n) = &req.name {
        r.name.clone_from(n);
    }
    if let Some(g) = req.group {
        r.group_id = i32::from(g);
    }
    if let Some(s) = req.sex {
        r.sex = i32::from(s);
        r.looktype = i32::from(game::looktype_for_sex(to_u16(r.looktype), s));
    }
    if let Some(t) = req.town {
        r.town_id = i32::try_from(t).unwrap_or(i32::MAX);
    }
    if let Some(p) = req.position {
        r.posx = i32::from(p.x);
        r.posy = i32::from(p.y);
        r.posz = i32::from(p.z);
    }
    if let Some(b) = req.balance {
        r.balance = b;
    }
    if let Some(m) = req.magic_level {
        r.maglevel = i32::try_from(m).unwrap_or(i32::MAX);
        r.manaspent = 0;
    }
    if let Some(s) = &req.skills {
        let set = |level: &mut u32, tries: &mut u64, v: Option<u32>| {
            if let Some(v) = v {
                *level = v;
                *tries = 0;
            }
        };
        set(&mut r.skill_fist, &mut r.skill_fist_tries, s.fist);
        set(&mut r.skill_club, &mut r.skill_club_tries, s.club);
        set(&mut r.skill_sword, &mut r.skill_sword_tries, s.sword);
        set(&mut r.skill_axe, &mut r.skill_axe_tries, s.axe);
        set(&mut r.skill_dist, &mut r.skill_dist_tries, s.dist);
        set(
            &mut r.skill_shielding,
            &mut r.skill_shielding_tries,
            s.shielding,
        );
        set(&mut r.skill_fishing, &mut r.skill_fishing_tries, s.fishing);
    }

    if req.level.is_some() || req.vocation.is_some() {
        let level = req.level.unwrap_or(to_u32(r.level));
        let vocation = req.vocation.unwrap_or(to_u8(r.vocation));
        if let Some(stats) = game::stats_for_level(level, vocation) {
            r.level = i32::try_from(level).unwrap_or(i32::MAX);
            r.vocation = i32::from(vocation);
            r.experience = game::exp_for_level(level);
            r.healthmax = i32::try_from(stats.health_max).unwrap_or(i32::MAX);
            r.manamax = i32::try_from(stats.mana_max).unwrap_or(i32::MAX);
            r.cap = i32::try_from(stats.cap).unwrap_or(i32::MAX);
            // Full health and mana at the new maximum.
            r.health = r.healthmax;
            r.mana = r.manamax;
        }
    }
    r
}

#[cfg(test)]
mod tests {
    use super::*;
    use tvp_core::dto::SkillsPatch;

    fn row() -> PlayerRow {
        PlayerRow {
            id: 1,
            name: "Foo".into(),
            account_id: 1,
            group_id: 1,
            level: 8,
            vocation: 4,
            health: 100,
            healthmax: 185,
            experience: 4200,
            lookbody: 0,
            lookfeet: 0,
            lookhead: 0,
            looklegs: 0,
            looktype: 128,
            maglevel: 0,
            mana: 35,
            manamax: 35,
            manaspent: 99,
            soul: 100,
            town_id: 1,
            posx: 0,
            posy: 0,
            posz: 0,
            cap: 470,
            sex: 1,
            lastlogin: 0,
            balance: 0,
            stamina: 2520,
            skill_fist: 10,
            skill_fist_tries: 5,
            skill_club: 10,
            skill_club_tries: 5,
            skill_sword: 10,
            skill_sword_tries: 5,
            skill_axe: 10,
            skill_axe_tries: 5,
            skill_dist: 10,
            skill_dist_tries: 5,
            skill_shielding: 10,
            skill_shielding_tries: 5,
            skill_fishing: 10,
            skill_fishing_tries: 5,
            online: 0,
        }
    }

    #[test]
    fn level_change_recomputes_stats() {
        let r = apply_update(
            row(),
            &UpdatePlayer {
                level: Some(20),
                ..Default::default()
            },
        );
        let s = game::stats_for_level(20, 4).unwrap();
        assert_eq!(r.level, 20);
        assert_eq!(r.experience, game::exp_for_level(20));
        assert_eq!(r.healthmax as u32, s.health_max);
        assert_eq!(r.health, r.healthmax);
        assert_eq!(r.cap as u32, s.cap);
    }

    #[test]
    fn skill_change_resets_only_that_skill() {
        let mut skills = SkillsPatch::default();
        skills.set("sword", 60);
        let r = apply_update(
            row(),
            &UpdatePlayer {
                skills: Some(skills),
                ..Default::default()
            },
        );
        assert_eq!((r.skill_sword, r.skill_sword_tries), (60, 0));
        assert_eq!((r.skill_axe, r.skill_axe_tries), (10, 5));
        assert_eq!(r.level, 8);
        assert_eq!(r.health, 100);
    }

    #[test]
    fn sex_change_swaps_basic_outfit() {
        let r = apply_update(
            row(),
            &UpdatePlayer {
                sex: Some(0),
                ..Default::default()
            },
        );
        assert_eq!((r.sex, r.looktype), (0, 136));
    }
}

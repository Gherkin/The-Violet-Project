//! `tvpctl`: manage game accounts and players through the account API.

mod client;
mod output;

use std::{io::BufRead, process::ExitCode};

use clap::{Args, Parser, Subcommand};
use serde::Serialize;
use tvp_core::{
    dto::{
        Account, AccountDetail, CreateAccount, CreatePlayer, Meta, Player, PlayerSummary, Position,
        SkillsPatch, UpdateAccount, UpdatePlayer,
    },
    game, validate,
};

use crate::client::{Client, segment};

#[derive(Parser)]
#[command(
    name = "tvpctl",
    version,
    about = "Manage game accounts and players through the account API"
)]
struct Cli {
    /// Base URL of the API.
    #[arg(
        long,
        env = "TVP_API_URL",
        default_value = "http://localhost:8080",
        global = true
    )]
    url: String,

    /// Admin token (the API's TVP_API_ADMIN_TOKEN).
    #[arg(long, env = "TVP_API_TOKEN", hide_env_values = true, global = true)]
    token: Option<String>,

    /// Print the API's JSON instead of text.
    #[arg(long, global = true)]
    json: bool,

    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Manage accounts.
    #[command(subcommand)]
    Account(AccountCmd),
    /// Manage players (characters).
    #[command(subcommand)]
    Player(PlayerCmd),
    /// List vocations, groups, account types and towns.
    Meta,
}

#[derive(Subcommand)]
enum AccountCmd {
    /// Create an account. Asks for the password unless --password-stdin.
    Create {
        /// Account number; a random free 7-digit number if left out.
        #[arg(long)]
        number: Option<u32>,
        #[arg(long)]
        email: Option<String>,
        /// normal, tutor, senior_tutor, gamemaster, community_manager, god (or 1-6).
        #[arg(long = "type")]
        account_type: Option<String>,
        #[arg(long)]
        premium_days: Option<u32>,
        /// Read the password from the first line of stdin.
        #[arg(long)]
        password_stdin: bool,
    },
    /// List accounts.
    List {
        /// Only accounts whose email contains this text.
        #[arg(long)]
        email: Option<String>,
        #[arg(long)]
        limit: Option<u32>,
        #[arg(long)]
        offset: Option<u32>,
    },
    /// Show an account and its characters.
    Show { number: u32 },
    /// Change an account.
    Set {
        number: u32,
        /// New email; "" clears it.
        #[arg(long)]
        email: Option<String>,
        #[arg(long = "type")]
        account_type: Option<String>,
        /// Add days of premium (from now if premium has run out).
        #[arg(long)]
        add_premium_days: Option<u32>,
        /// Remove premium.
        #[arg(long, conflicts_with = "add_premium_days")]
        clear_premium: bool,
        /// Ask for a new password.
        #[arg(long, conflicts_with = "password_stdin")]
        password_prompt: bool,
        /// Read a new password from the first line of stdin.
        #[arg(long)]
        password_stdin: bool,
    },
}

#[derive(Subcommand)]
enum PlayerCmd {
    /// Create a character on an account.
    Create {
        #[arg(long)]
        account: u32,
        #[arg(long)]
        name: String,
        /// none, sorcerer, druid, paladin, knight, ... (or 0-8).
        #[arg(long)]
        vocation: String,
        /// male or female.
        #[arg(long)]
        sex: String,
        /// Town name or id (default 1).
        #[arg(long)]
        town: Option<String>,
        /// Default 8, or 1 for no vocation.
        #[arg(long)]
        level: Option<u32>,
    },
    /// List characters.
    List {
        #[arg(long)]
        account: Option<u32>,
        /// Only names containing this text.
        #[arg(long)]
        name: Option<String>,
        #[arg(long)]
        limit: Option<u32>,
        #[arg(long)]
        offset: Option<u32>,
    },
    /// Show a character.
    Show { name: String },
    /// Change a character. Refused while it is online.
    Set(PlayerSet),
}

#[derive(Args)]
struct PlayerSet {
    name: String,
    #[arg(long)]
    rename: Option<String>,
    /// Also sets experience and recomputes max health, mana and capacity.
    #[arg(long)]
    level: Option<u32>,
    /// Also recomputes max health, mana and capacity.
    #[arg(long)]
    vocation: Option<String>,
    /// player, tutor, senior_tutor, gamemaster, community_manager, god (or 1-6).
    #[arg(long)]
    group: Option<String>,
    #[arg(long)]
    sex: Option<String>,
    /// Town name or id.
    #[arg(long)]
    town: Option<String>,
    /// x,y,z. 0,0,0 sends the character to its town's temple.
    #[arg(long)]
    pos: Option<String>,
    /// Use the town's temple at next login (same as --pos 0,0,0).
    #[arg(long, conflicts_with = "pos")]
    temple: bool,
    /// skill=value, e.g. --skill sword=70. Repeat for more skills.
    #[arg(long = "skill", value_name = "SKILL=VALUE")]
    skills: Vec<String>,
    #[arg(long)]
    magic_level: Option<u32>,
    /// Gold in the bank.
    #[arg(long)]
    balance: Option<u64>,
}

fn main() -> ExitCode {
    let cli = Cli::parse();
    match run(cli) {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("error: {e}");
            ExitCode::FAILURE
        }
    }
}

type R<T> = Result<T, String>;

fn run(cli: Cli) -> R<()> {
    let token = cli
        .token
        .clone()
        .ok_or("no token: set TVP_API_TOKEN or pass --token")?;
    let c = Client::new(&cli.url, token);
    let json = cli.json;

    match cli.command {
        Command::Meta => {
            let m: Meta = c.get("/meta", &[])?;
            show(json, &m, output::meta)
        }
        Command::Account(cmd) => account(&c, json, cmd),
        Command::Player(cmd) => player(&c, json, cmd),
    }
}

/// Prints `v` as JSON or with `text`.
fn show<T: Serialize>(json: bool, v: &T, text: impl FnOnce(&T)) -> R<()> {
    if json {
        let s = serde_json::to_string_pretty(v).map_err(|e| e.to_string())?;
        println!("{s}");
    } else {
        text(v);
    }
    Ok(())
}

fn account(c: &Client, json: bool, cmd: AccountCmd) -> R<()> {
    match cmd {
        AccountCmd::Create {
            number,
            email,
            account_type,
            premium_days,
            password_stdin,
        } => {
            if let Some(n) = number {
                validate::account_number(n)?;
            }
            if let Some(e) = &email {
                validate::email(e)?;
            }
            let account_type = account_type
                .as_deref()
                .map(parse_account_type)
                .transpose()?;
            let password = read_password(password_stdin)?;
            let req = CreateAccount {
                number,
                password,
                email,
                account_type,
                premium_days,
            };
            let a: AccountDetail = c.post("/accounts", &req)?;
            show(json, &a, |a| {
                println!("Created account {}.\n", a.account.number);
                output::account_detail(a);
            })
        }
        AccountCmd::List {
            email,
            limit,
            offset,
        } => {
            let mut q = Vec::new();
            push_opt(&mut q, "email", email);
            push_opt(&mut q, "limit", limit);
            push_opt(&mut q, "offset", offset);
            let list: Vec<Account> = c.get("/accounts", &q)?;
            show(json, &list, |l| output::account_list(l))
        }
        AccountCmd::Show { number } => {
            let a: AccountDetail = c.get(&format!("/accounts/{number}"), &[])?;
            show(json, &a, output::account_detail)
        }
        AccountCmd::Set {
            number,
            email,
            account_type,
            add_premium_days,
            clear_premium,
            password_prompt,
            password_stdin,
        } => {
            if let Some(e) = &email {
                validate::email(e)?;
            }
            let password = if password_prompt || password_stdin {
                Some(read_password(password_stdin)?)
            } else {
                None
            };
            let req = UpdateAccount {
                password,
                email,
                account_type: account_type
                    .as_deref()
                    .map(parse_account_type)
                    .transpose()?,
                premium_days_add: add_premium_days,
                premium_ends_at: clear_premium.then_some(0),
            };
            let a: AccountDetail = c.patch(&format!("/accounts/{number}"), &req)?;
            show(json, &a, output::account_detail)
        }
    }
}

fn player(c: &Client, json: bool, cmd: PlayerCmd) -> R<()> {
    match cmd {
        PlayerCmd::Create {
            account,
            name,
            vocation,
            sex,
            town,
            level,
        } => {
            validate::player_name(&name)?;
            let mut meta = None;
            let req = CreatePlayer {
                account,
                name,
                vocation: parse_vocation(&vocation)?,
                sex: parse_sex(&sex)?,
                town: town
                    .as_deref()
                    .map(|t| parse_town(c, &mut meta, t))
                    .transpose()?,
                level,
            };
            let p: Player = c.post("/players", &req)?;
            if !json {
                println!("Created {} on account {}.\n", p.name, p.account);
            }
            show_player(c, json, &p, meta)
        }
        PlayerCmd::List {
            account,
            name,
            limit,
            offset,
        } => {
            let mut q = Vec::new();
            push_opt(&mut q, "account", account);
            push_opt(&mut q, "name", name);
            push_opt(&mut q, "limit", limit);
            push_opt(&mut q, "offset", offset);
            let list: Vec<PlayerSummary> = c.get("/players", &q)?;
            show(json, &list, |l| output::player_list(l))
        }
        PlayerCmd::Show { name } => {
            let p: Player = c.get(&format!("/players/{}", segment(&name)), &[])?;
            show_player(c, json, &p, None)
        }
        PlayerCmd::Set(args) => {
            let mut meta = None;
            let req = player_update(c, &mut meta, &args)?;
            let p: Player = c.patch(&format!("/players/{}", segment(&args.name)), &req)?;
            show_player(c, json, &p, meta)
        }
    }
}

/// Prints a player. Text output fetches `/meta` (if not given) to name the town.
fn show_player(c: &Client, json: bool, p: &Player, meta: Option<Meta>) -> R<()> {
    if json {
        return show(true, p, |_| {});
    }
    let meta = meta.or_else(|| c.get("/meta", &[]).ok());
    output::player_detail(p, meta.as_ref());
    Ok(())
}

fn player_update(c: &Client, meta: &mut Option<Meta>, a: &PlayerSet) -> R<UpdatePlayer> {
    if let Some(n) = &a.rename {
        validate::player_name(n)?;
    }
    let skills = if a.skills.is_empty() {
        None
    } else {
        let mut patch = SkillsPatch::default();
        for s in &a.skills {
            let (k, v) = s
                .split_once('=')
                .ok_or_else(|| format!("--skill wants skill=value, got '{s}'"))?;
            let v: u32 = v
                .trim()
                .parse()
                .map_err(|_| format!("'{v}' is not a number in --skill {s}"))?;
            if !patch.set(k.trim(), v) {
                return Err(format!(
                    "unknown skill '{k}'; use one of: {}",
                    tvp_core::dto::SKILL_NAMES.join(", ")
                ));
            }
        }
        Some(patch)
    };
    let position = if a.temple {
        Some(Position { x: 0, y: 0, z: 0 })
    } else {
        a.pos.as_deref().map(parse_pos).transpose()?
    };
    let req = UpdatePlayer {
        name: a.rename.clone(),
        level: a.level,
        vocation: a.vocation.as_deref().map(parse_vocation).transpose()?,
        group: a
            .group
            .as_deref()
            .map(|g| parse_table(game::GROUPS, "group", g))
            .transpose()?,
        sex: a.sex.as_deref().map(parse_sex).transpose()?,
        town: a
            .town
            .as_deref()
            .map(|t| parse_town(c, meta, t))
            .transpose()?,
        position,
        skills,
        magic_level: a.magic_level,
        balance: a.balance,
    };
    let empty = req.name.is_none()
        && req.level.is_none()
        && req.vocation.is_none()
        && req.group.is_none()
        && req.sex.is_none()
        && req.town.is_none()
        && req.position.is_none()
        && req.skills.is_none()
        && req.magic_level.is_none()
        && req.balance.is_none();
    if empty {
        return Err("nothing to change; see tvpctl player set --help".into());
    }
    Ok(req)
}

fn push_opt<T: ToString>(q: &mut Vec<(&'static str, String)>, k: &'static str, v: Option<T>) {
    if let Some(v) = v {
        q.push((k, v.to_string()));
    }
}

fn parse_table(table: &[(u8, &str)], what: &str, input: &str) -> R<u8> {
    game::parse_named(table, input).ok_or_else(|| {
        let names: Vec<String> = table.iter().map(|(_, n)| n.replace(' ', "_")).collect();
        format!("unknown {what} '{input}'; use one of: {}", names.join(", "))
    })
}

fn parse_account_type(s: &str) -> R<u8> {
    parse_table(game::ACCOUNT_TYPES, "account type", s)
}

fn parse_sex(s: &str) -> R<u8> {
    parse_table(game::SEXES, "sex", s)
}

fn parse_vocation(s: &str) -> R<u8> {
    game::parse_vocation(s).ok_or_else(|| {
        let names: Vec<String> = game::VOCATIONS
            .iter()
            .map(|v| v.name.to_lowercase().replace(' ', "_"))
            .collect();
        format!("unknown vocation '{s}'; use one of: {}", names.join(", "))
    })
}

/// A town id, or a town name looked up through `/meta`.
fn parse_town(c: &Client, meta: &mut Option<Meta>, s: &str) -> R<u32> {
    if let Ok(id) = s.parse::<u32>() {
        return Ok(id);
    }
    if meta.is_none() {
        *meta = Some(c.get("/meta", &[])?);
    }
    let towns = &meta.as_ref().expect("just set").towns;
    towns
        .iter()
        .find(|t| t.name.eq_ignore_ascii_case(s.trim()))
        .map(|t| t.id)
        .ok_or_else(|| {
            let names: Vec<&str> = towns.iter().map(|t| t.name.as_str()).collect();
            format!("unknown town '{s}'; use one of: {}", names.join(", "))
        })
}

fn parse_pos(s: &str) -> R<Position> {
    let parts: Vec<&str> = s.split(',').map(str::trim).collect();
    let err = || format!("--pos wants x,y,z, got '{s}'");
    let [x, y, z] = parts.as_slice() else {
        return Err(err());
    };
    Ok(Position {
        x: x.parse().map_err(|_| err())?,
        y: y.parse().map_err(|_| err())?,
        z: z.parse().map_err(|_| err())?,
    })
}

/// Reads a password from stdin's first line, or asks twice on the terminal.
fn read_password(from_stdin: bool) -> R<String> {
    let password = if from_stdin {
        let mut line = String::new();
        std::io::stdin()
            .lock()
            .read_line(&mut line)
            .map_err(|e| format!("cannot read stdin: {e}"))?;
        line.trim_end_matches(['\r', '\n']).to_string()
    } else {
        let first = rpassword::prompt_password("Password: ").map_err(|e| e.to_string())?;
        let second = rpassword::prompt_password("Again: ").map_err(|e| e.to_string())?;
        if first != second {
            return Err("the passwords do not match".into());
        }
        first
    };
    validate::password(&password)?;
    Ok(password)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn positions() {
        assert_eq!(
            parse_pos("32369, 32241,7").unwrap(),
            Position {
                x: 32369,
                y: 32241,
                z: 7
            }
        );
        assert!(parse_pos("1,2").is_err());
        assert!(parse_pos("a,b,c").is_err());
    }

    #[test]
    fn cli_parses() {
        use clap::CommandFactory;
        Cli::command().debug_assert();
    }
}

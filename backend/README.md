# Account API and tvpctl

An HTTP API for creating and changing game accounts and players, and
`tvpctl`, a command line client for it. The API works directly on the game
server's MariaDB tables (`gameserver/schema.sql`). It is meant to become the
backend of a website later.

| Crate      | What it is                                                         |
|------------|--------------------------------------------------------------------|
| `tvp-core` | JSON types of the API, input checks, game rules copied from the server |
| `tvp-api`  | The HTTP server (axum + sqlx), binary `tvp-api`                    |
| `tvp-cli`  | The command line client, binary `tvpctl`                           |

## Running the API

With the game server's compose file (`gameserver/docker-compose.yml`). The
API service only starts with the `api` profile:

```sh
cd gameserver
TVP_API_ADMIN_TOKEN=$(openssl rand -hex 24) TVP_IP=... docker compose --profile api up -d
```

Or put `TVP_API_ADMIN_TOKEN=...` and `COMPOSE_PROFILES=api` in `gameserver/.env`.
The compose file also needs `TVP_MYSQL_PASS` and `TVP_MYSQL_ROOT_PASS` there;
see the top of `gameserver/docker-compose.yml`. The API connects as the
`tibia` user, which has rights on the `tibia` database only.
The API then listens on `127.0.0.1:8080` of the host. It has no TLS; put a
reverse proxy with TLS in front of it before you open it to other machines.

Without Docker: `cargo run --release -p tvp-api` with the variables below.

| Variable              | Default          | Meaning                                    |
|-----------------------|------------------|--------------------------------------------|
| `TVP_API_ADMIN_TOKEN` | (required)       | Bearer token for every endpoint except health. At least 16 characters. |
| `TVP_API_BIND`        | `127.0.0.1:8080` (image: `0.0.0.0:8080`) | Address to listen on |
| `TVP_MYSQL_HOST`      | `127.0.0.1`      | Same names as the game server uses         |
| `TVP_MYSQL_PORT`      | `3306`           |                                            |
| `TVP_MYSQL_USER`      | `root`           |                                            |
| `TVP_MYSQL_PASS`      | (empty)          |                                            |
| `TVP_MYSQL_DATABASE`  | `tibia`          |                                            |
| `TVP_API_LOG`         | `info`           | Log filter, e.g. `debug` or `tvp_api=debug` |

## tvpctl

Build it with `cargo build --release -p tvp-cli`; the binary is
`target/release/tvpctl`. It reads `TVP_API_URL` (default
`http://localhost:8080`) and `TVP_API_TOKEN` (the API's admin token).

```sh
export TVP_API_TOKEN=...

tvpctl meta                                   # vocations, groups, account types, towns

tvpctl account create                         # random 7-digit number, asks for the password
tvpctl account create --number 1234 --email a@b.se --type gamemaster --premium-days 30
echo 'secret-password' | tvpctl account create --password-stdin
tvpctl account list --email example.com
tvpctl account show 1234
tvpctl account set 1234 --add-premium-days 30
tvpctl account set 1234 --password-prompt
tvpctl account set 1234 --clear-premium --type normal

tvpctl player create --account 1234 --name "Foo Bar" --vocation knight --sex male --town carlin
tvpctl player list --account 1234
tvpctl player show "Foo Bar"
tvpctl player set "Foo Bar" --level 50 --skill sword=70 --skill shielding=65
tvpctl player set "Foo Bar" --group gamemaster --temple
tvpctl player set "Foo Bar" --rename "Foo Baz" --pos 32369,32241,7
```

Names of vocations, groups and so on can be written as in `tvpctl meta`, in
any case, with `_` or `-` for spaces, or as their number. `--json` prints the
API's JSON instead of text.

## What the API does for you

- **Passwords** are stored the way the server checks them: unsalted SHA1 hex
  (`transformToSHA1` in `gameserver/src/tools.cpp`). A stronger hash needs a
  change in the game server first.
- **New characters** start at level 8 (level 1 without vocation) with the
  health, mana and capacity a character gets from playing without vocation
  to level 8: 185/35/470. Position is 0,0,0, which makes the server put them
  in their town's temple at first login.
- **Changing level or vocation** sets experience to the start of the level
  and recomputes max health, mana and capacity as if the character had
  levelled with no vocation to level 8 and with its vocation after that
  (`Player::addExperience` in `gameserver/src/player.cpp`). Health and mana
  are set to the new maximum.
- **Changing a skill or the magic level** resets the progress towards its
  next level.
- **Changing sex** also switches a basic outfit (citizen, hunter, ...) to the
  same outfit of the other sex.

## Online players

The game server keeps an online player in memory and writes the whole
`players` row when the player logs out. A change made in the database while
the player is online is lost at logout. So the API refuses to change a player
who is in `players_online` (HTTP 409, `player_online`).

- The server does not write the `accounts` row at logout, so email,
  password and type can be changed while a character is online. An online
  character sees a new type at its next login.
- Premium time cannot be changed while a character of the account is
  online (HTTP 409, `account_online`). `!buypremium` and `/addpremiumdays`
  add to the premium end the server loaded at login and write the result
  back, which would drop the change.

Both checks read `players_online`, which does not list every online
character:

- This needs `allowClones = false` in `config.lua` (the default). With clones
  allowed, the server does not fill `players_online` and the checks see
  nobody online.
- A character in ghost mode (`/ghost`) is removed from `players_online`
  while it stays logged in. The checks see it as offline, so changes to it
  or to its account's premium can be lost.
- There is a short window: if a character logs in while the API is writing,
  the server may load the old player row or premium end and later save it
  over the change. The server adds the `players_online` row only after it
  has loaded the character.

## HTTP API

Every endpoint is under `/api/v1`. All except `GET /api/v1/health` need
`Authorization: Bearer <TVP_API_ADMIN_TOKEN>`. Errors are
`{"error": "<code>", "message": "<text>"}`. The request and response types
are in `tvp-core/src/dto.rs`.

| Method | Path                     | Body / query                                   |
|--------|--------------------------|------------------------------------------------|
| GET    | `/health`                | –                                              |
| GET    | `/meta`                  | –                                              |
| POST   | `/accounts`              | `{password, number?, email?, type?, premium_days?}` |
| GET    | `/accounts`              | `?email=&limit=&offset=`                       |
| GET    | `/accounts/{number}`     | –                                              |
| PATCH  | `/accounts/{number}`     | `{password?, email?, type?, premium_days_add?, premium_ends_at?}` |
| POST   | `/players`               | `{account, name, vocation, sex, town?, level?}` |
| GET    | `/players`               | `?account=&name=&limit=&offset=`               |
| GET    | `/players/{name}`        | –                                              |
| PATCH  | `/players/{name}`        | `{name?, level?, vocation?, group?, sex?, town?, position?, skills?, magic_level?, balance?}` |

Error codes: `bad_request`, `unauthorized`, `account_not_found`,
`player_not_found`, `account_exists`, `name_taken`, `player_online`, `account_online`,
`no_free_number`, `internal`.

## Tests

```sh
cargo test
```

runs the unit tests. The API's integration tests (`tvp-api/tests/api.rs`)
need a MariaDB loaded with `gameserver/schema.sql` and are skipped without
one:

```sh
docker run -d --rm --name tvp-api-test-db -p 127.0.0.1:3307:3306 \
  -e MARIADB_ROOT_PASSWORD=tibia -e MARIADB_DATABASE=tibia \
  -v "$PWD/../gameserver/schema.sql:/docker-entrypoint-initdb.d/schema.sql:ro" mariadb:11
TVP_TEST_DATABASE_URL=mysql://root:tibia@127.0.0.1:3307/tibia cargo test
docker stop tvp-api-test-db
```

`tvp-core` has a test that compares its vocation table with
`gameserver/data/XML/vocations.xml`, so a change there fails CI until the
table is updated.

# Configuration

schedule-reminder reads one owner-written document, the registry, from a PRIVATE versioned
companion repository. The registry names where messages go, which channels are read, who the owner
is and how the bot token is found. Its shape is [config.schema.json](config.schema.json); every
table below is generated from that schema, [layout.json](layout.json) and the migrations, and the
prose around them covers workflows. Runtime DATA (the database, cursors, run records) follows the
same layout and is described in [DATA.md](DATA.md) and
[deployment.md](skills/schedule-reminder/reference/deployment.md).

## Selecting the Companion

`SCHEDULE_REMINDER_CONFIG` names the companion root; a value that names a missing directory fails.
Without it, the runtime uses an initialized `schedule-reminder-config` directory beside the source
checkout, proven by its origin or a `.companion` marker. With neither, every command that needs the
companion fails as uninitialized instead of guessing a path. `SCHEDULE_REMINDER_DATA_DIR` is retired:
a set value is refused with an instruction to use `SCHEDULE_REMINDER_CONFIG`. `AGENT_CENTER_CONFIG`
names a single registry file to read instead of the companion's `config/registry.json`; it is
validated against the same schema but carries no stamp, so keep it for probes and rehearsals.

## Starting a New Companion

Create an empty PRIVATE repository and clone it, then, from the source root:

```bash
export SCHEDULE_REMINDER_CONFIG=<private-clone>
python skills/schedule-reminder/scripts/config_cli.py init --config-dir "$SCHEDULE_REMINDER_CONFIG"
python skills/schedule-reminder/scripts/config_cli.py set registry /streams '{"reminders": {"webhook": "<https-webhook>"}}'
python skills/schedule-reminder/scripts/config_cli.py doctor
python skills/schedule-reminder/scripts/verify_config.py --capabilities store,remind
python skills/schedule-reminder/scripts/reminder.py init
```

`init` writes the `.companion` marker, the `.skill-config.json` stamp and the `.gitignore` generated
from `layout.json`; it never writes an example value. `set` and
`unset` change one value in the raw registry, validate it against the stored schema (the schema
without its required lists) and write it atomically, so filled defaults never reach the file. To
add a stream with its own Discord channel and category, `agent_center_admin.py ensure` writes that
one entry ([relay.md](skills/schedule-reminder/reference/relay.md)).

`config_cli.py doctor` reports the stamp, the stored and effective validity under the current
environment, and which source provides each secret, without printing a value. `verify_config.py`
adds the per-capability readiness the schema cannot express: `--capabilities` defaults to
`store,remind`; add `ingest,work` for inbound polling and agent work, which also need `guild_id`,
`big_brother /user_id` and the bot token. Neither opens the vault or calls Discord, so a passing
check does not prove that delivery works; `relay.py health` and one real send do.

## Bot Token

The `bot_token` secret resolves in this order, with no fallback after a failure:
`AGENT_CENTER_BOT_TOKEN` in the process environment; else `reader /bot_token_ref`, a
`cv://<record>/<credential>` reference resolved through the credvault Python library at the moment
of use; else an `AGENT_CENTER_BOT_TOKEN=<value>` line in the companion's `secrets/bot.env`, which the
generated `.gitignore` keeps out of history (a `track: local` secret).
Naming both the reference and the file is a configuration error. A reference that cannot be
resolved is reported with its cause (`BotTokenUnavailable`). When the registry uses a reference, the
interpreter the scheduled task runs (`pythonw.exe -B`) must be able to import credvault. The
registry holds no inline token, and no command prints the value.

## Upgrading After a Release

A release that changes the schema ships a migration. From the source root, with the scheduled task
paused:

```bash
python skills/schedule-reminder/scripts/config_cli.py migrate                 # the plan, no writes
python skills/schedule-reminder/scripts/config_cli.py migrate --apply --previous-release <installed version>
git -C "$SCHEDULE_REMINDER_CONFIG" diff --cached                             # review, then commit there
```

The plan prints file operations and masked pointers, never values. `--apply` needs every file it
reads or moves tracked and clean in the companion, writes in place, stages with git and prints the commit message
and the undo command; it never commits. Until the companion carries the current stamp, the runtime
treats the registry as unusable: relay and ingest write one stderr line and send nothing, so migrate
before resuming the task.

## Switching Companions

Point `SCHEDULE_REMINDER_CONFIG` at another initialized companion, then rerun `config_cli.py doctor`
and `verify_config.py`. Nothing is copied between companions. Stop the scheduled task before moving a
live database, and never copy an old database over newer work.

## First Setup

<!-- generated:config-setup -->
Discovery: `--config-dir`, then `SCHEDULE_REMINDER_CONFIG`, then `SCHEDULE_REMINDER_DATA_DIR` when it ends in `data`, then a proven sibling `schedule-reminder-config`.

```bash
python skills/schedule-reminder/scripts/config_cli.py init --config-dir <private-clone>
python skills/schedule-reminder/scripts/config_cli.py set registry /streams <value>
python skills/schedule-reminder/scripts/config_cli.py doctor
```

Optional groups:

- `registry /big_brother` is off while absent; turn it on with `set registry /big_brother/user_id <value>`.
- `registry /reader` is off while absent; turn it on with `set registry /reader/bot_token_ref <value>`.
<!-- /generated:config-setup -->

## Documents

<!-- generated:config-documents -->
| Document | Path | Shape | Activity |
|---|---|---|---|
| `registry` | `config/registry.json` | single | always active |
<!-- /generated:config-documents -->

## Fields

<!-- generated:config-fields -->
### `registry`

| Pointer | Type | Default | Scope | Override | Description |
|---|---|---|---|---|---|
| `/streams` | object | required | per-user |  | Named destinations, at least one; skills address them by name through relay.py --stream. |
| `/guild_id` | string | `""` | per-user |  | Discord server whose unregistered text channels inbound discovery may read; empty means none. Required by the ingest and work capabilities. |
| `/big_brother` | group | off while absent | | | The owner on Discord; off while absent, which leaves inbound replies, agent work and relay.py send --dm unavailable. |
| `/big_brother/user_id` | string | required | per-user |  | The only author whose replies count, and the recipient of direct messages. |
| `/reader` | group | off while absent | | | A credential-vault reference for the bot token; off while absent, when the bot_token secret comes from the environment or the secrets file. |
| `/reader/bot_token_ref` | string | required | per-user |  | A cv://<record>/<credential> name resolved through the credvault Python library at the moment of use; it names the token and never holds it. |
| `/commands` | object | `{}` | per-machine |  | Deterministic inbound command handlers by name, run in registry order before any agent sees the message; empty means none. |

- `/streams`: Each entry delivers by webhook, or by the bot into channel_id when it has no webhook. Entries are not filled with defaults; the readers apply the defaults listed under /streams/* themselves. Synthetic example: `{"reminders": {"webhook": "https://example.com/webhooks/reminders"}}`.
- `/guild_id`: Synthetic example: `"100000000000000001"`.
- `/big_brother/user_id`: Synthetic example: `"100000000000000002"`.
- `/reader/bot_token_ref`: The interpreter that runs the scheduled task must be able to import credvault. A reference that cannot be resolved is reported with its cause and never falls back to another source. Synthetic example: `"cv://example-record/bot-token"`.
- `/commands`: See skills/schedule-reminder/reference/inbound.md. Entries are not filled with defaults; the reader applies the /commands/* defaults itself.
<!-- /generated:config-fields -->

## Assets

<!-- generated:config-assets -->
No assets are declared.
<!-- /generated:config-assets -->

## Secrets

<!-- generated:config-secrets -->
Resolved only inside a run, first present source first; never printed.

| Secret | Sources in Order | Description |
|---|---|---|
| `bot_token` | `env:AGENT_CENTER_BOT_TOKEN`, `node:bot-token#AGENT_CENTER_BOT_TOKEN` | Discord bot token for channel delivery, inbound polling and owner DMs. The environment wins; registry /reader/bot_token_ref is consulted before the secrets file, and naming both the reference and the file is an error |
<!-- /generated:config-secrets -->

## Environment

<!-- generated:config-env -->
| Variable | Type | Description |
|---|---|---|
| `AGENT_CENTER_CONFIG` | string | Absolute path of a registry file to read instead of the companion's registry node; it is validated against the same schema. agent_center_admin.py sets it for its own probe. |
| `AGENT_CENTER_RELAY_DRYRUN` | string | Any nonempty value makes relay.py and the notification layer print what they would send instead of calling Discord. |
| `AGENT_EXEC_WORKSPACE` | string | Working directory for agent work orders that name none; default the home directory. |
| `AGENT_EXEC_ACT_TIMEOUT` | integer | Seconds one agent act round may run; default 1800. |
| `AGENT_EXEC_VERIFY_TIMEOUT` | integer | Seconds one verify round may run; default 600. |
| `AGENT_EXEC_STALL_ROUNDS` | integer | Rounds without progress before an approach is abandoned; default 3. |
| `AGENT_EXEC_CANCEL_POLL_SECONDS` | number | Seconds between cancellation checks during an agent run; default 30. |
| `CLAUDE_MACHINE_ROLE` | string | secondary refuses scheduled-task and reminder writes on this machine; unset means primary. Also read from the user environment in the Windows registry. |
| `CLAUDE_MACHINE_ID` | string | This machine's fixed id for per-machine paths; unset raises where one is needed. |
| `SCHEDULE_DB_PATH` | string | Database file instead of the store node on this machine's local disk; reminder.py --db overrides it. |
| `SCHEDULE_ACTION_WORKSPACE` | string | Workspace of the todo action being recorded; set by the action runner for its child commands. |
| `SCHEDULE_NOW` | string | RFC 3339 instant used as the current time, for rehearsals and dry runs. |
| `SCHEDULE_LAPSE_GRACE_DAYS` | integer | Days past due before the lapsed sweep closes an item; default 7. |
| `SCHEDULE_RELAY_CMD` | string | Command line that replaces in-process delivery for reminders; unset delivers through relay.py in process. |
| `SCHEDULE_RELAY_STREAM` | string | Registry stream reminders go to; default reminders. |
| `SCHEDULE_NOTIFICATION_LANGUAGE_POLICY` | string | Absolute path of the notification language rule module; without it and SCHEDULE_ROUTE_SCRIPTS_DIR, receipt-checked notifications refuse. |
| `SCHEDULE_ROUTE_SCRIPTS_DIR` | string | Directory holding notification_language.py, used when SCHEDULE_NOTIFICATION_LANGUAGE_POLICY is unset. |
| `SCHEDULE_RUN_ID` | string | Run id recorded on notification receipts when TASK_RUN_ID is unset. |
| `TASK_RUN_ID` | string | Run id of the calling scheduled task, recorded on notification receipts. |
<!-- /generated:config-env -->

## Versions

<!-- generated:config-versions -->
- Schema 1 (transform): Adopt config.schema.json; registry.json keeps its path and every key the readers use, while its version marker and comment keys are dropped and the stamp records the schema.
- Schema 2 (transform): Adopt layout.json: one tree with a description on every node. The registry moves to config/, channel cursors and reaction state into one folder per channel, staged inbound work and dispatch claims under data/inbound, agent work orders and todo-action workspaces under data/work; the live database, replica, logs, locks, prompts and scratch move to the machine-local root.
<!-- /generated:config-versions -->

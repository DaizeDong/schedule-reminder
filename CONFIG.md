# Configuration

schedule-reminder reads one settings file, `registry.json`, from a PRIVATE versioned companion
repository. The registry names where reminders go, which channels are read and how the bot token is
found. The task database is separate and is described under Private Runtime Storage in
[deployment.md](skills/schedule-reminder/reference/deployment.md).

## Selecting the Companion

`SCHEDULE_REMINDER_CONFIG` names the companion root; a value that names a missing directory fails.
Without it, the resolver uses an initialized `schedule-reminder-config` directory beside the source
checkout. With neither, every command that needs the companion fails as uninitialized instead of
guessing a path. `AGENT_CENTER_CONFIG` selects only the registry **file** and never the companion root, so
registry readers can use a file elsewhere while state stays in the selected companion. Keep the two
consistent unless the split is deliberate.

## First Setup

Create the PRIVATE companion repository first, then, from the source root:

```bash
export SCHEDULE_REMINDER_CONFIG=<private-companion>
python skills/schedule-reminder/scripts/init_config.py --out "$SCHEDULE_REMINDER_CONFIG"
# Fill registry.json with the destinations this installation uses.
python skills/schedule-reminder/scripts/verify_config.py --json
python skills/schedule-reminder/scripts/reminder.py init
```

`init_config.py` writes a blank `registry.json` and never overwrites an existing one, so rerunning it
keeps credentials and unknown fields. A destination inside the public source tree is refused.

`verify_config.py` checks field shapes locally for the selected capabilities (`--capabilities`,
default `store,remind`; add `ingest,work` for inbound and agent work). It never opens the vault, never
calls Discord and never prints credential values, so a passing check does not prove that delivery
works. `--config <file>` checks an explicit registry file.

## Registry Fields

The registry is a JSON object saved as UTF-8 without a byte-order mark; unknown fields are preserved.
`schema_version` may be absent; if present it must be `1`.

| Field | Meaning |
| --- | --- |
| `streams` | Required, nonempty: one entry per named destination |
| `streams.<name>.webhook` | HTTPS webhook for that stream, or use `channel_id` with the bot |
| `streams.<name>.channel_id` | Decimal channel id for bot delivery; needs a bot token |
| `streams.<name>.inbound`, `.listen` | Optional booleans controlling inbound polling |
| `reader.bot_token_ref` | `cv://<record>/<credential>` reference resolved through the credvault Python library at use |
| `reader.bot_token` | Inline token for an install without a credential vault; never together with `bot_token_ref` |
| `guild_id` | Decimal guild id, required for `ingest` and `work` |
| `big_brother.user_id` | The owner's user id, required for `ingest` and `work`: the only author whose replies count, and the target of `relay.py send --dm` |
| `commands` | Deterministic inbound command handlers ([inbound.md](skills/schedule-reminder/reference/inbound.md)) |

## Bot Token

`AGENT_CENTER_BOT_TOKEN` in the process environment overrides both registry fields; it is the way to
inject a token on a machine without a vault key. Setting both `bot_token_ref` and `bot_token` is a
configuration error. A reference that cannot be resolved is reported with its cause
(`BotTokenUnavailable`) and never falls back to an inline copy. When the registry uses
`bot_token_ref`, the credvault package must be importable by the interpreter the scheduled task runs
(`pythonw.exe -B`). Credential values live only in the PRIVATE companion.

## Switching Configurations

To switch, point `SCHEDULE_REMINDER_CONFIG` at another initialized companion (and `AGENT_CENTER_CONFIG`
at its registry, if you set it), then rerun `verify_config.py`. Nothing is copied between companions.
Stop the scheduled task before moving a live database, and never copy an old database over newer
work.

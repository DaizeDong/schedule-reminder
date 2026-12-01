# Deployment

Load this file when installing the skill, initializing or moving the PRIVATE companion, changing
the scheduled task, or diagnosing `health` and the tick.

## Scheduled Task

One Windows task, **ScheduleReminderTick**, runs `scripts/tick.py` every 5 minutes. It is declared in
the repository's `automation/tasks.json` (paths only through `${SKILL_ROOT}` and `${COMPANION_ROOT}`) and
installed by the task registration authority (background-task-core `install-skill`), which generates
its launcher; the companion's optional `automation/tasks.local.json` holds this machine's choices. `tick.py` runs three steps in order,
each with its own result in the JSON summary; the exit code is the number of steps that raised:

| Step | Runs | Needs |
|---|---|---|
| work | `agent_tick.run()`: reap finished agent orders, launch the next queued one | store, relay, llmcall |
| remind | `store.tick()`: fire due reminders | store, relay |
| ingest | `ingest_tick.run()`: poll every readable channel, dispatch replies (budget `TASK_LIMIT_S`) | store, relay, llmcall |

`tick.py --only remind` (or `work`, `ingest`) runs one step; `--no-post` makes reminders a dry run
and skips channel confirmations.

Reminders live on the primary machine only: on a secondary machine (`CLAUDE_MACHINE_ROLE=secondary`)
every write refuses with `secondary machine: do this on the primary` and reads stay open. `import-text`
may rebuild a missing database directly under the companion's `data/replica/` (the read-only copy a
secondary machine reads). Change the task by editing the manifest or the companion override
and running `install-skill` again; this repository ships no installer of its own.

## Private Runtime Storage

Set `SCHEDULE_REMINDER_CONFIG` to an initialized PRIVATE versioned companion root (`scripts/init_config.py
--out <root>`, then `scripts/verify_config.py --json`). Its `data` directory is the default DATA home;
`SCHEDULE_REMINDER_DATA_DIR` may select another PRIVATE location. `AGENT_CENTER_CONFIG` selects the
registry **file**. `SCHEDULE_DB_PATH` overrides `<data>/db.sqlite3`, and `reminder.py --db` overrides
that. A write destination inside the public source tree or Git metadata is refused, and a write below
an uninitialized companion fails instead of creating it. There is no in-repo fallback. To switch
between configurations, point `SCHEDULE_REMINDER_CONFIG` at another initialized companion (or pass
`verify_config.py --config <registry>`) and rerun `verify_config.py`; nothing is copied between them.

## Registry

`registry.json` (UTF-8 without BOM) is a JSON object; unknown fields are preserved. `streams` is the
one required field.

| Field | Meaning |
| --- | --- |
| `streams.<name>.webhook` | HTTPS webhook for that stream, or use `channel_id` with the bot |
| `streams.<name>.channel_id` | Decimal channel id for bot delivery |
| `streams.<name>.inbound`, `.listen` | Optional booleans controlling inbound polling |
| `reader.bot_token_ref` | `cv://<record>/<credential>` reference resolved through credvault (or `reader.bot_token` inline, never both) |
| `guild_id` | Decimal guild id, required for inbound |
| `big_brother.user_id` | The owner's user id: the only author whose replies count, and the target of `relay.py send --dm` |
| `commands` | Deterministic inbound command handlers ([inbound.md](inbound.md)) |

`AGENT_CENTER_BOT_TOKEN` in the environment overrides both token fields. Credential values live only
in the PRIVATE companion; the doctor never prints them and never opens the vault.

## Database

Initialize or additively upgrade the database with `reminder.py init`; reads do not migrate. The
SQLite file itself is not committed to the companion: `reminder.py export-text --out <dir>` writes
one `<table>.jsonl` per table, receipts and counters included (sorted, one JSON object per line), and the nightly companion sync
commits those instead. `reminder.py import-text --from <dir>` rebuilds a missing database from them.
Do not copy a live WAL database as an ordinary file.

`SCHEDULE_ACTION_WORKSPACE` must name an existing absolute directory inside the PRIVATE data
directory; each agent action creates its work UUID directory there. The companion tracks only the
summary of a finished agent run (`request.txt`, `events.jsonl`, each approach's `last.json` and
`answer.txt`); prompts, logs and workspaces stay local.

## Health

`reminder.py health` runs SQLite `quick_check` on an immutable read of the database and reports
`relay_ok` when the relay registry exists. It starts no process and sends nothing. Task Scheduler's
last run time and last result are the record of whether the tick ran.

When the registry names the bot token by `reader.bot_token_ref`, the credvault package must be
importable by the interpreter the task uses (`pythonw.exe -B`). A tick that cannot resolve the
reference logs `BotTokenUnavailable` with the cause; it reads no other copy of the token.

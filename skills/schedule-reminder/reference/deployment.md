# Deployment

Load this file when installing the skill, changing the scheduled task, locating runtime DATA or the
database, or diagnosing `health` and the tick.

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
may rebuild a missing database in the folder of the local `replica` node (the read-only copy a
secondary machine reads). Change the task by editing the manifest or the companion override
and running `install-skill` again; this repository ships no installer of its own.

## Private Runtime Storage

The companion root, the registry fields, first setup, upgrades and switching are in
[CONFIG.md](../../../CONFIG.md); read it when installing, changing the registry, resolving the bot
token or switching companions. Every stored file is a node of [layout.json](../../../layout.json),
listed with its description in [DATA.md](../../../DATA.md): versioned records in the companion,
the live database, logs, locks and scratch in this machine's local root. `SCHEDULE_DB_PATH`
overrides the local `store` node, and `reminder.py --db` overrides that. A write destination inside the public
source tree or Git metadata is refused, and a write below an uninitialized companion fails instead of
creating it. There is no in-repo fallback.

## Database

Initialize or additively upgrade the database with `reminder.py init`; reads do not migrate. The
SQLite file itself is not committed to the companion: `reminder.py export-text` writes the
`store-export` node, one `<table>.jsonl` per table, receipts and counters included (sorted, one JSON
object per line), and the nightly companion sync commits those instead. `reminder.py import-text`
rebuilds a missing database from them. Both take `--out` / `--from` to name another folder.
Do not copy a live WAL database as an ordinary file.

`SCHEDULE_ACTION_WORKSPACE` must name an existing absolute directory inside the PRIVATE data
directory; each agent action creates its work UUID directory there. The companion tracks only the
summary of a finished agent run (`request.txt`, `events.jsonl`, each approach's `last.json` and
`answer.txt`); prompts, logs and workspaces stay local.

## Health

`reminder.py health` runs SQLite `quick_check` on an immutable read of the database and reports
`relay_ok` when the relay registry exists. It starts no process and sends nothing. Task Scheduler's
last run time and last result are the record of whether the tick ran.

A tick that cannot resolve `reader.bot_token_ref` logs `BotTokenUnavailable` with the cause and reads
no other copy of the token; the interpreter requirement is under Bot Token in
[CONFIG.md](../../../CONFIG.md).

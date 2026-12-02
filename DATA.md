# Private Data and Recovery

Read this to see where schedule-reminder keeps its real data, which parts are versioned, and how to
set up, inspect, back up and restore the store. Every companion path, with its purpose, producer,
consumer, retention class and restore rule, is declared in
[storage.contract.json](storage.contract.json). Selecting the companion and editing `registry.json`
are in [CONFIG.md](CONFIG.md).

## Where Data Lives

All real data lives in the PRIVATE `schedule-reminder-config` companion, never in this repository:

- `registry.json` and `automation/tasks.local.json` at the companion root.
- `data/`, the default DATA home: the live SQLite database, its text export, notification payload
  snapshots and agent action workspaces. `SCHEDULE_REMINDER_DATA_DIR` may select another PRIVATE
  location, `SCHEDULE_DB_PATH` overrides the database file, and `reminder.py --db` overrides that.
- `state/`: inbound cursors, pending inbox files, reaction baselines and durable inbound records.
- `agent-runs/`: one directory per work order run.

## Missing Companion and Refused Writes

Without a resolvable companion, every command that needs it stops with
`Uninitialized: clone the PRIVATE schedule-reminder-config companion or set SCHEDULE_REMINDER_CONFIG`
instead of guessing a path. A write destination inside this source tree or its Git metadata, or one
reached through a link, is refused before any file is created, and an explicit `--db` path gets the
same check. There is no fallback into this repository. Reads never migrate the database; only
`reminder.py init` does.

## What Is Versioned

The live database is not committed: it is a binary WAL file that changes on every write. The nightly
companion sync runs `reminder.py export-text --out data/export`, which writes one sorted
`<table>.jsonl` per table, receipts and counters included, and commits those. Of each agent run only
the summary is committed (`request.txt`, `events.jsonl`, each approach's `last.json` and each
round's `answer.txt`); prompts, raw executor records, verify output, run logs and workspaces stay on
the machine that ran them. Locks and `state/ingest_tick.log` are never committed. The contract marks
each of these local-only paths `transient` with its reason.

## Initialize and Inspect

1. Create the PRIVATE companion repository, then run `init_config.py --out <companion>` and fill
   `registry.json` ([CONFIG.md](CONFIG.md#first-setup)).
2. Run `reminder.py init` to create or additively upgrade the database.
3. Run `reminder.py health` for an immutable `quick_check` of the database and the relay registry
   state; it starts no process and sends nothing.

To check that every file in the companion is declared and see the size of each artifact, run from a
skill-smith checkout:

```bash
python skills/skill-smith/scripts/storage_contract.py check --repo <schedule-reminder> --companion <companion> --json
```

## Retention

Items, events and receipts stay in the database: the CLI has no delete verb, and finished items
keep their `done` state and audit trail. Companion history keeps earlier exports. A run summary
stays while its work order's item exists. Cursors and inbound records stay while their stream is
configured; a missing cursor makes the next ingest start from the channel's recent history. Action
workspaces under `data/todo-actions/` keep their report and evidence while the action's item exists.
Nothing in this skill deletes companion files on a schedule.

## Restore and Relocate

Restore by cloning the companion and pointing `SCHEDULE_REMINDER_CONFIG` at it, then run
`reminder.py import-text --from data/export` to rebuild a missing database, `verify_config.py` and
`reminder.py health`. A secondary machine reads a database rebuilt under `data/replica/`. Stop the
scheduled task before moving a live database, never copy a live WAL database as an ordinary file, and
never copy an old database over newer work. To switch companions, follow Switching Configurations in
[CONFIG.md](CONFIG.md#switching-configurations); nothing is copied between companions.

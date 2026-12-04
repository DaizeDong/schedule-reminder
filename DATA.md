# Private Data and Recovery

Read this to see where schedule-reminder keeps its real data, which parts are versioned, and how to
set up, inspect, back up and restore the store. [layout.json](layout.json) is the only definition of
what may live in the companion: one tree with a description on every node, designed from what the
skill does. Code asks for a node by its address and the tree decides the path. Selecting the
companion and editing the registry are in [CONFIG.md](CONFIG.md).

## Where Data Lives

All real data lives outside this repository. The PRIVATE `schedule-reminder-config` companion holds
what must survive and be versioned; this machine's local root
(`%LOCALAPPDATA%/skill-local/schedule-reminder-<id8>/`, where `<id8>` comes from the companion path)
holds the live database and what can be lost or rebuilt.

<!-- generated:layout -->
Generated from `layout.json`. Code asks for an address; the tree decides the path.

- `config/`: owner-written settings, never written by the skill
  - `registry.json` `registry`: Streams, the owner, the bot token reference and inbound command handlers; overrides only, never copies of defaults (validated by `config.schema.json` document `registry`).
- `secrets/`: credentials, never printed
  - `bot.env` `bot-token`: The bot token as one AGENT_CENTER_BOT_TOKEN=value line, for an install that neither injects the variable nor names a vault reference (written by the owner; local, ignored, recovery credential-store; secret `bot_token`).
- `data/`: everything else the skill keeps
  - `export/{table}.jsonl` `store-export`: Text record of the store, one file per table, receipts and counters included; the versioned form of the live database and what a restore imports.
  - `notifications/{payload}.txt` `notifications`: Prepared payload a notification receipt names, kept while that receipt is kept so the send can be reconciled.
  - `inbound/` `inbound`: Everything the bus has read: where each channel was read up to, and the work staged from it.
    - `channels/{channel}/` `channels`: One folder per channel the bus reads, keyed on the channel id so a rename never re-reads history.
      - `cursor.txt` `channel-cursor`: Id of the last message read; a missing cursor makes the next poll start from recent history.
      - `reactions-seen.json` `channel-reactions`: Owner reactions already staged and the reaction counts last read, bounded to the recent window.
      - `reaction-baseline.json` `channel-baseline`: Reactions present when the channel was first admitted, so old reactions are never staged as new.
    - `records/{record}.json` `inbound-records`: Durable record of every staged message or reaction and its command result, kept while it is pending or may be retried.
    - `claims/{claim}.json` `dispatch-claims`: One claim per dispatched message, so a message read twice runs once.
  - `work/` `work`: Work the owner delegated: agent work orders and the outputs of todo actions.
    - `orders/{order}/` `orders`: One folder per agent work order, named by the order's run directory.
      - `request.txt` `order-request`: The work order as the runner received it.
      - `events.jsonl` `order-events`: Append-only lifecycle events: enqueue, launch, stall, stop and finish.
      - `attempts/` `order-attempts`: Per attempt, approach and round, the executor's answer and an approach's final state; prompts and raw records stay local.
    - `actions/` `actions`: Workspaces of todo actions, one folder per action, holding its report and evidence; the action runner writes them (written by the importer).
- local, `%LOCALAPPDATA%/skill-local/schedule-reminder-<id8>/`: losable caches, logs and scratch
  - `store.sqlite3` `store`: Live database of items, events, receipts and work actions, with its WAL files; on a local disk, written by the primary, exported nightly to store-export (rebuild: `python skills/schedule-reminder/scripts/reminder.py import-text`).
  - `replica/store.sqlite3` `replica`: Read-only copy a secondary machine reads, rebuilt from store-export (rebuild: `python skills/schedule-reminder/scripts/reminder.py --db <replica> import-text`).
  - `owner-dm.txt` `owner-dm`: Owner id and direct-message channel id, so the direct message is opened once; asked again when missing.
  - `logs/ingest.log` `ingest-log`: Diagnostic log of the inbound step; the durable outcome is the inbound record.
  - `locks/` `locks`: Cross-process lock files, one per locked record; recreated on use.
  - `orders/{order}/` `order-scratch`: Per work order, what stays on the machine that ran it.
    - `run.log` `order-log`: Runner process output.
    - `rounds/` `order-rounds`: Per attempt, approach and round, the prompt sent, the raw executor record and the verify output.
  - `workspaces/` `order-workspaces`: Working folders for orders that name no usable folder of their own, one per action identity.
  - `verify/` `verify-scratch`: Working folder of a verify command that has no workspace; empty after each verification.

Skeleton: `.companion`, `.skill-config.json`, `README.md`, `.gitignore`, `automation/tasks.local.json`.
<!-- /generated:layout -->

`SCHEDULE_DB_PATH` names another database file than the `store` node, and `reminder.py --db`
overrides that. To print any node's path, run
`python -m fleet_guards.layout_cli path <schedule-reminder> <address> [name=value ...]`.

## Missing Companion and Refused Writes

Without a resolvable companion, every command that needs it stops with
`Uninitialized: clone the PRIVATE schedule-reminder-config companion or set SCHEDULE_REMINDER_CONFIG`
instead of guessing a path. A write destination inside this source tree or its Git metadata, or one
reached through a link, is refused before any file is created, and an explicit `--db` path gets the
same check. There is no fallback into this repository. Reads never migrate the database; only
`reminder.py init` does.

## What Is Versioned

Everything under the companion's `config/` and `data/` is versioned. The live database is not: it is
a binary WAL file that changes on every write, so it is the local `store` node, and the nightly
companion sync runs `reminder.py export-text`, which writes the `store-export` node (one sorted
`<table>.jsonl` per table, receipts and counters included). Of each work order the companion keeps
the request, the events and each round's answer; prompts, raw executor records, verify output and
the runner log stay in the local `order-scratch` node of the machine that ran them. Locks, the inbound
log, the owner's direct-message channel cache and order workspaces are local too. A file bot token
(`secrets/bot.env`) is ignored, since it is a `track: local` secret.

## Initialize and Inspect

1. Create the PRIVATE companion repository, initialize it and fill the registry
   ([CONFIG.md](CONFIG.md#first-setup)).
2. Run `reminder.py init` to create or additively upgrade the database.
3. Run `reminder.py health` for an immutable `quick_check` of the database and the relay registry
   state; it starts no process and sends nothing.

To check that every file in the companion is owned by a node and see the size of each, run from a
skill-smith checkout:

```bash
python skills/skill-smith/scripts/storage_contract.py check --repo <schedule-reminder> --companion <companion> --json
```

## Retention

Items, events and receipts stay in the database: the CLI has no delete verb, and finished items
keep their `done` state and audit trail. Companion history keeps earlier exports. A work order's
records stay while its item exists. Channel cursors and inbound records stay while their channel is
read; a missing cursor makes the next ingest start from the channel's recent history. Action
workspaces keep their report and evidence while the action's item exists. Nothing in this skill
deletes companion files on a schedule.

## Restore and Relocate

Restore by cloning the companion and pointing `SCHEDULE_REMINDER_CONFIG` at it, then run
`reminder.py import-text` to rebuild a missing database from `store-export`, `config_cli.py doctor`,
`verify_config.py` and `reminder.py health`. A secondary machine reads the local `replica` node,
rebuilt from the same export. Stop the scheduled task before moving a live database, never copy a
live WAL database as an ordinary file, and never copy an old database over newer work. To switch
companions, follow Switching Companions in [CONFIG.md](CONFIG.md#switching-companions); nothing is
copied between companions.

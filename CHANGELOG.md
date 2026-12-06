# Changelog

## [1.3.0] - 2026-12-06

- Add a Claude Code marketplace for schedule-reminder and publish the skill description there in English and Chinese.
- Document installation and runtime requirements in both READMEs. Compare four alternatives using their own documentation and record a local reminder CLI run.

## [1.2.2] - 2026-12-04

### Fixed

- Refreshed the vendored config loader and CLI from skill-smith v4.2.1: `config_cli.py migrate` accepts a `*` pattern in the last segment of a `data_moves` source, and the loader marks nodes under a pinned data node so a pinned config document passes the config check.

## [1.2.1] - 2026-12-04

### Fixed
- `SCHEDULE_REMINDER_DATA_DIR` is refused with a rename instruction to `SCHEDULE_REMINDER_CONFIG`, as schema 2 requires; the vendored `skill_config.py` no longer honours it.
- The schema 2 transition declares `local_moves` for this machine's untracked files: `secrets/secrets.env` to `secrets/bot.env`, and the database, replica, ingest log, workspaces, verify scratch and run logs to the machine-local root.

### Added
- `config_cli.py migrate --inventory-local` records this machine's untracked companion and machine-local files (path, size, sha256, never values) in `.git/skill-migrate/`; `--apply` also writes `plan.json`, pre-images and a progress log there; `--apply --local-only` moves the recorded files after another machine pulls a migrated companion; `--finish` deletes the workspace.

## [1.2.0] - 2026-12-04

### Added
- `layout.json`: the companion is one tree with a description on every node, designed from what the skill does. Code reaches every file by address through `fleet_guards.runtime`; `DATA.md` renders the tree.
- Migration 1 to 2 (`config_cli.py migrate`): the registry moves to `config/registry.json`; each channel's cursor, reaction seen-set and baseline move into `data/inbound/channels/<channel id>/`; staged inbound records and dispatch claims go under `data/inbound/`; work orders (`request.txt`, `events.jsonl`, each round's answer) under `data/work/orders/`; todo-action workspaces under `data/work/actions/`. Files of the reader retired before schema 1 (stream-name cursors, inbox files) and the owner DM cache are dropped; history keeps them.
- `reminder.py export-text` and `import-text` default to the `store-export` node.

### Changed
- The live database, the secondary replica, the inbound log, locks, prompts, raw executor records, verify output, runner logs and order workspaces live in the machine-local root (`%LOCALAPPDATA%/skill-local/schedule-reminder-<id8>/`), never in the companion. `SCHEDULE_DB_PATH` still overrides the database file.
- Reaction seen-sets are keyed on the channel id instead of the stream name.
- Lock files live in the local `locks` node instead of beside the record they guard.
- Notification payload snapshots go to the `notifications` node; receipts record `notifications/<id>.txt`.
- The bot token file is `secrets/bot.env` (ignored, a `track: local` secret).
- The scheduled task's health check drops the database-age artifact; the run-age check stays.

### Removed
- `storage.contract.json`, replaced by `layout.json`.
- `SCHEDULE_REMINDER_DATA_DIR` and `AGENT_CENTER_RUNS`: every path comes from the layout and the companion.

## [1.1.1] - 2026-12-02

### Added
- `README_CN.md`, a full Simplified Chinese README; both READMEs carry the language switcher and their generated badge and documentation blocks.
- `.skill-profile.json` records `creator_language: zh-CN`.

## [1.1.0] - 2026-12-02

### Added
- `config.schema.json` defines the registry: every field with its type, default, scope and description, the `bot_token` secret and every runtime variable. `CONFIG.md` generates its tables from it.
- `scripts/config_cli.py` (`where`, `init`, `set`, `unset`, `show`, `doctor`, `migrate`) and the read-only loader `scripts/skill_config.py`; the companion carries a `.skill-config.json` stamp.
- Migration 0 to 1: `registry.json` keeps its path and every key the readers use; the `version` marker, `guild_name`, the descriptive `big_brother` keys, `reader.note` and underscore comment keys are dropped.
- The bot token can come from `AGENT_CENTER_BOT_TOKEN=<value>` in the companion's `secrets/secrets.env`.

### Changed
- `relay.py`, `ingest.py` and `verify_config.py` read the registry through the loader: an invalid or unstamped registry is reported with a masked message and the fix, and relay and ingest send nothing for it.
- The profile record is `.skill-profile.json`; the README carries the generated badge row.

### Removed
- The inline `reader.bot_token`; use `AGENT_CENTER_BOT_TOKEN`, `reader.bot_token_ref` or `secrets/secrets.env`.
- `init_config.py` (replaced by `config_cli.py init`) and `config.contract.json`.

## [1.0.1] - 2026-12-02

### Changed
- Companion selection, first setup, the registry fields, the bot token and switching companions move from `reference/deployment.md` to `CONFIG.md`; `SKILL.md` loads it when the companion or `registry.json` is the question.
- `SKILL.md` links each hard rule's reason in `PHILOSOPHY.md`.

## [1.0.0] - 2026-12-01

Changes since `72d2429`; earlier history is in git.

### Changed
- One scheduled task, `ScheduleReminderTick`, declared in `automation/tasks.json`, runs `tick.py` every 5 minutes: the work step, the remind step, then the inbound poll. `--only` runs one step, and the exit code counts the steps that raised.
- `relay.py` is the only Discord path. With `--idempotency-key` it prints a delivery receipt; attachments, explicit channels and `--mention-user` go through the bot; `relay.py edit` replaces a sent bot message.
- The bot token resolves through one resolver: `AGENT_CENTER_BOT_TOKEN`, a `cv://` `reader.bot_token_ref`, or an inline `reader.bot_token`; a registry with both fields is a configuration error.
- `export-text` writes every table, including meta and receipts, and `import-text` rebuilds a missing database, also into the companion's `data/replica/` on a secondary machine.
- On a secondary machine (`CLAUDE_MACHINE_ROLE=secondary`) reminder writes and relay sends refuse with exit 3; reads stay open.
- Each agent work order runs in its own Job Object; a stop terminates the job and releases the slot once the job is empty. An order completes on its own verification command or on the executor's summary.
- Storage resolves only through `SCHEDULE_REMINDER_CONFIG` or `SCHEDULE_REMINDER_DATA_DIR`; an unset companion fails as uninitialized instead of guessing a path, and `AGENT_CENTER_CONFIG` selects only the registry file.
- `init_config.py` and `verify_config.py` move to `skills/schedule-reminder/scripts/`.
- The reference is split by load condition into `cli.md`, `relay.md`, `inbound.md`, `work-orders.md`, `notification-receipts.md` and `deployment.md`.

### Removed
- The daily digest aggregator and the relay digest command.
- The companion inbox that queued reminder writes from a secondary machine.
- The independent second-model review of completed work orders.
- The runtime PRIVATE-visibility proof at write time; publication is checked by the commit-time hooks.
- The test suite and the synthetic `examples.json`.


# Changelog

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


# schedule-reminder

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->

Track todos, events and progress in a crash-safe SQLite store; fire due reminders via Discord through one stable CLI/JSON API.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.2.1](https://img.shields.io/badge/Version-v1.2.1-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

## What It Is

schedule-reminder is a Claude Code skill and a base other skills build on: they write reminders into
it and read task progress out of it through the versioned CLI/JSON surface (`api_version`), never the
database. It also carries the Agent Center bus: `relay.py` is the single Discord egress, and the
inbound half turns owner replies in Discord into pool changes or agent work orders.

It is not a calendar sync, a general Discord bot or a one-shot notifier; for a message with nothing
to persist, call the relay directly. How it works and every command are in
[SKILL.md](skills/schedule-reminder/SKILL.md).

```json
{"api_version": "1.0.0", "ok": true, "item": {"id": "00000000-0000-7000-8000-000000000061",
 "kind": "task", "title": "Prepare AcmeCorp report", "state": "pending", "progress": 0,
 "due_at": "2031-06-12T10:00:00.000000+00:00", "source": "my-skill", "idempotency_key": "my-skill:61"}}
```

## Install

```bash
git clone https://github.com/DaizeDong/schedule-reminder.git ~/.claude/plugins/schedule-reminder
python -m pip install -r requirements.txt
# plus the fleet_guards package (the companion resolver), installed from its source
```

Configuration and every durable record live only in a PRIVATE versioned companion repository named
by `SCHEDULE_REMINDER_CONFIG`; the live database, logs and scratch stay on this machine's local disk.
[DATA.md](DATA.md) lists every stored file, generated from [layout.json](layout.json). Create the companion, run `skills/schedule-reminder/scripts/config_cli.py init`, set
the registry streams, then run `skills/schedule-reminder/scripts/verify_config.py` and
`skills/schedule-reminder/scripts/reminder.py init`. Every registry field, the bot token, upgrades
and switching companions are in [CONFIG.md](CONFIG.md), generated from
[config.schema.json](config.schema.json). Storage overrides, the database and the
5-minute task declared in [automation/tasks.json](automation/tasks.json) are described in
[deployment.md](skills/schedule-reminder/reference/deployment.md). This repository ships no task
installer; a registration tool that reads the manifest installs it.

## Limits

- SQLite 3.51.3 or later is recommended (earlier versions have a WAL-reset corruption bug); `health` warns.
- Recurrence uses rolling expansion of a supported RRULE subset.
- Keep the database on a local disk, never a synced or network folder.
- Agent work needs llmcall's process containment and cleanup evidence; without it a run stays unresolved.

## Documentation

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)
- [DATA.md](DATA.md)
- [PHILOSOPHY.md](PHILOSOPHY.md)
<!-- /generated:docs -->

## Acknowledgements and Citation

Built with [skill-smith](https://github.com/DaizeDong/skill-smith) (MIT); schedule-reminder keeps its own [LICENSE](LICENSE). To cite schedule-reminder, use [CITATION.cff](CITATION.cff) ("Cite this repository" on GitHub).

## License

MIT, see [LICENSE](LICENSE).

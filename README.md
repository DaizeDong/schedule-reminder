# schedule-reminder

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->

Use this Claude Code skill on Windows to track todos and deadlines across sessions and get a Discord reminder when work is due.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.3.0](https://img.shields.io/badge/Version-v1.3.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

Other skills can add a deadline, check what is overdue, or mark a task done through the same
versioned JSON CLI. The scheduled task checks SQLite every five minutes and picks up overdue
reminders after the machine wakes. In configured Discord channels, you can also reply to update
a task or request agent work. [Skill and commands](skills/schedule-reminder/SKILL.md)

## Alternatives

<!-- generated:comparison -->
| Project | Where You Work | What You Can Do |
|---|---|---|
| **[schedule-reminder](skills/schedule-reminder/SKILL.md)** | Claude Code and a local SQLite database | Track task progress across sessions and send due reminders to Discord |
| [Reminder Bot](https://reminder-bot.com/help/create_reminder) | Discord slash command or web dashboard | Schedule a message with `/remind` and mention a user or role |
| [Todoist CLI](https://github.com/todoist/todoist-cli#usage) | Todoist account and the `td` CLI | Add a task in natural language and list today’s and overdue tasks with `td today` |
| [Apple Ecosystem MCP](https://github.com/abhinavag-svg/apple-ecosystem-mcp#capabilities) | Apple Reminders and Calendar on a Mac | Manage reminder lists and review overdue items alongside calendar events |
| [Reminders Bridge](https://github.com/brianharms/reminder-watch#how-it-works) | Apple Reminders lists shared between iPhone and Mac | Send a prompt from the phone to Claude Code on the Mac and read the result on the phone |

Project documentation checked on 2026-12-06.

- In a fresh local database, the CLI returned one synthetic task at its deadline. After `done`, progress was 100% and the same `due` query returned zero tasks. (2026-12-06, [evidence](skills/schedule-reminder/reference/cli.md#verbs))
<!-- /generated:comparison -->

## Install

In Claude Code 2.1.275 or later, use the first command. For the skills CLI, use the second.

<!-- generated:install -->
```text
/plugin install schedule-reminder --marketplace DaizeDong/schedule-reminder
```

```bash
npx skills add DaizeDong/schedule-reminder
```
<!-- /generated:install -->

For runtime setup, work from a full checkout of this repository. The scripts use its root schema
and storage layout. Install [fleet-guards](https://github.com/DaizeDong/fleet-guards) in the Python
environment that runs the skill. Installing the full [requirements](requirements.txt) also requires
access to the private `llmcall` package used for agent work.

Create a private companion repository, set `SCHEDULE_REMINDER_CONFIG` to its path, and follow
[Starting a New Companion](CONFIG.md#starting-a-new-companion) to configure Discord and initialize
SQLite. For automatic delivery, register the [Windows scheduled task](skills/schedule-reminder/reference/deployment.md#scheduled-task)
on the primary machine.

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

# schedule-reminder

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

在 Windows 上用 Claude Code 记待办、设截止时间。换个会话也能接着查进度，到期会在 Discord 收到提醒。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.3.0](https://img.shields.io/badge/Version-v1.3.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

其他技能也能通过同一套带版本号的 JSON 命令行接口添加截止时间、查询逾期任务或把任务标为完成。计划任务每五分钟查一次本地 SQLite 数据库，电脑从睡眠中唤醒后会补发到期提醒。在已配置的 Discord 频道里，你还可以回复消息，更新任务或让代理接手工作。[用法和命令](skills/schedule-reminder/SKILL.md)

## 同类项目

<!-- generated:comparison -->
| 项目 | 使用环境 | 能做什么 |
|---|---|---|
| **[schedule-reminder](skills/schedule-reminder/SKILL.md)** | Claude Code 和本机 SQLite 数据库 | 跨会话跟踪任务进度，在 Discord 收到到期提醒 |
| [Reminder Bot](https://reminder-bot.com/help/create_reminder) | Discord 斜杠命令或网页控制台 | 用 `/remind` 定时发消息，可在消息里提及用户或角色 |
| [Todoist CLI](https://github.com/todoist/todoist-cli#usage) | Todoist 账号和 `td` 命令行 | 用日常语言添加任务，用 `td today` 查看今天到期和已经逾期的任务 |
| [Apple Ecosystem MCP](https://github.com/abhinavag-svg/apple-ecosystem-mcp#capabilities) | Mac 上的提醒事项和日历 | 管理提醒事项列表，把逾期事项和日历安排放在一起查看 |
| [Reminders Bridge](https://github.com/brianharms/reminder-watch#how-it-works) | iPhone 和 Mac 同步的提醒事项列表 | 从手机给 Mac 上的 Claude Code 派任务，再回到手机看结果 |

资料核对日期为 2026-12-06，项目链接指向各自的说明。

- 在一个新建的本地数据库里，运行 `due` 查到一条到期的示例任务。用 `done` 完成它后，进度变为 100%，再用相同的时间查询，到期任务为零。 (2026-12-06, [证据](skills/schedule-reminder/reference/cli.md#verbs))
<!-- /generated:comparison -->

## 安装

在 Claude Code 2.1.275 或更新版本中使用第一条命令。使用 skills CLI 时，运行第二条。

<!-- generated:install -->
```text
/plugin install schedule-reminder --marketplace DaizeDong/schedule-reminder
```

```bash
npx skills add DaizeDong/schedule-reminder
```
<!-- /generated:install -->

运行脚本需要完整的仓库，脚本会读取仓库根目录里的配置规范和存储布局。请在运行技能的 Python 环境中安装 [fleet-guards](https://github.com/DaizeDong/fleet-guards)。安装[完整依赖](requirements.txt)还需要有权访问私有的 `llmcall` 包，代理执行任务时会用到它。

创建一个私有伴生仓，把 `SCHEDULE_REMINDER_CONFIG` 指向它，再按[初始化说明](CONFIG.md#starting-a-new-companion)配置 Discord 并初始化 SQLite。要自动发送提醒，还需在主机上注册 [Windows 计划任务](skills/schedule-reminder/reference/deployment.md#scheduled-task)。

## 局限

- 建议用 SQLite 3.51.3 或更新的版本（更早的版本有 WAL 重置导致损坏的 bug），`health` 会给出警告。
- 重复规则按滚动方式展开，只支持 RRULE 的一个子集。
- 数据库要放在本地磁盘上，不要放进同步盘或网络文件夹。
- agent 工单要靠 llmcall 的进程隔离和清理证据；拿不到证据，这次运行就一直停在未决状态。

## 文档

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)（英文）
- [DATA.md](DATA.md)（英文）
- [PHILOSOPHY.md](PHILOSOPHY.md)（英文）
<!-- /generated:docs -->

## 致谢与引用

本仓库用 [skill-smith](https://github.com/DaizeDong/skill-smith)（MIT）构建，schedule-reminder 使用自己的 [LICENSE](LICENSE)。引用 schedule-reminder 请用 [CITATION.cff](CITATION.cff)（GitHub 上的 "Cite this repository"）。

## 许可

MIT 许可，见 [LICENSE](LICENSE)。

# schedule-reminder

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

在不怕崩溃的 SQLite 库里记待办、事件和进度，到点通过 Discord 提醒，对外只有一套稳定的 CLI/JSON 接口。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v1.2.2](https://img.shields.io/badge/Version-v1.2.2-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

## 这是什么

schedule-reminder 是一个 Claude Code skill，也是别的 skill 依赖的底座：它们通过带版本号的 CLI/JSON 接口（`api_version`）往这里写提醒、读任务进度，从不直接碰数据库。Agent Center 总线也放在这里：`relay.py` 是唯一的 Discord 出口；入站那一半把机主在 Discord 里的回复转成提醒池的改动或 agent 工单。

它不做日历同步，不是通用的 Discord 机器人，也不是发一次就完的通知器。只想发一条不用存下来的消息，直接调 relay 就行。工作原理和全部命令见 [SKILL.md](skills/schedule-reminder/SKILL.md)。

```json
{"api_version": "1.0.0", "ok": true, "item": {"id": "00000000-0000-7000-8000-000000000061",
 "kind": "task", "title": "Prepare AcmeCorp report", "state": "pending", "progress": 0,
 "due_at": "2031-06-12T10:00:00.000000+00:00", "source": "my-skill", "idempotency_key": "my-skill:61"}}
```

## 安装

```bash
git clone https://github.com/DaizeDong/schedule-reminder.git ~/.claude/plugins/schedule-reminder
python -m pip install -r requirements.txt
# 另外要从源码装 fleet_guards 包（伴生仓解析器）
```

配置和所有要留存的记录只放在一个私有、入版本管理的伴生仓里，位置由 `SCHEDULE_REMINDER_CONFIG` 指定；正在用的数据库、日志和临时文件留在本机磁盘上。存了哪些文件、各放在哪，见 [DATA.md](DATA.md)，它由 [layout.json](layout.json) 生成。先建好这个仓，运行 `skills/schedule-reminder/scripts/config_cli.py init`，填好 registry 里的各个流，再依次运行 `skills/schedule-reminder/scripts/verify_config.py` 和 `skills/schedule-reminder/scripts/reminder.py init`。registry 的每个字段、机器人 token、升级和切换伴生仓都写在 [CONFIG.md](CONFIG.md) 里，这份文档由 [config.schema.json](config.schema.json) 生成。存储位置的覆盖、数据库，以及 [automation/tasks.json](automation/tasks.json) 里声明的每 5 分钟一次的任务，见 [deployment.md](skills/schedule-reminder/reference/deployment.md)。本仓库不带任务安装器，由读取这份清单的注册工具来安装。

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

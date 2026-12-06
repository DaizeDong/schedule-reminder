---
name: schedule-reminder
description: Tracks todos, events and deadlines across sessions and sends due reminders to Discord. Use for “remind me on Friday”, “what’s still due?” or “帮我记个待办，到期在 Discord 提醒我”。
---

# schedule-reminder, the Schedule and Memo Base

Downstream skills use the versioned CLI/JSON surface and the documented read-only linkage seam.
Database internals remain private.

## When to Use

- **Use** when the user wants to track a todo / event / deadline / 进度 / 提醒 / 备忘, or when another
  skill needs to **write a reminder** or **read task progress**.
- **Route elsewhere:** a one-off "send me a Discord message now" with nothing to persist is just the
  relay (`relay.py send`), not this. This base is for state that must survive, be queried, and be
  reminded.

## How It Works

```
SQLite (WAL) single file          <- private storage, NEVER touched by downstream
  store.py  (typed functions)     <- in-process, trusted skills MAY import
    reminder.py <verb>            <- versioned CLI contract (JSON always); call via subprocess
    reminder_linked_items.py      <- reviewed read-only Background Task Core linkage
[task ScheduleReminderTick, every 5 min] -> tick.py, three steps in order:
   work   -> agent_tick   -> reap the dead, launch one work order (also woken on enqueue and release)
   remind -> store.tick   -> reconcile due items -> relay.py -> Discord (out)
   ingest -> ingest_tick  -> poll every readable channel -> commands.py (deterministic)
                             or dispatch (LLM judge) (in)
```

The Agent Center bus is two-way and each half is a single point on purpose: `relay.py` is the one
egress for everything sent, and `ingest.channels()` is the one enumeration of what is read. A message
matching a registered command is answered by that handler and never reaches a model; everything
else goes to the installed `llmcall` judge and becomes pool changes or an idempotent work order.
A work order completes on the executor's own verification command, run by the system, or on its
summary when it declares no check; no second model reviews the work.

The OS task is only a heartbeat: `tick` reconciles the local table, so a machine that slept catches
up **all** missed reminders on the next run (idempotent, at-least-once with dedupe).

## Setup and Health

Writes need a PRIVATE versioned companion selected by `SCHEDULE_REMINDER_CONFIG` and an explicitly
initialized database (`reminder.py init`); until then writes fail and reads return empty or report
unavailable. There is no in-repo fallback. Companion selection, first setup, every registry field
(generated from `config.schema.json`) and the bot token are in `CONFIG.md` at the repository root; storage overrides, the database and the
scheduled task are in `reference/deployment.md`.

On a secondary machine (`CLAUDE_MACHINE_ROLE=secondary`) every write and every relay send refuses with
`secondary machine: do this on the primary` and exits 3; tell the user to make the change on the
primary. Reads stay open.

## Command Cheat-Sheet

CLI output is always JSON. Global `--db` and `--actor` options precede the verb.

```bash
python scripts/reminder.py init
python scripts/reminder.py add --title "Buy milk" --due-at 2026-06-28T17:00:00Z --priority 1 \
       --source my-skill --idempotency-key my-skill:42 --ext '{"x_my_skill_id":"42"}'
python scripts/reminder.py get  --id <ID>
python scripts/reminder.py list --active --source my-skill --limit 50
python scripts/reminder.py creation-preflight --title "Prepare Acme report" --source my-skill --idempotency-key my-skill:report-1
python scripts/reminder.py work-feed --limit 100 --event-limit 50
python scripts/reminder.py transition --id <ID> --to doing --progress 30
python scripts/reminder.py done --id <ID>
python scripts/reminder.py block --id <ID> --blocker-id <OTHER> --reason "waiting"
python scripts/reminder.py snooze --id <ID> --until 2026-07-01T09:00:00Z
python scripts/reminder.py due  --now 2026-06-28T17:00:00Z          # read-only
python scripts/tick.py                                               # what the 5-minute task runs
python scripts/relay.py send --dm --text "..."                       # owner DM, the one send path
python scripts/reminder.py health
```

Success prints JSON on stdout with `api_version`, `schema_version` and `ok:true`; failure prints JSON
on stderr with `error_code` and exits 1.

## Hard Rules

1. **Downstream never reads the DB.** Use the CLI or the read-only linkage seam.
2. **The DB stays on a local disk**, never a synced or network folder (WAL lock plus sync corrupts it).
3. **State changes go through `transition`/`done`/`block`**, never `update`.
4. **Run `creation-preflight` before creating** a real obligation, and reuse or distinguish what it
   returns; the identity and follow-up rules are in `reference/cli.md`.
5. **Unknown fields are preserved**: put extras in `--ext` as `x_<skill>_*`.
6. **All time is UTC RFC3339**; an item is due when `now >= due_at - lead`, never `==`.

Why each rule holds, and what it rejects: `PHILOSOPHY.md` at the repository root.

## Reference Files

`SKILL.md` is the only always-loaded file. Load a reference file only when its condition holds:

| File | Load When |
|---|---|
| `reference/cli.md` | Calling a verb beyond the cheat-sheet, integrating another skill, item fields, error codes, `work-action`, manual completion |
| `reference/relay.md` | Sending through `relay.py`, adding a stream, provisioning a notification channel (`agent_center_admin.py`) |
| `reference/inbound.md` | Owner replies, commands or reactions are not acted on as expected; registering a command; calling `dispatch.py` |
| `reference/work-orders.md` | An `agent` or `stop` action, or inspecting, stopping or recovering a work order |
| `reference/notification-receipts.md` | A notification tied to a business event must not be sent twice, or a receipt needs reconciling |
| `reference/deployment.md` | Installing, changing the task, locating DATA or the database, diagnosing `health` or the tick |
| `../../CONFIG.md` | First setup, changing a registry field with `scripts/config_cli.py`, upgrading the companion after a release, resolving the bot token |

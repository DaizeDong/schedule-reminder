# Design Philosophy

schedule-reminder is a base other skills build on: they write reminders into it and read task
progress out of it. It optimizes for one thing above features: a downstream skill can trust what
it wrote yesterday and what it reads today. Each principle below states the rule, why it holds and
the alternative it rejects. The operative rules are in [SKILL.md](skills/schedule-reminder/SKILL.md).

## P1. The Contract Is the Interface, Not the Storage

Downstream skills call the versioned `reminder.py <verb>` CLI, which always answers in JSON with
`api_version`, or the documented read-only linkage seam. Only trusted in-process code imports
`store.py`, and nothing outside reads the SQLite file.

- **Why:** direct database access couples every consumer to the table layout, so any schema change
  becomes a breaking change across integrations. With the contract in between, the engine can change
  while `api_version` stays put.
- **Rejected:** letting consumers query the database, and an MCP server as the primary surface (a CLI
  with JSON output is easier to version, document and call from any skill).

## P2. Correctness Beats Features

Every write is a short `BEGIN IMMEDIATE` transaction with an in-process lock and bounded back-off on
`SQLITE_BUSY`; state changes are conditional updates that fail with an explicit conflict when the
state moved (optimistic CAS); the file runs in WAL mode; creates accept an idempotency key and return the keyed record on replay; state
changes go only through the guarded transitions (`transition`, `done`, `block`).

- **Why:** a lost write, a corrupted file or a dropped reminder silently breaks every skill built on
  top. A strict state machine rejects ambiguous writes, and that cost is accepted.
- **Rejected:** a free-form `update` that sets any state, and long transactions held across network
  calls.

## P3. Reconcile, Don't Trigger

One scheduled heartbeat, `ScheduleReminderTick`, runs every 5 minutes and reconciles the table: an
item is due when `now >= due_at - lead`. Delivery is at least once with deduplication.

- **Why:** a machine that slept misses OS triggers, and one trigger per event cannot represent
  reminder state. A stateless pass over persisted state catches up every missed reminder on the next
  run, idempotently.
- **Rejected:** one OS task per reminder, and exact-time equality, which misses an item that falls
  between ticks. Exactly-once delivery is not claimed because it cannot be had.

## P4. Never Break Backward Compatibility

Unknown record fields are preserved through the `ext` container under `x_<skill>_*` names, after
iCalendar X-PROP and Taskwarrior UDA. Schema changes are additive (`PRAGMA user_version`, upgraded
only by an explicit `reminder.py init`); records carry a tolerant `schema_version`.

- **Why:** dropping fields it does not recognize would erase downstream extension data during an
  ordinary rewrite, and a destructive migration would strand older consumers.
- **Rejected:** a strict schema that discards extras, and implicit migration on read.

## P5. One Way Out, One Way In

`relay.py` is the only path that sends to Discord, and `ingest.channels()` is the only enumeration of
what is read.

- **Why:** a single egress is the one place where credential resolution, delivery receipts, explicit
  channels and the secondary-machine refusal are enforced; a single ingress means every readable
  channel is polled and none is forgotten.
- **Rejected:** each skill posting through its own webhook or bot client.

## P6. Deterministic First, Model Second

An inbound message that matches a registered command is answered by its handler and never reaches a
model. Everything else goes to the installed `llmcall` judge in two phases: the judge proposes
against the stream's real state, then the plan is executed and confirmed.

- **Why:** a command has one correct answer, and routing it through a model only adds cost and a
  chance of being wrong.
- **Rejected:** sending every message to the model.

## P7. Work Completes on Its Own Evidence

A work order completes when the system itself runs the executor's verification command and it
passes, or on the executor's summary when it declares no executable check. A failing check never
completes the work. No second model reviews it.

- **Why:** a check the system runs can fail, which is what makes it evidence; a second model's
  opinion adds cost without adding a check that can fail.
- **Rejected:** an independent second-model review of completed work (retired in 1.0.0).

## P8. Uncertain Delivery Stays Uncertain

A notification tied to a business event keeps a receipt. When a send may have happened (a lost
response, partial chunks, an expired claim with a send-start marker), the receipt becomes
`uncertain` and is never resent automatically; it is reconciled against external evidence.

- **Why:** a duplicate notice about a real obligation is worse than a held one, and a retry cannot
  know whether the first attempt landed.
- **Rejected:** automatic resend on any error.

## P9. Private Data Fails Closed

Runtime data lives only in a PRIVATE versioned companion selected by `SCHEDULE_REMINDER_CONFIG`.
With no initialized companion, reads report empty or unavailable and writes fail; a destination
inside the public source tree is refused. On a secondary machine every write and every relay send
refuses and points to the primary; reads stay open.

- **Why:** a fallback path inside the source tree is how private records leak, and two machines
  writing two SQLite files produce a history no one can merge.
- **Rejected:** an in-repo fallback directory, and writes on every machine.

# CLI Contract

Load this file before calling `reminder.py` beyond the SKILL.md cheat-sheet, or when another
skill writes reminders or reads progress.

## Contract

> Call `reminder.py <verb>` via
> subprocess and parse stdout JSON (JSON is always emitted, there is no `--json` flag). **Never**
> read the `.db` file, build SQL, or import internal tables. Everything below is additive-only within
> `api_version 1.x`; any delete/rename/semantic change bumps `api_version` and runs a dual-version
> transition period.

Background Task Core also has the separately documented, read-only `reminder_linked_items` owner seam;
its reviewed authority is described under [Background Task Core Linkage](#background-task-core-linkage).

### Invocation

```
python reminder.py [--db PATH] [--actor NAME] <verb> [args...]
```

- **stdout** = one JSON object (JSON Lines) on success, with top-level `api_version`,
  `schema_version`, `ok:true`, plus the payload.
- **stderr** = one JSON object `{api_version, ok:false, error_code, message, ...}` on failure.
- **exit code**: `0` success · `1` structured error · `2` usage error.
- **db path**: `--db` or env `SCHEDULE_DB_PATH` (use a per-caller path for tests).
- **clock injection**: `--now ISO` or env `SCHEDULE_NOW` (tests / catch-up replay).
- Output is always UTF-8 regardless of host console code page.

### Verbs

| Verb | Purpose | Key args | Output |
|---|---|---|---|
| `init` | create/upgrade DB (idempotent) | none | `{db_path, schema_user_version}` |
| `add` | create or update keyed item | `--title` (req), `--kind`, `--due-at`, `--state`, `--priority`, `--progress` (0-100), `--tags a,b`, `--source`, `--idempotency-key`, `--if-exists update\|return`, `--description`, `--ext JSON`, `--recurrence RRULE`, `--rdate JSON`, `--exdate JSON`, `--alarms JSON` | `{item}` |
| `creation-preflight` | read cross-source candidates | `--title`, `--source`, `--idempotency-key`, occurrence/content fields | `{decision, matches[], scanned, complete}` |
| `ensure` | create, reuse or append reviewed follow-up | preflight fields, `--if-exists return`, `--reuse-id`, `--expected-revision`, `--note`, `--distinct-reason` | `{item, decision}` |
| `get` | fetch by id | `--id` | `{item}` |
| `list` / `query` | filter + keyset page | `--state`, `--source`, `--kind`, `--due-before`, `--active`, `--limit`, `--cursor` | `{items[], next_cursor}` |
| `update` | patch fields (not state) | `--id`, `--set field=value` (repeatable), `--ext JSON`, `--idempotency-key` | `{item}` |
| `transition` | state move (state machine + CAS) | `--id`, `--to`, `--expect`, `--reason`, `--progress`, `--ext JSON` | `{item}` or error |
| `done` | mark complete | `--id`, `--ext JSON` | `{item}` (`end_at` set, `progress=100`) |
| `block` | mark blocked | `--id`, `--blocker-id`, `--reason` | `{item}` |
| `snooze` | suppress reminders until T | `--id`, `--until` | `{item}` |
| `due` | read items due now (read-only) | `--now`, `--lead` | `{items[], now}` |
| `tick` | dispatch due reminders (scheduler) | `--now`, `--lead`, `--dry-run` | `{dispatched[], retried[], blocked[], skipped[], now, lapsed[], undelivered[]}` |
| `events` | audit trail of an item | `--id` | `{events[]}` |
| `health` | self-check | (none) | `{health{...}}` |
| `work-feed` | read-only work/action projection | `--limit` (1-10000), `--event-limit` (0-1000) | `{schemaVersion:1, available, items[], events[], sources[], coverage, queue}` |
| `work-action` | accept an offered action | bounded JSON stdin, below | `{schemaVersion:1, status, action, wakeup, dispatch?}` |
| `work-action-stop` | persist a stop request | bounded JSON stdin, below | action receipt |
| `work-action-result` | record linked-task controller result | bounded JSON stdin, below | action receipt |

`--actor NAME` (global) records who acted in the audit stream, pass your skill name.

### Item Fields

Every `item` object has exactly these keys (additive-only within `api_version 1.x`):

| Field | Type | Meaning |
|---|---|---|
| `id` | string | immutable UUIDv7 (time-ordered), the only durable external reference |
| `schema_version` | int | per-record schema version (tolerant forward parsing) |
| `kind` | `task`\|`event` | record kind |
| `title` | string | summary (required) |
| `description` | string\|null | long note |
| `state` | enum | `pending`/`doing`/`done`/`blocked`/`cancelled` |
| `progress` | int | 0-100, enforced on every write (`done` forces 100; out-of-range → `ERR_BAD_PROGRESS`) |
| `priority` | int | iCalendar 0-9 (1 highest, 0 undefined) |
| `due_at` | RFC3339\|null | deadline, the reminder anchor |
| `scheduled_at`/`start_at`/`end_at`/`wait_until` | RFC3339\|null | lifecycle timestamps |
| `tz` | string\|null | original DTSTART timezone (RRULE DST math) |
| `recurrence` | string\|null | RRULE; `tick` rolls a fired item to its next future occurrence (see Recurrence and Alarms) |
| `rdate`/`exdate` | array\|null | extra / excluded dates (exdate occurrences are skipped on roll) |
| `tags` | array\|null | free tags incl. `from:<skill>` |
| `project` | string\|null | dotted hierarchy (`Home.Kitchen`) |
| `relations` | array\|null | `[{type, target_id}]`, type ∈ depends-on/parent/child/blocks/related |
| `alarms` | array\|null | per-alarm lead applied by `due`/`tick`: `[{"lead":3600}]` or `[{"trigger":"-PT15M"}]` |
| `source` | string\|null | writing skill |
| `idempotency_key` | string\|null | unique dedupe key |
| `notified_at`/`next_retry_at`/`retry_count`/`claimed_at` | varies | delivery bookkeeping |
| `block_reason` | string\|null | reason when blocked |
| `created_at`/`updated_at` | RFC3339 | audit timestamps |
| `ext` | object\|null | **MUST-PRESERVE** unknown-field container |

### States and Transitions

`pending → doing|blocked|done|cancelled` · `doing → done|blocked|pending|cancelled` ·
`blocked → doing|pending|done|cancelled` · `done → pending` (reopen) ·
`cancelled → pending` (reopen). `done`/`cancelled` are protected terminals.

Write-time invariants (enforced at the store, not the caller): `done` requires all `depends-on`
targets done and sets `end_at`+`progress=100`; `cancelled` sets `end_at`; `blocked` needs an unmet
blocker or a `reason`; state changes go through `transition`/`done`/`block` (never `update`).
`block --blocker-id` commits the dependency relation and blocked state together. A rejected state
change or failed audit-event write leaves both the item and its prior events unchanged.

### Error Codes

`ERR_NOT_FOUND` · `ERR_BAD_INPUT` · `ERR_BAD_KIND` · `ERR_BAD_STATE` · `ERR_BAD_PROGRESS` ·
`ERR_BAD_FIELD` · `ERR_BAD_TIME` · `ERR_BAD_JSON` · `ERR_ILLEGAL_TRANSITION` (carries `current`,
`to`, `allowed[]`) · `ERR_STATE_CONFLICT` (carries `current`, `expected`) · `ERR_DEPENDENCY_UNMET`
(carries `unmet[]`) · `ERR_BLOCK_REASON_REQUIRED` · `ERR_USE_TRANSITION` · `ERR_BUSY` ·
`ERR_INTERNAL` · `ERR_DATA_POLICY` · `ERR_UNINITIALIZED` · `ERR_PERMISSION` · `ERR_CONFLICT` ·
`ERR_CREATION_REVIEW` (carries candidate IDs and revisions). Action errors use their own safe
codes, including `stale_recommendation`, `request_conflict`, `another_action_active` and
`action_schema_upgrade_required`.

### Idempotency

`add`/`update` accept `--idempotency-key`. Re-issuing `add` with the same key returns the same
item ID and, by default, updates supplied content and merges ext. `add --if-exists return`
preserves the keyed item. A stable identity prevents duplicate rows; it does not make a changed
request equivalent to the original. Compose it from the producer and source occurrence.

`creation-preflight` compares normalized content, source role and occurrence/scope across
sources. It returns `create`, `reuse` or `review`; similarity is advisory. `ensure` repeats that
check in the write transaction and returns `created`, `reused`, `merged` or `replayed`. A similar
candidate needs an exact reviewed ID/revision or an explicit distinct-obligation reason. New
follow-up text requires `--note` and a new request identity; a legacy keyed item cannot silently
consume those review options. A changed payload under an existing ensure identity is a conflict.
Reads are idempotent and never initialize or migrate a database.

### Work Projection and Action Requests

`work-feed` adds a `schemaVersion: 1` projection inside the normal CLI envelope. It separates
tracked items, agent work and signals, reports bounded coverage and persisted queue reservations,
and exposes only owner-issued action offers. Missing storage produces `available:false`; summary
data does not prove liveness, validation or external delivery. Raw `ext` is not forwarded.

The three action verbs accept one UTF-8 JSON object on stdin, at most 131072 bytes. Duplicate JSON
keys and invalid UTF-8 are rejected. `work-action` accepts `{item_id, action_id, revision, request_id}`
or `{request: <that object>, context: <string>}` with context limited to 40000 characters. Use the
offer ID (`complete`, `agent` or `task`) and revision from the feed; request IDs contain 8-120 ASCII
letters, digits, underscores or hyphens. The same exact request replays its durable receipt.

`complete` commits its receipt and guarded transition together, without a workspace, scheduler or
notification. An agent action needs an admitted PRIVATE workspace. A reviewed task action returns
one `dispatch` instruction for Background Task Core; replay does not issue another instruction.
`work-action-result` accepts `{action_id: <receipt ID>, result: <controller result>}` and updates
only a receipt still awaiting dispatch. The action saves the reviewed task ID, exact controller
name and review revision before dispatch; a result for another controller cannot satisfy it.
A canonical acknowledged `run_requested`, or observed
`already_running`, releases the handoff reservation as `task_requested` and leaves the todo state
unchanged. Incomplete acknowledgement or uncertain cleanup remains `reconcile`; Background Task Core owns
task runtime and stop control.
Historical task receipts without that identity binding remain `reconcile`.

`work-action-stop` accepts the same four request fields, with `action_id` set to the current agent
receipt ID. The action revision includes the observed execution generation; stopping passes that
captured generation to the runtime so a replacement run cannot inherit the old stop request.
Stop intent revokes preparation and runner ownership before external cleanup. A queued
order that never started is cancelled atomically. Started or uncertain work remains reserved until
the matching stop result confirms it; a process death alone is insufficient. Stale revisions need
a fresh observation. See [Manual Completion](#manual-completion).

### Time

UTC RFC3339 with microsecond precision everywhere (string order == time order). `tick`/`due`
compare in UTC; trigger uses `now >= due_at - lead` (an interval; never `now == due_at`). Inject a
clock with `--now`/`SCHEDULE_NOW`.

### Recurrence and Alarms

- **Alarms (per-item lead).** Each `alarms[]` entry sets how long *before* `due_at` the item fires:
  `{"lead": <seconds>}` or an iCalendar trigger `{"trigger": "-PT15M"}` (`-P1D`, `-PT1H`, …). The
  effective lead is `max(--lead, max alarm lead)`; `due`/`tick` then fire when `due_at - lead <= now`.
  An item with no alarms behaves exactly as before (global `--lead`, default 0).
- **Recurrence (rolling).** When a `recurrence` (RRULE) item fires in `tick`, it is **not** marked
  permanently notified, it rolls forward to its next occurrence *after now* and re-arms (so a
  long-overdue daily item fires once on catch-up, then re-arms for the next day). Supported subset:
  `FREQ=DAILY|WEEKLY|MONTHLY|YEARLY` + `INTERVAL` + `UNTIL`; `exdate` occurrences are skipped. Once
  `UNTIL` is passed the rule is exhausted and the item is marked notified (no further roll). The
  infinite series is never materialised, only the master row is kept and advanced.

### Unknown Fields (Must Preserve)

Fields the base does not recognise are round-tripped verbatim through `ext`. Namespace downstream
extensions as `x_<skill>_*` (e.g. `x_promotion_campaign_id`). The base never drops them, even when
it rewrites other fields, this is what keeps the base safely extensible.

### Versioning

| Layer | Version | Rule |
|---|---|---|
| DB schema | `PRAGMA user_version` | additive migrations only; never rename/drop/retype |
| record | per-row `schema_version` | tolerant read; unknown fields preserved in `ext` |
| contract | `api_version` (this doc) | additive-only; delete/rename/semantic change bumps it + dual-run |

**Freeze first, integrate second.** This contract is frozen at `api_version 1.0.0`; downstream
skills integrate against it. Within `api_version 1.x` changes are additive only; a breaking change
bumps `api_version` and ships a dual-run period, so pin to the `api_version` in the envelope if you
need to be strict.

### Atomic Finalization

`transition` and `done` accept optional `--ext JSON`. State and metadata commit together; errors roll both back. Calls without `--ext` retain same-state no-op behavior. Unknown ext fields remain preserved.

## Integration

> For any skill that needs to persist a reminder or read task progress. Use the CLI contract or the
> separately documented read-only Background Task Core linkage seam, never database internals.

### The Golden Rules

1. Call `python <path>/reminder.py [--actor NAME] <verb> ...` via subprocess; parse stdout JSON.
2. Put global `--actor <your-skill>` before the verb. Use `--source <your-skill>` on add/list/query for filtering.
3. Bind creation to a stable source occurrence with `--idempotency-key <your-skill>:<your-record-id>`.
   Reuse the same identity and payload for a retry; a new intentional occurrence gets a new identity.
4. Put your own extra data in `--ext` under an `x_<yourskill>_*` namespace; the base preserves it.
5. Read progress with `get`/`list`/`query`; never assume internal storage.

### Example: Filing a Deadline Reminder

Before creating a todo, compare existing active obligations across sources with
`creation-preflight`, including the source and occurrence date. Use `ensure` for transactional
create/reuse. Similar wording alone does not authorize merging separate obligations. See below
for reviewed follow-ups; use `add` when the integration intentionally owns a keyed upsert.

```bash
python reminder.py --actor email-monitor add \
  --title "Reply to recruiter (Acme Corp)" \
  --kind task --due-at "2026-06-28T17:00:00Z" --priority 1 \
  --source email-monitor \
  --idempotency-key "email-monitor:msg-8841" \
  --ext '{"x_email_monitor_uid":"8841","x_email_monitor_thread":"t-1207"}'
```

Re-running the exact command returns the same item ID. By default, `add` updates the keyed
record's supplied content; use `--if-exists return` when a replay must preserve it.

### Reuse an Obligation or Append a Follow-Up

Call `creation-preflight` with the proposed `--title`, `--source`, `--idempotency-key` and all known
occurrence/content fields. It is read-only and returns candidate items with revisions. `ensure`
accepts the same fields, repeats the comparison under the owner transaction and creates or reuses
an equivalent item. A `review` decision requires deciding whether the obligation and occurrence
are actually the same.

For a follow-up, use `ensure --reuse-id <reviewed ID> --expected-revision <revision> --note <new text>`
with a new source request identity. The note is appended once and earlier content is preserved.
For a different obligation, provide `--distinct-reason` with the reviewed reason. A stale revision
or changed request payload is rejected; refresh and review it instead of bypassing the check.
Do not reuse a legacy add key to attach new follow-up options.

Inbound dispatch keeps the original channel/message identity, authorized IDs, first plan and
outcomes. An explicit `dispatch.py` caller supplies `--request-id`; unidentified calls retain the
legacy immediate path. `--no-post` only suppresses confirmation messages and still performs actions.
New saved plans bind canonical action keys before execution. Older pending plans with unprovable
action identities require reconciliation of their original effects before replay.
See [inbound.md](inbound.md#dispatch-identity).

### Example: Reading What Is Still Open

```bash
python reminder.py list --source promotion-assistant --active --limit 100
# -> {"items":[...], "next_cursor": "..."}  (page with --cursor)
```

### Example: Advancing Progress, Then Completing

```bash
python reminder.py --actor daily-hotspots transition --id "$ID" --to doing --progress 40
python reminder.py --actor daily-hotspots done --id "$ID"
```

### Example: Cross-Skill Dependency

```bash
python reminder.py block --id "$CHILD" --blocker-id "$PARENT" --reason "waiting on data pull"
# the base will refuse to `done` $CHILD until $PARENT is done (ERR_DEPENDENCY_UNMET)
```

### Handling Errors

Exit 1 emits structured JSON on stderr with `error_code`. Usage errors exit 2. Handle at least:

- `ERR_STATE_CONFLICT` / `ERR_CONFLICT`, someone changed the item or request; read and review again
  before deciding whether a new operation is authorized.
- `ERR_CREATION_REVIEW`, compare returned candidates and explicitly reuse or distinguish the occurrence.
- `ERR_ILLEGAL_TRANSITION`, your state move is not allowed; read `allowed[]`.
- `ERR_DEPENDENCY_UNMET`, finish the `unmet[]` items first.
- `ERR_BUSY`, transient; retry with back-off (rare; the base already retries internally).
- `ERR_DATA_POLICY`, the selected output lies inside the public source tree or Git metadata, or is reached through a filesystem alias.
- `ERR_UNINITIALIZED`, explicitly initialize the PRIVATE database before writing.
- `ERR_PERMISSION`, storage access was denied; this is distinct from DATA policy refusal.

### Python Helper Pattern

```python
import json, os, subprocess, sys

def call(*args, db=None):
    env = dict(os.environ)
    if db: env["SCHEDULE_DB_PATH"] = db
    r = subprocess.run([sys.executable, REMINDER, *args],
                       capture_output=True, text=True, encoding="utf-8", env=env)
    if r.returncode != 0:
        raise RuntimeError(json.loads(r.stderr)["error_code"])
    return json.loads(r.stdout)

item = call("--actor", "my-skill", "add", "--title", "X", "--source", "my-skill",
            "--idempotency-key", "my-skill:42", "--if-exists", "return")["item"]
```

### Work and Notification Consumers

Background Task Core reads `work-feed`, then submits its owner-issued action/revision through `work-action`
using JSON stdin. Manual completion needs no executor and preserves dependency guards. Linked task
execution first requires explicit [linkage review](#background-task-core-linkage); task IDs are compiled from
declarations and private bindings, never guessed from titles. A Scheduler handoff receipt leaves
the todo's business state unchanged. Work-feed is persisted observation, not a liveness probe.

For notifications tied to a durable business event, use the [notification receipt contract](notification-receipts.md).
Keep its event identity stable across retries and preserve uncertain outcomes for reconciliation.
This contract is separate from due-reminder transport retries.

## Reminder Delivery

Delivery uses notify.deliver, which calls the sibling relay module in the tick's own process (no child process per reminder). A stream without a webhook or channel falls back to the Big Brother DM, whose boolean success acknowledges delivery without a message ID. `SCHEDULE_RELAY_CMD` replaces the relay with a command for tests or a custom notifier.

Failed sends use bounded backoff. At the retry limit, delivery stops until explicitly rearmed. `snooze --until <timestamp>` resets delivery retries; moving an idempotent reminder's due time forward also rearms an exhausted delivery. An ordinary task blocked on a dependency remains eligible for reminders.

`tick --dry-run` previews due work without sending or changing items or audit events. A real tick also writes nothing when nothing is due: it scans on a read-only connection and opens a write connection only to claim a due reminder or close a lapsed one. It keeps no heartbeat row; Task Scheduler records each run. The preview requires an initialized database.

## Manual Completion

Active human todos expose a `complete` offer labeled 标记完成. The console submits
the owner-issued revision and a durable request ID through `work-action`. No Agent
workspace, conversation context or scheduler is needed.

Completion applies the same state machine and dependency checks as `done --id`.
The owner saves the action receipt and transition to `done` in one transaction,
sets progress to 100 and records the end time. Replaying the same request returns
its receipt without creating work, sending a notification or repeating the transition.
A different request from a stale page is rejected.

While agent execution or an unconfirmed task handoff is active, completion is disabled.
First stop or finish that work. A confirmed Scheduler handoff releases only the request
reservation; Background Task Core owns the task's runtime and stop controls, and the todo remains open.
Signal records and terminal todos have no completion offer. A dependency failure
leaves the todo and receipt store unchanged. Completed todos retain their original
content and remain available in history.

## Background Task Core Linkage

`reminder_linked_items.py` is the read-only seam Background Task Core uses to list reminders linked to a
task through `ext.background_task_core.task_id`. It returns results only when the database carries a valid
`background_task_core_link_review` receipt in `meta`; without one the linkage is unreviewed and nothing is
returned. Reads never create or migrate a database.

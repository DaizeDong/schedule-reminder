# Work Orders

Load this file when a reply asks for something to happen (an `agent` or `stop` action), or when
inspecting, stopping or recovering an agent work order.

## Execution

`agent` enqueues execution and `stop` requests termination. These actions have distinct ownership
and evidence requirements because recording a request as a todo does not execute or stop it.

```
python agent_tick.py                    # reconcile exited runs, then launch at most one
python agent_tick.py --stop <id>        # persist stop intent and verify termination
python agent_run.py --id <id> --generation <n>  # enter an already-reserved generation
python agent_task.py list               # active work orders; --all includes terminal orders
python agent_task.py status             # unreleased reservations and queued item IDs
python agent_task.py recover-cleanup --id <id> --generation <n> --evidence-file <private-audit.json>
```

`--no-post` on dispatch, tick or runner suppresses channel reporting. It still permits model
calls, command execution and database changes. It is not a dry run. See
[inbound.md](inbound.md#recovery) for command recovery.

- **A work order is an ordinary pool item** (`source=agent-center:work`, `due_at` NULL so a running
  order never trips the reminder notifier). `ext` holds only short fixed `x_agent_exec_*` fields;
  the request text, prompts, per-round transcripts and check output are files in the order's folder:
  the request, events and each round's answer in the PRIVATE companion (`orders`), prompts, raw
  records, check output and the runner log in this machine's local root (`order-scratch`). Enqueue atomically saves the request and its integrity digest before
  publishing the item. Reusing an action identity preserves the original request.
- **Each claim owns a generation.** One transaction reserves the serial writer and publishes the
  item state, execution metadata and operation generation. The runner must claim that generation
  before executing; parent registration, checkpoints and completion cannot overwrite a newer
  generation. Requests and results also carry their run and attempt identities.
- **Judge, then hand off.** `dispatch` selects record updates or execution actions and emits
  `{"op":"agent","request":...}` or `{"op":"stop","id":...}`, and the deterministic executor
  enqueues work or requests a stop against the saved authorized work IDs. Console actions bind
  stop intent and final cancellation to the observed generation; a stale request cannot stop a
  replacement generation. A confirmation distinguishes requested, stopped and unresolved outcomes.
- **A round is act, verify, decide.** The executor (one `mode="agent"` call) does the work and
  ends its answer with a final contract: a nonempty summary and a `verify` command, or an explicit
  `verify: null` when no executable check exists. The system runs that command itself in the
  workspace. Exit 0 completes the order; 124, 127 or 130 (timeout, unrunnable, cancelled) leaves
  `reconcile` as "verification interrupted"; any other nonzero exit starts the next round with the
  command's real output, and a failing check never completes the work. `verify: null` completes
  the order on the executor's summary. An answer without a valid contract also completes the
  order: the executor is trusted, nothing is run, and its answer (prose with any trailing JSON
  stripped, bounded) becomes the summary. No second model reviews the work.
- **Unknown execution does not replay.** Missing execution or cleanup evidence leaves
  `reconcile`. A confirmed failure before execution can be recorded as `failed`. Only a known
  verification failure continues the loop. Repeated unchanged failures rotate the prompt approach,
  while llmcall routing remains unchanged. `review_unavailable` is historical: the retired
  independent review produced it, and old orders may still carry it.
- **Execution evidence from llmcall 0.3.0.** The installed `Result` has no typed outcome,
  cleanup or model-id fields, so `agent_run.execution_evidence` derives them from llmcall's own
  public records and from nothing else (never from response text):
  - model family is `llmcall.rung_group(provider)` of the rung that answered. llmcall refuses a
    model from another catalogue on a rung, so the group is the family; `effective_model` names
    the rung and `model_source` is `llmcall-rung`, because 0.3.0 does not report a model id;
  - a rung skipped for budget or an already-refused group never started, a rung that answered
    started, and every other launched rung is unknown;
  - cleanup is confirmed only when no rung reported `process_cleanup_failed` and every rung that
    ran was tree-owned (no `supervision` note). Anything else stays unconfirmed and the order goes
    to `reconcile`.
  Only a genuine installed `llmcall.Result` is translated; any other untyped result stays
  unresolved and cannot complete.
- **What 0.3.0 cannot express.** Per-call `requirements` (tool or permission limits) have no
  equivalent: `mode="agent"` grants the installed full agent policy on every rung. The runner
  passes none.
- **Revocation reaches a running call.** `run_order` runs the whole order inside
  `llmcall.process.execution_scope(cancel=...)`. llmcall 0.3.1 and later poll that token while a
  model call runs and stop the client tree once it is set; the `verify` command runs through
  `llmcall.process.run`, which polls the same token. Both pollers ask every fraction of a second,
  so they get a `PolledCancellation`: one ownership answer (two in-process database reads) is
  reused for `AGENT_EXEC_CANCEL_POLL_SECONDS` (default 30 s) and latched once set. A revoked or
  lost order therefore stops within about 35 s. Between phases the runner asks nothing extra:
  ownership is checked once when an approach starts, and every step that commits (checkpoint,
  child receipt, finish) is a generation-fenced store write whose `False` ends the round as
  cancelled. Under llmcall 0.3.0 the token is ignored while a model call runs, so the order waits
  for that call's phase budget.
- **No workspace inspection.** The runner neither runs git nor snapshots the workspace. The
  changed-file list is the executor's self-reported `changed` list and the report labels it so.
  The stall signature hashes the check's return code, its normalized output and the current bytes
  of the reported files. Dispatch uses a requested folder that exists in place; an order with no
  usable folder (none, a missing one, the home directory or a filesystem root) gets its own
  folder in the local `order-workspaces` node, so its files stay out of the home directory.
- **Work-order reads and writes are in process.** `agent_task.orders`/`get` read the store
  directly, and every lifecycle write is a generation-fenced store transaction. No reminder.py
  child is started on the tick or runner path.
- **Liveness is `(pid, process creation time)`.** Windows recycles pids, so a pid-only probe reads a
  recycled number as the live holder, and `os.kill(pid, 0)` is not an existence check there at all.
  Failed identity queries remain uncertainty. Stop intent is saved before the job is terminated;
  cancellation requires a verified absent/reused identity or verified termination.
- **A stop terminates; it does not wait for the runner to cancel itself.** `agent_tick.stop` (the
  Background Task Core's stop and `--stop`) saves the intent and then terminates the runner's job within a
  few seconds. The runner's cooperative path (the polled token above)
  never gets to end the running llmcall call, so that call writes no ledger row; the record of
  the stop is the run's `events.jsonl` `stopped` event (`killed`, `status`) and the cancelled
  order. A grace period before termination was considered and not added: the runner notices
  revocation only after up to `AGENT_EXEC_CANCEL_POLL_SECONDS` (30 s) plus one ownership query,
  which is longer than the console's 30 s budget for the whole stop command.
- **Launch and stop exclude each other, nothing else is locked.** Every state change is a fenced
  store transaction, so the claim, the runner's own `finish`, enqueue and the reaper take no
  lock. The lifecycle lock (in the local `locks` node) is held only from the spawn checkpoint to the PID receipt
  in `launch`, and around saving stop intent, terminating and cancelling in `stop`, so a stop
  cannot land in the window where a spawned runner has no recorded identity. Owner reports are
  sent after the lock is released.
- **Each runner lives in its own Job Object, and a stop is verified by it.** The tick creates the
  runner suspended, puts it into a job named after its recorded identity
  (`Local\schedule-reminder-runner-<item>-g<generation>-<pid>-<creation time>`), hands the runner
  one handle to that job (which keeps the name alive while the runner lives) and only then resumes
  it, so every descendant is born inside the job. A stop opens the job by that name, checks that the
  recorded runner is a member, terminates the job (`TerminateJobObject` also ends llmcall's nested
  kill-on-close jobs) and releases the slot once the job reports `ActiveProcesses == 0`, with a
  `verified-job-kill` receipt (`stopped` event `method: job`). No snapshot walk is involved, so an
  unrelated process born during the stop can no longer hold the slot. The job allows breakaway and
  never kills on close: a descendant that starts a shared process with `CREATE_BREAKAWAY_FROM_JOB`
  (llmcall's `--breakaway`, the shared MCP proxy) leaves it on purpose. The stop reports such a
  process (`runner_breakaway` event, `broke_away` in the reply and the receipt) when its parent is
  still a member at stop time, and does not kill it; one started through a helper that already
  exited cannot be attributed and is not reported. If that breakaway check itself fails, the reply
  and the receipt carry `breakaway_check: "failed: ..."` (`runner_breakaway_unchecked` event; the
  console's stop message says it) rather than an empty list. A verified job kill also settles a
  child receipt in which llmcall reported unconfirmed cleanup (`cleanup_state` `unknown`), because
  llmcall's processes and nested jobs were all members; it does not when that receipt lists
  processes that broke away (`broke_away`), when the stop found or could not check for a breakaway,
  A runner whose resume fails is ended while still suspended; once its exit is confirmed the
  launch is `not_started`: the slot is released and the order is requeued (blocked after three
  such launches). A resume that failed after a thread had already resumed, or an end that cannot
  be confirmed, stays "launch outcome unknown".
- **The job is mandatory.** A runner that cannot be adopted into its job (the job cannot be
  created, no native handle, no creation time) is ended while still suspended and its launch is
  `not_started`, the same bounded requeue as a failed resume; it never runs without containment.
  At a stop, a job that cannot be opened while a recorded runner identity is still alive leaves
  the stop pending (`stop_pending`, reservation held). When every recorded identity has already
  exited, the stop cancels the order and holds the reservation (`cleanup_held`) until the reaper
  releases it on a quiescent receipt, or `recover-cleanup` below.
- **An interrupted spawn retains its reservation.** A missing parent or unregistered child is
  insufficient cleanup evidence. Stop revokes an unregistered spawn into `reconcile` with unknown
  cleanup. Unreleased or uncertain reservations keep the serial slot even when the item has a
  terminal outcome.
- **Recovery requires a separate review.** Inspect `agent_task.py status`, establish that the
  runner's job has no live processes left, and retain that audit in the PRIVATE companion. `recover-cleanup`
  requires the exact terminal generation plus a nonempty `note` and `evidence_sha256` in the JSON
  file. It validates those fields, rechecks recorded runner/launcher identities and compares the
  reservation before release. The digest records the operator's audit; the command does not
  independently prove its contents. Recovery releases cleanup ownership without replaying work
  or marking the task successful.
- **The runner is started with `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`** under `python.exe`
  (never `pythonw.exe`), and writes its output to the order's local `order-log`. `DETACHED_PROCESS` is
  deliberately absent: Windows ignores `CREATE_NO_WINDOW` when both are set, which left the runner
  with no console, so each console program it started opened a visible window. The runner now has
  one hidden console that its children inherit.
- **Installed llmcall policy applies throughout.** The executor is the runner's only model call:
  `llmcall.call(prompt, mode="agent", timeout=ACT_TIMEOUT)`. The phase budget
  (`AGENT_EXEC_ACT_TIMEOUT`, default 1800 s) is the whole chain budget for one act. Without it
  llmcall's 180 s default ends agent work mid-task. The runner does not override `LLMCALL_AGENT_RUNNER` or pin providers, models or
  fallback. The working directory is the runner's process cwd (it changes into the workspace
  first), and it passes no `cwd`, `cancel` or `requirements` arguments, which 0.3.0 does not accept;
  cancellation travels through the execution scope instead.
- **Terminal reports carry evidence**: the executor's summary, its self-reported changed files,
  the command and its actual output, or a warning that no executable check ran.
- **Schedule**: an order launches as soon as it can. Enqueue starts a detached `agent_tick.py`
  (`pythonw`, no window, not waited for) once the order is published, and a runner does the same
  after it releases the serial slot, so the next queued order does not wait for the poll. The
  `work` step of `tick.py` (task **ScheduleReminderTick**, PT5M) is the backstop and the crash
  reaper; it runs first in the tick, so a slow ingest step cannot delay it. A tick with no unreleased
  reservation and no queued, running or stopping order returns after one read-only query.

## Finalization

Finalization commits execution metadata and pool state in one generation-fenced SQLite transaction
(`store.advance_work`). A failed transaction leaves the prior running state available to recovery.

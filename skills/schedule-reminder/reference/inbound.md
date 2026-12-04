# Inbound

Load this file when owner replies, commands or reactions in Discord are not acted on as expected,
when registering a command handler, or when calling `dispatch.py` directly.

## User Replies Become Actions

Inbound polling reads eligible owner messages, routes them to command handlers or dispatch,
and records the resulting actions and confirmations. It uses the configured bot and channel
enumeration described below.

```
python ingest.py poll                  # read Discord; stage new replies and reactions, move cursors
python ingest.py list                  # registered streams AND what guild discovery adds
python dispatch.py --stream <name> --reply <text>   # judge one reply -> execute -> confirm
python ingest_tick.py                  # scheduled entrypoint: poll -> commands -> dispatch
python ingest_tick.py --retry-command <id>  # rearm one failed record after checking its effects
```

### Which Channels Are Read

`ingest.channels()` is the ONE answer, and it is deliberately wider than the registry: every
registered stream whose `inbound` and `listen` are not false, other readable text channels in the
guild, and the operator's DM. Explicitly excluded channels stay excluded during discovery.

A registry of outbound destinations can omit channels where the user gives instructions.
Guild discovery prevents that omission from becoming an unread command. Every message read
is staged as a durable inbound record before its cursor moves:

- `poll_stream` stages every owner message, including ones a handler is about to claim, and then
  writes the cursor, in one function: the durable trace of what was seen (`inbound-records`) is kept
  separately from the decision about what to act on. There is no separate inbox file.
- **One read per channel per tick.** `ingest.poll()` enumerates the channels once (the operator's
  DM channel id is cached in `owner-dm.channel`, so it is opened once, not every tick) and reads
  each channel's newest 50 messages once. The text pass takes the messages newer than the cursor
  from that page, and reads from the cursor instead only when all 50 are newer; the reaction pass
  reads the same page. A reaction whose count has not changed since the last tick is not read
  again, and the seen file is rewritten only when it changes.
- `commands.route` returns `(claimed, remaining)` and the two must add up to the input.
- **Opting out is explicit and survives discovery**: either `inbound: false` or `listen: false`
  excludes the channel from reads, and the guild sweep may not add it back.
- **Cursors are keyed on the CHANNEL ID**, not the stream name: a discovered channel's name is
  whatever a human typed, and a rename would orphan a name-keyed cursor and replay that channel's
  history.

### Commands, the Deterministic Half

Some messages are commands, not conversation. `commands.py` tries them per message BEFORE the
judgment chain, and a claimed message never reaches a model.

```jsonc
// registry.commands
"gradient": {
  "trigger": "^\\s*(?:gradient|bg|背景)\\b",   // python regex, matched per message
  "exec": ["python", "~/path/to/tool.py", "handle"],
  "timeout": 300      // seconds; the tick clamps it to what is left of its time budget
}
```

- The bus writes one UTF-8 json object to the handler's **stdin**
  (`{text, channel_id, stream, message_id, timestamp}`) and reads its **exit code**: 0 means it
  answered in the channel, anything else means the bus reports the failure there instead. Nothing
  goes on argv, because Windows PowerShell mangles non-ASCII argv and commands get typed in Chinese.
  For the same reason the child's `PYTHONIOENCODING` is pinned to utf-8.
- A bare `python` in `exec` is rewritten to the running interpreter: a scheduled task's PATH on
  Windows routinely holds only the WindowsApps alias, a stub that resolves and then runs nothing.
- **A failing handler still claims its message.** Re-routing a broken `gradient x3` into a model
  that will file it as a to-do is not a recovery, it is a second wrong answer.
- Registering a command is how a tool gets a Discord front end now. Writing a second poller is not.

- **Judge, then execute (two-phase, anti-hallucination).** `dispatch.py` gathers the stream's
  actionable state (active pool items as `id | title`), asks the installed `llmcall` judge
  for a compact JSON *action plan*
  `{actions:[{op:done|snooze|create,...}], confirm}`, then a **deterministic** executor runs it
  through the store in process (the same functions `reminder.py` wraps, with actor
  `agent-center-dispatch` and the action identity as the creation idempotency key). The executor
  only touches ids that were shown to the model; a hallucinated id is rejected, never acted on.
- **Retries reuse the plan.** The plan and its authorization snapshot are saved before anything
  runs. A retry does not ask the model again or rebuild the state listing: it reads only the saved
  targets (which authorized items are still active, which authorized orders still run) and re-runs
  only actions whose outcome failed.
- **Finished, retried or given up.** A reply is finished once its plan ran without a failed action
  and the confirmation was delivered; a rejected action is final and is listed in the
  confirmation. A failed action, an undelivered confirmation or a planner that returned no usable
  plan leaves the record pending for the next tick, at most `inbound.MAX_FAILURES` (3) attempts.
  Then the record becomes `failed` and waits for `ingest_tick.py --retry-command <id>`. Only the
  last planning attempt posts "自动解析失败" in the channel.
- **One time budget per tick.** The tick stops starting channel reads and pending records after
  60 s (the rest wait for the next tick), bounds the planner call by the remaining budget (at most
  120 s) and clamps command handlers the same way, so a tick ends inside the task's 4-minute
  limit instead of being killed mid-call. The dispatch and command layers are imported only when
  something is pending.
- **Per-stream handler** (`STREAMS` in `dispatch.py`): `mail` → reconcile the **email-monitor** task
  pool (done/snooze/create with `source=email-monitor`); `reminders` → done/snooze any active
  reminder; every other stream → generic create-a-followup + confirm (`source=agent-center:<stream>`).
- **Shared model policy.** Judge calls use `llmcall.call(prompt, mode="judge")` through the local
  `dispatch.call_chain` wrapper. Routing, model, timeout and fallback remain the installed
  interface's policy. Missing dependencies or unusable responses fail explicitly; this skill
  does not start provider CLIs or supply a provider ladder.
- **User vs bot.** `ingest.py` counts a message as a user reply only when it is neither `author.bot`
  nor a `webhook_id` post, so the skill's own relay/digest confirmations never feed back on
  themselves. Bot token: the resolver above (`AGENT_CENTER_BOT_TOKEN`, `reader.bot_token_ref` or
  `secrets/bot.env` in the companion).
  Same urllib `User-Agent` gotcha as relay (Discord 403s the default).
- **Cursors** live in the companion at `data/inbound/channels/<channel-id>/cursor.txt` (node
  `channel-cursor`), beside that channel's reaction seen set (`channel-reactions`) and admission
  baseline (`channel-baseline`); everything is keyed on the channel id. First contact with a channel **arms** the cursor (records latest
  id, processes nothing): back-processing a newly discovered channel would replay its whole visible
  history through the judgment chain and could enqueue real work from months-old messages.
- **Schedule**: the `ingest` step of `tick.py` (Windows task **ScheduleReminderTick**, PT5M) runs
  `ingest_tick.run()` within its own time budget.
- **Owner only, fail closed.** A text reply counts only when its author is
  `registry.big_brother.user_id`, the same person the reaction path has always required. If no owner
  is configured `poll` RAISES instead of falling back to "anyone in the channel": these replies
  can start real execution, so an unresolvable owner has to close the gate rather than open it.


## Recovery

The registry selects inbound channels, outbound streams and deterministic command handlers; it lives
in the PRIVATE companion described in [CONFIG.md](../../../CONFIG.md).

### Inbound Commands

A matching handler owns its message even when it fails. The dispatcher never sends that message to a model. Before invoking the handler, the worker stores a durable command attempt. Exit zero completes the attempt; a failure or interrupted outcome remains `command_failed`. Failed commands receive no success acknowledgement and are not automatically replayed.

Inspect the handler's effects and its PRIVATE inbound record before retrying. A handler can change external state before timing out. After resolving that uncertainty, use `ingest_tick.py --retry-command <full-inbound-id>` to rearm the same message. Ordinary polling does not rearm it; completed messages cannot be retried through this command.

Unmatched messages and reactions use the durable dispatcher. Saved plans retain the item and running-work IDs shown to the planner. A retry may mutate only IDs in that original authorization that remain eligible now; it checks just those IDs instead of listing every active item again. A saved wildcard stop is expanded to those work IDs; it cannot include later work. Previously authorized completed items can be reconciled with a read before confirming success. Action identities and success receipts prevent repeated actions when a confirmation needs another attempt. A rejected action (an ID the planner was not shown, a snooze without a time) is final and is reported in the confirmation; it does not keep the message pending. A failed action, an undelivered confirmation or a planner that returned no usable plan is retried on the next tick, at most three attempts; the record then becomes `failed`, and `ingest_tick.py --retry-command <full-inbound-id>` rearms it after you have checked its effects.

A newly discovered or registered channel first records a PRIVATE baseline of owner reactions on its recent 50 messages, then advances the text cursor without dispatching old content. The original baseline survives a failed cursor write and later retries. Each sweep reads a channel once and admits it before its reactions are read. Failure to fetch reactors, or a full reactor page that cannot establish a complete snapshot, leaves the channel unadmitted. Subsequent distinct owner reaction keys and new text are processed normally. Existing text cursors retain their prior reaction behavior.

## Dispatch Identity

Inbound messages are dispatched individually with their channel and message IDs. The owner saves
the first parsed plan before executing it. A retry uses that plan and the same action keys, even
if another model response would have changed the wording or order. A completed dispatch reuses
its stored outcomes. Identified creates call `store.ensure_item` in process (what
`reminder.py ensure` wraps), which preserves the original keyed record and reviews cross-source
candidates before creating another item. Concurrent creates share the same storage transaction
and unique key.

Before the first action, new saved plans persist `action_identity_version: 2` and canonical
`action_keys`. Sorting JSON fields while writing or reading a plan cannot change those keys.
An older unversioned pending plan can replay only when every exact canonical key already has
a terminal `succeeded` or `rejected` outcome. Missing, failed or mismatched old keys require
reconciliation before any mutation. Inspect the original durable effects; a new occurrence ID
is not an automatic workaround for uncertain old execution. No existing inbound files are
rewritten merely by installing this source.

An explicit CLI caller should pass `--request-id`. Reuse it after a timeout; change it for a new
intentional occurrence. Calls without an identity retain the legacy immediate-dispatch path;
they cannot guarantee replay protection, so integrations must supply the source identity.
`--no-post` suppresses confirmation messages but still changes records.

Generic channels read active obligations across sources and omit status signals. A follow-up uses `update` with an exact
listed ID and a note. The note is appended once without replacing prior details. An `agent` action
can reference the same ID so its execution remains linked to the todo. Similarity is advisory;
different deadlines and obligations must not be merged automatically. The two reviewed
market-intel watchdog keys are displayed as signals; other records from that producer remain work.

For example, a second request to add an appendix to an existing Acme report should reference the
report's ID. A separately requested report for another date should have a new request ID.

Saved plans retain their authorized item and work IDs, and retries use the existing inbound
outcome ledger. A follow-up receipt binds its item and note, so changing either under the same
receipt identity is rejected. The first attempt lists every active item for the planner; a retry
with a saved plan reads only the saved targets, checking which authorized items are still active
and which authorized work orders still run.

If an outcome write is lost after a follow-up or linked work order was committed, retry may read
the matching owner receipt for a previously authorized item even after that item becomes terminal.
It verifies the original note or full request, origin and published work state; it does not use
historical authorization to make a new mutation. Missing or inconsistent evidence is rejected.
Confirmation messages count actual updated and reused records and include their IDs.

Saved stop plans also retain `authorized_work_generations`. A stop is bound to the exact observed
work item and generation, including explicit generation zero for legacy work without an operation
row. Missing generation evidence requires reconciliation. A completed stop can be recovered
read-only only for that same cancelled generation with confirmed cleanup; it cannot authorize
stopping a replacement run.

These guarantees cover record creation and plan replay. They do not prove that a model will always
recognize differently worded follow-ups, or provide exactly-once delivery of external messages.

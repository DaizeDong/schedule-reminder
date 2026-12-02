# Relay and Agent Center

Load this file before sending a Discord message through `relay.py`, adding a stream, or
provisioning a dedicated notification channel.

Agent Center provides the reminder state contract and outbound Discord delivery (`relay.py`).
Downstream skills call these interfaces through subprocesses;
transport and scheduling remain owned by the base. Keeping webhook, bot and registry handling
behind the relay allows routing changes without changing each caller.

## Topology

```
OUT:  each skill  --(relay.py send --stream X)-->  Agent Center #X channel  (per-stream webhook + identity)
      schedule-reminder tick  --(relay.py send --stream reminders)-->  #reminders
IN:   user writes in #X --(ingest_tick: poll)--> commands.py claims it?  --yes--> handler answers in #X
                                                                        --no --> dispatch (LLM judge)
                                                                                 -> reminder.py mutations
                                                                                 --(relay confirm)--> #X
```

Streams (Agent Center server): `mail · hotspots · demand · promotion · support · crypto · infra ·
reminders · general · ops`, plus `commands · guestbook · archive` which are registered but opted out
of reading. The bus is **two-way**: `relay.py` is the egress, `ingest.py`/`commands.py`/`dispatch.py` the ingress.

One channel enumeration owns inbound discovery, and one relay owns outbound transport. Separate
readers previously kept different channel lists and cursors, which could consume a message in a
reader that had no handler for it. Separate senders duplicated credential handling, multipart
encoding and User-Agent behavior. Centralizing those responsibilities keeps channel additions
and transport fixes in one place.

## relay.py, the Single Discord Egress

```
python relay.py send   --stream <name> (--text T | --json '{"content":..,"username":..}')
python relay.py send   --channel-id ID --text T [--file PATH ...]   # bot transport
python relay.py send --stream verification --text-file - --file PATH --idempotency-key KEY --mention-user ID
python relay.py send --channel-id ID --text-file - --file PATH --idempotency-key KEY --mention-user ID
python relay.py edit --channel-id ID --message-id ID --text-file - [--file PATH ...]
python relay.py list                   # configured streams (NEVER prints webhook URLs)
python relay.py health                 # registry sane? (no network, no secrets)
```

- **Receipts:** `send --idempotency-key KEY` prints one JSON line with `status: confirmed`
  and the returned `receipt_id`, or `not_applied`/`uncertain` with a nonzero exit. Attachments,
  explicit channels and `--mention-user` use the bot; a stream needs a configured `channel_id`.
  Text-only stream receipts retain webhook routing. `--mention-user ID` requires a key and
  permits only that user to ping (`parse=[]`); include `<@ID>` in the text to mention them.
  Bot receipt POSTs use a deterministic 25-character nonce per key/chunk with `enforce_nonce=true`.
  Discord deduplicates recent nonces only; this is not a permanent idempotency ledger, and
  webhook receipts do not deduplicate. Reuse the key only for the same logical send.
- **Edits:** PATCH the given bot message once, replacing content and all attachments. Omitting
  `--file` clears existing attachments; repeating it supplies the full replacement list.
  Edits suppress all mention pings and return confirmed `receipt_id` JSON, or a safe error and
  nonzero exit. Edits cannot split: keep text within Discord's 2,000-character message limit.
  Sends retain existing chunking, return comma-separated IDs for multiple messages, and attach
  files to the first chunk only. File count/size limits are enforced by Discord. Both commands
  accept UTF-8 stdin with `--text-file -`; neither receipt sends nor edits retry or fall back to DM.

- **Two transports behind one caller contract.** `files` given, or `channel_id` given → the bot
  (the canonical bot token; see **Bot token** below). A named stream uses its webhook when present; a notification-only
  stream with just `channel_id` uses that same canonical bot token.
  A configured webhook carries per-stream identity and is bound to one channel. This relay routes
  attachments and explicit-channel responses through the bot; callers keep the same interface.
- **A bot send has no Big Brother fallback and returns False.** It is addressed at one specific
  channel; silently rerouting "the answer to what you just typed in #here" into a DM is worse than
  a visible failure the caller can report in place.

- **Registry (secrets; never in THIS public repo)**: discovery = env `AGENT_CENTER_CONFIG`, else a
  registry file in the Agent Center config dir (outside this repo). Shape:
  `{"streams":{"<name>":{"webhook":"...","username":"..."}},
  "reader":{"bot_token_ref":"cv://<record>/<credential>"}, "big_brother":{...}}`. The reader block
  names the canonical Discord bot token the inbound ingest reads. That config dir is version-controlled in a **private**
  companion repo for backup + portability, secrets live there, never here. See [CONFIG.md](../../../CONFIG.md).
- **Bot token**: one resolver (`scripts/bot_credential.py`) serves ingest, the tick, relay, Big
  Brother, the admin CLI, the config doctor and the route check. Order, with no fallback after a
  failure: `AGENT_CENTER_BOT_TOKEN` in the environment (an explicit injection, for a machine without
  a vault key); else `reader.bot_token_ref`, a `cv://` reference resolved at use through the
  credvault Python library, so the value never sits in the registry file; else an
  `AGENT_CENTER_BOT_TOKEN=<value>` line in the companion's `secrets/secrets.env` (an install without
  a vault). Naming both the reference and the file is a configuration error, because a stale copy
  must never cover for a reference that failed. The registry holds no inline token.
  When a reference cannot be resolved (package not importable by the interpreter running the task,
  vault or key missing, unknown record), ingest and the admin CLI stop with
  `BotTokenUnavailable` and the cause; relay and Big Brother write one
  `bot token unavailable: <cause>` line to stderr and degrade (webhook streams keep delivering);
  the tick logs the cause and still dispatches staged work. No path prints the value.
- **Per-stream identity**: each message sets `username` so a stream shows its own name/avatar.
- **Fallback**: an unknown stream or missing registry routes to Big Brother DM with a `[stream]`
  prefix. Callers must still inspect the delivery result.
- **Gotcha (encoded in code)**: Discord/Cloudflare 403s the default urllib User-Agent, `relay.py`
  always sends a real `User-Agent`.
- **Test seam**: `AGENT_CENTER_RELAY_DRYRUN=1` skips the network.

### Dedicated Notification Channels

Low-volume, machine-specific alerts belong under one Discord category with one text channel per
notification type. `agent_center_admin.py` reconciles that shape, records a bot-backed stream in the
private registry, opts the channel out of inbound command processing, and can prove the normal
`relay.py send --stream` path with a real test post:

```
python agent_center_admin.py ensure-notification \
  --stream model-mapping --category specific-notifications --channel model-mapping \
  --skill cc-model-refresh --description "cc model mapping changes" \
  --test-text "Agent Center model-mapping route verified"

python agent_center_admin.py check-notification \
  --stream model-mapping --category specific-notifications --channel model-mapping --probe
```

The command is idempotent: it creates missing resources, moves one same-named text channel under the
category when needed, and refuses duplicate names rather than guessing. It never prints the bot
token or webhook URLs. Notification-only streams use the registry's canonical bot token and need no
additional webhook secret.

Provisioning a channel verifies the relay route.

Notification bodies follow the configured language rule. Model identifiers and quoted error text
remain verbatim. Callers should return delivery success or failure and use the relay's base64 text
option for multiline messages that need to cross Windows command arguments.


## How a Downstream Skill Sends

```python
import subprocess, sys, os
REMINDER_DIR = os.path.join(os.path.expanduser("~/.claude/skills/schedule-reminder"), "scripts")  # or probe
def push(stream, text, username=None):
    cmd = [sys.executable, os.path.join(REMINDER_DIR, "relay.py"), "send", "--stream", stream, "--text", text]
    if username: cmd += ["--username", username]
    return subprocess.run(cmd).returncode == 0
```

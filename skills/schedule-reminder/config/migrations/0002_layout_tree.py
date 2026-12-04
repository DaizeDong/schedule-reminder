"""Schema 1 -> 2: the companion follows layout.json.

Text records move into the tree; the content of each file is kept:
- `state/<channel id>.last` -> `data/inbound/channels/<channel id>/cursor.txt`
- `state/<channel id>.reaction-baseline.json` -> `.../channels/<channel id>/reaction-baseline.json`
- `state/<key>.reactions.seen` -> `.../channels/<channel id>/reactions-seen.json`; the seen-set is now
  keyed on the channel id. A stream name is mapped through the registry; an empty set is dropped,
  since a missing file reads as empty. A nonempty set whose channel cannot be found stops the plan.
- `state/inbound/*.json`, `state/dispatch/*.json` -> `data/inbound/records/`, `data/inbound/claims/`
- `agent-runs/<order>/{request.txt,events.jsonl}` -> `data/work/orders/<order>/`
- `agent-runs/<order>/<attempt>/a<N>/r<M>/answer.txt` -> `data/work/orders/<order>/attempts/<attempt>/...`
- `agent-runs/<order>/a<N>/...` (runs made before attempts existed) -> `.../attempts/legacy/a<N>/...`

Dropped on purpose: `owner-dm.channel` (a cache, asked again from Discord when missing), and the
files of the reader retired before schema 1, which nothing reads: stream-name cursors, `*.inbox`,
`*.reactions.inbox`, `*.daily` and per-review cursors. History keeps them.

The registry, the store export and the todo-action workspaces move byte for byte as data_moves.
"""
import copy
import re

DIGITS = re.compile(r"[0-9]+\Z")
APPROACH = re.compile(r"a[0-9]+\Z")
ORDER = re.compile(r"[0-9a-z][0-9a-z-]*\Z")


class MigrationError(ValueError):
    pass


def _channel_of(key, registry, dm_channel):
    if DIGITS.match(key):
        return key
    if key == "dm" and dm_channel:
        return dm_channel
    stream = ((registry or {}).get("streams") or {}).get(key) or {}
    cid = str(stream.get("channel_id") or "")
    return cid if DIGITS.match(cid) else None


def _empty(value):
    if isinstance(value, str):
        value = value.strip()
        return value in ("", "[]", "{}")
    if isinstance(value, list):
        return not value
    if isinstance(value, dict):
        return not value.get("keys") and not value.get("counts")
    return value is None


def migrate(tree, ctx):
    tree = copy.deepcopy(tree)
    out = {}
    registry = tree.get("registry.json")
    dm = tree.get("state/owner-dm.channel")
    dm_channel = str(dm).strip().partition(":")[2] if isinstance(dm, str) else ""
    dm_channel = dm_channel if DIGITS.match(dm_channel) else None
    for rel, value in tree.items():
        parts = rel.split("/")
        if rel == "registry.json" or parts[0] not in ("state", "agent-runs"):
            out[rel] = value
            continue
        if parts[0] == "state":
            if len(parts) == 3 and parts[1] in ("inbound", "dispatch") and parts[2].endswith(".json"):
                out["data/inbound/%s/%s" % ("records" if parts[1] == "inbound" else "claims", parts[2])] = value
                continue
            name = parts[1] if len(parts) == 2 else ""
            stem, dot, kind = name.partition(".")
            if kind == "last" and DIGITS.match(stem):
                out["data/inbound/channels/%s/cursor.txt" % stem] = value
            elif kind == "reaction-baseline.json" and DIGITS.match(stem):
                out["data/inbound/channels/%s/reaction-baseline.json" % stem] = value
            elif kind == "reactions.seen":
                channel = _channel_of(stem, registry, dm_channel)
                if _empty(value):
                    continue
                if channel is None:
                    raise MigrationError("a nonempty reaction seen-set has no channel in the registry; "
                                         "add the stream's channel_id or delete the file, then rerun")
                target = "data/inbound/channels/%s/reactions-seen.json" % channel
                if target in out:
                    raise MigrationError("two reaction seen-sets map to one channel; keep one, then rerun")
                out[target] = value
            # every other state file is a cache or belongs to the retired reader: consumed
            continue
        order = parts[1]
        if not ORDER.match(order):
            raise MigrationError("an agent run folder name does not fit the order pattern; rename it, then rerun")
        base = "data/work/orders/%s" % order
        rest = parts[2:]
        if rest in (["request.txt"], ["events.jsonl"]):
            out["%s/%s" % (base, rest[0])] = value
        elif rest and APPROACH.match(rest[0]):
            out["%s/attempts/legacy/%s" % (base, "/".join(rest))] = value
        elif len(rest) >= 3 and ORDER.match(rest[0]):
            out["%s/attempts/%s" % (base, "/".join(rest))] = value
        else:
            raise MigrationError("an agent run file is in no known place; move it by hand, then rerun")
    return out

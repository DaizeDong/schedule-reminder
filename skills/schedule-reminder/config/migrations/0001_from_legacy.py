"""Schema 0 -> 1: registry.json keeps its path and every key a reader uses.

Dropped on purpose: the `version` and `schema_version` markers (the companion stamp records the
schema now), `guild_name`, the owner's descriptive `big_brother` keys and `reader.note`, and every
comment key whose name starts with an underscore at the top level, in `commands` or in a stream.
Everything else is copied unchanged; an inline `reader.bot_token` is left in place so the stored
schema refuses it and the owner moves it to AGENT_CENTER_BOT_TOKEN or secrets/secrets.env by hand.
"""
import copy

DROP_TOP = ("version", "schema_version", "guild_name")
DROP_OWNER = ("transport", "desc")


def _uncommented(mapping):
    return {k: v for k, v in mapping.items() if not (isinstance(k, str) and k.startswith("_"))}


def migrate(tree, ctx):
    tree = copy.deepcopy(tree)
    reg = tree.get("registry.json")
    if not isinstance(reg, dict):
        return tree
    reg = {k: v for k, v in _uncommented(reg).items() if k not in DROP_TOP}
    if isinstance(reg.get("big_brother"), dict):
        reg["big_brother"] = {k: v for k, v in reg["big_brother"].items() if k not in DROP_OWNER}
    if isinstance(reg.get("reader"), dict):
        reg["reader"] = {k: v for k, v in reg["reader"].items() if k != "note"}
    if isinstance(reg.get("commands"), dict):
        reg["commands"] = _uncommented(reg["commands"])
    if isinstance(reg.get("streams"), dict):
        reg["streams"] = {name: _uncommented(s) if isinstance(s, dict) else s for name, s in reg["streams"].items()}
    tree["registry.json"] = reg
    return tree

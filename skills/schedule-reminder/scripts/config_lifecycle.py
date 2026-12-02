"""The registry through the generated config loader, its cross-field check and the capability doctor.

`load()` returns the effective registry (config.schema.json `registry`, defaults filled) or raises
skill_config.ConfigProblem with a masked message that names the fix. The registry is the companion's
registry.json, found through the same discovery as runtime DATA, or the file AGENT_CENTER_CONFIG
names. `load_or_empty()` is the degrading form for delivery and polling paths. `doctor()` adds the
per-capability readiness that the schema cannot express. Nothing here sends, opens a database or
prints a credential.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import bot_credential
import private_data
import skill_config

CAPABILITIES = {"store", "remind", "ingest", "work"}


def check_registry(view):
    """Cross-field check declared in x-config.checks: a pure (view) -> [message]."""
    streams = (view.get("registry") or {}).get("streams") or {}
    if not streams:
        return ["registry.json /streams: needs at least one destination"]
    bare = sum(1 for entry in streams.values() if not entry.get("webhook") and not entry.get("channel_id"))
    return ["registry.json /streams/*: %d stream(s) have neither webhook nor channel_id" % bare] if bare else []


def registry_file(path=None):
    """The registry file in use: an explicit path, AGENT_CENTER_CONFIG, else the companion's registry.json."""
    return Path(path) if path else Path(private_data.registry_path())


def load(path=None):
    """The effective registry as a plain dict; raises skill_config.ConfigProblem."""
    explicit = path or os.environ.get("AGENT_CENTER_CONFIG")
    if not explicit:
        cfg = skill_config.load_config(__file__, config_dir=str(private_data.config_root()))
        return skill_config.thaw(cfg.get("registry"))
    skill = skill_config.Skill(__file__)
    target = Path(explicit)
    raw = {"registry": skill._parse(target, "registry file %s" % target.name)} if target.is_file() else {}
    problems = skill.problems(raw, stored=True)
    view = raw
    if not problems:
        view, problems = skill.effective(raw, os.environ, {})
    if problems:
        raise skill_config.ConfigError("\n".join(problems))
    return skill_config.thaw(view["registry"])


def load_or_empty(who):
    """{} when the registry file is absent, or one masked stderr line and {} when it is unusable.

    Delivery and polling paths use this so a broken registry costs the message, not the caller."""
    if not registry_file().is_file():
        return {}
    try:
        return load()
    except (skill_config.ConfigProblem, OSError, ValueError) as error:
        sys.stderr.write("%s: registry unusable (%s): %s\n" % (who, type(error).__name__,
                                                               str(error).replace("\n", "; ")))
        return {}


def readiness(registry, capabilities="store,remind"):
    """Problems that depend on the selected capabilities and the token sources; never resolves a token."""
    selected = {item.strip() for item in capabilities.split(",") if item.strip()}
    errors = []
    if selected - CAPABILITIES:
        errors.append("unsupported capability selection")
    errors.extend(bot_credential.config_errors(registry))
    token_ready = bot_credential.configured(registry)
    for entry in (registry.get("streams") or {}).values():
        webhook = urlparse(entry.get("webhook") or "")
        if not (webhook.scheme == "https" and webhook.netloc and webhook.path) and not (
                entry.get("channel_id") and token_ready):
            errors.append("a channel-only stream needs the bot_token secret (AGENT_CENTER_BOT_TOKEN, "
                          "reader.bot_token_ref or secrets/secrets.env)")
            break
    if selected & {"ingest", "work"}:
        if not registry.get("guild_id"):
            errors.append("guild_id is required for ingest/work")
        if not token_ready:
            errors.append("the bot_token secret is required for ingest/work")
        if not (registry.get("big_brother") or {}).get("user_id"):
            errors.append("big_brother.user_id is required for ingest/work")
    return errors


def doctor(path=None, capabilities="store,remind"):
    errors = []
    target = registry_file(path)
    try:
        private_data.check_destination(target)
    except (OSError, ValueError, RuntimeError) as error:
        errors.append("storage: " + str(error))
    try:
        errors.extend(readiness(load(path), capabilities))
    except skill_config.ConfigProblem as error:
        errors.extend(str(error).splitlines())
    except (OSError, ValueError) as error:
        errors.append("registry: %s" % type(error).__name__)
    return {"ready": not errors, "resolved_root": str(target.absolute().parent),
            "registry": str(target.absolute()), "scope": "configuration-only",
            "runtime_ready": None, "external_delivery_verified": False,
            "problems": errors}

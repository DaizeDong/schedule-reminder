"""Deterministic synthetic example inputs; never reads real data.

registry.json.example is built from config.schema.json: each field's synthetic `examples`, else its
default, with optional groups included so every field is shown. The database and task-override
examples describe formats owned elsewhere. Run: python tools/make_fixtures.py [--out DIR]
"""
import argparse
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def build(schema, node):
    while isinstance(node, dict) and "$ref" in node:
        target = schema
        for part in node["$ref"][2:].split("/"):
            target = target[part]
        node = dict(target, **{k: v for k, v in node.items() if k != "$ref"})
    if node.get("examples"):
        return node["examples"][0]
    if node.get("type") == "object" and "properties" in node:
        return {k: build(schema, sub) for k, sub in node["properties"].items()}
    if "default" in node:
        return node["default"]
    if node.get("type") == "object" and isinstance(node.get("additionalProperties"), dict):
        return {"example": build(schema, node["additionalProperties"])}
    if node.get("type") == "array":
        return [build(schema, node["items"])] if isinstance(node.get("items"), dict) else []
    kind = node.get("type")
    kind = [t for t in kind if t != "null"][0] if isinstance(kind, list) else kind
    return {"integer": node.get("minimum", 0), "number": node.get("minimum", 0), "boolean": False}.get(kind, "example")


def registry_example():
    schema = json.loads((REPO / "config.schema.json").read_text(encoding="utf-8"))
    value = build(schema, schema["properties"]["registry"])
    stream = build(schema, schema["$defs"]["stream"])
    stream.update(username="Reminders", desc="Due reminders", skill="schedule-reminder", owned_by="")
    value["streams"] = {"reminders": stream}
    value["commands"] = {"post": build(schema, schema["$defs"]["command"])}
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out')
    args = parser.parse_args()
    example_root = Path(args.out) if args.out else REPO
    example_root.mkdir(parents=True, exist_ok=True)
    for rel, value in {
        'db.sqlite3.example': {'format': 'SQLite', 'schema_user_version': 6,
                               'tables': ['items', 'events', 'meta', 'agent_operations',
                                          'notification_receipts', 'work_actions', 'work_action_stops'],
                               'ddl': 'skills/schedule-reminder/scripts/store.py::_DDL',
                               'action_ddl': 'skills/schedule-reminder/scripts/reminder_action_store.py::migrate'},
        'registry.json.example': registry_example(),
        'automation/tasks.local.json.example': {'schemaVersion': 1, 'tasks': {
            'schedule-reminder/scheduleremindertick': {'enabled': True, 'category': 'category-1',
                                                       'description': 'Synthetic example description'}}},
    }.items():
        # --out receives flat basenames; the source tree keeps each schema next to its DATA path.
        target = example_root/(Path(rel).name if args.out else rel)
        target.write_text(json.dumps(value, indent=2, ensure_ascii=False)+'\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()

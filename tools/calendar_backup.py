#!/usr/bin/env python3
"""Helper for the 5 AM backup of the My Calendar artifact.

The calendar keeps its data in the artifact's database:
    events/<YYYY-MM>, trash/<YYYY-MM>, lists/<name>   each {"items": [...]}
A backup is stored in the same database, in the format the app reads back:
    backups/<id>        {"createdAt", "label", "by", "parts", "bytes", "sessions", "clients"}
    backupParts/<id>-N  {"chunk": "<piece of the JSON text>"}
The meta document (backups/<id>) must be written LAST, after every part.

Commands (inputs are files saved by db_list with as_file, one JSON object per line):

  make  --events F --trash F --lists F --id ID --out DIR
        Writes DIR/part-N.json and DIR/meta.json, and prints the writes to do,
        in order, as JSON: [{"path": ..., "file": ...}, ...]

  prune --backups F --parts F [--keep-days 30]
        Prints delete ops for backups older than the kept days, in groups of
        at most 50, as JSON: [[{"op": "delete", "path", "ifVersion"}, ...], ...]
"""
import argparse
import datetime as dt
import json
import os
import sys

CHUNK = 120000  # characters; stays under the 256 KiB a document may hold


def read_docs(path):
    """Yield (id, data, version) from a db_list file."""
    if not path:
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line[line.find("{"):])
            if "id" in obj:
                yield obj["id"], obj.get("data") or {}, obj.get("version")


def make(args):
    docs = {}
    for col, path in (("events", args.events), ("trash", args.trash), ("lists", args.lists)):
        for doc_id, data, _ in read_docs(path):
            items = data.get("items")
            if isinstance(items, list):
                docs[col + "/" + doc_id] = items
    if not any(k.startswith("events/") for k in docs) and "lists/clients" not in docs:
        sys.exit("No calendar data found: refusing to make an empty backup.")
    text = json.dumps({"version": 1, "docs": docs}, ensure_ascii=False, separators=(",", ":"))
    os.makedirs(args.out, exist_ok=True)
    parts = max(1, -(-len(text) // CHUNK))
    plan = []
    for i in range(parts):
        fp = os.path.abspath(os.path.join(args.out, "part-%d.json" % i))
        with open(fp, "w", encoding="utf-8") as f:
            json.dump({"chunk": text[i * CHUNK:(i + 1) * CHUNK]}, f, ensure_ascii=False)
        plan.append({"path": "backupParts/%s-%d" % (args.id, i), "file": fp})
    sessions = sum(1 for k, v in docs.items() if k.startswith("events/") for e in v
                   if isinstance(e, dict) and not e.get("isReminder"))
    meta = {
        "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "label": "Daily backup",
        "by": "scheduled",
        "parts": parts,
        "bytes": len(text),
        "sessions": sessions,
        "clients": len(docs.get("lists/clients", [])),
    }
    fp = os.path.abspath(os.path.join(args.out, "meta.json"))
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(meta, f)
    plan.append({"path": "backups/" + args.id, "file": fp})
    print(json.dumps(plan, indent=1))


def prune(args):
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.keep_days)
    part_versions = {doc_id: v for doc_id, _, v in read_docs(args.parts)}
    ops = []
    for doc_id, data, version in read_docs(args.backups):
        try:
            created = dt.datetime.fromisoformat(data["createdAt"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if created >= cutoff:
            continue
        for i in range(int(data.get("parts") or 1)):
            pid = "%s-%d" % (doc_id, i)
            if pid in part_versions:
                ops.append({"op": "delete", "path": "backupParts/" + pid, "ifVersion": part_versions[pid]})
        ops.append({"op": "delete", "path": "backups/" + doc_id, "ifVersion": version})
    print(json.dumps([ops[i:i + 50] for i in range(0, len(ops), 50)], indent=1))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--events")
    m.add_argument("--trash")
    m.add_argument("--lists")
    m.add_argument("--id", required=True)
    m.add_argument("--out", required=True)
    p = sub.add_parser("prune")
    p.add_argument("--backups")
    p.add_argument("--parts")
    p.add_argument("--keep-days", type=int, default=30)
    args = ap.parse_args()
    make(args) if args.cmd == "make" else prune(args)


if __name__ == "__main__":
    main()

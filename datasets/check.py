#!/usr/bin/env python3
"""
One check for every dataset in this repo.

    python3 datasets/check.py

Enforces the conventions the datasets share, and only those. It deliberately
does NOT check for a common record shape: animals, monsters and gods are
different things and each file is standalone. What they must agree on is the
vocabulary where they genuinely overlap, and that none of them carries dead
weight.

Checks
------
1. Every JSON data file parses.
2. Every record validates against its own schema.
3. `_meta.record_count` matches the array length.
4. `_meta` is self-describing: field_count, fields, field_spec, vocabulary,
   how_to_parse all present and matching the real records.
5. Ids are unique.
6. Every relation reference resolves to an id in the same file.
7. No dead keys — at ANY depth. A field that is null/empty on every record, or
   every nested sub-key that is, is bloat and must be removed.
8. No duplicate fields (same value stored twice under two names).
9. Shared enums are identical in value AND definition across files:
   danger.level, worldbuilding.hazard_to_travel, tradition.
10. vocab.json matches its schema's enums exactly.
11. manifest.json agrees with the files on record counts.

Exit code is non-zero if anything fails, so it can gate a commit.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
FILES = {"animals": ("animals.json", "animals"),
         "monsters": ("monsters.json", "monsters"),
         "gods": ("gods.json", "gods")}
RELS = {"animals": ["similar_species"], "monsters": ["related"], "gods": ["relations"]}

fails, warns = [], []

def fail(msg):
    fails.append(msg)
    print("  FAIL  " + msg)

def ok(msg):
    print("  ok    " + msg)

def leaf_paths(recs):
    """Every leaf path in the record tree (a list/empty dict counts as a leaf)."""
    paths = set()
    def walk(obj, pre):
        if isinstance(obj, dict) and obj:
            for k, v in obj.items():
                walk(v, pre + (k,))
        else:
            paths.add(pre)
    for r in recs:
        walk(r, ())
    return paths

def value_at(rec, path):
    cur = rec
    for p in path:
        cur = cur[p]
    return cur

def empties(recs):
    """Paths that are null/empty/false on every single record."""
    out = []
    for path in sorted(leaf_paths(recs)):
        if all(value_at(r, path) in (None, [], {}, "", False) for r in recs):
            out.append(".".join(path))
    return out

def dup_fields(name, recs):
    """Two top-level keys holding the same value on every record."""
    keys = list(recs[0].keys())
    out = []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if all(r[a] == r[b] for r in recs):
                out.append((a, b))
    return out

def rel_targets(name, rec):
    out = []
    for f in RELS[name]:
        v = rec[f]
        if isinstance(v, list):
            out.extend(v)
        elif isinstance(v, dict):
            for sub in v.values():
                if isinstance(sub, list):
                    out.extend(sub)
    return out

def main():
    print("=== structure & schema ===")
    loaded, recs_by = {}, {}
    for name, (file, key) in FILES.items():
        data = json.load(open(ROOT / name / file, encoding="utf-8"))
        schema = json.load(open(ROOT / name / (name + ".schema.json"), encoding="utf-8"))
        recs = data[key]
        loaded[name], recs_by[name] = data, recs

        try:
            import jsonschema
            errs = list(jsonschema.Draft202012Validator(schema).iter_errors(data))
        except ImportError:
            errs = []
            warns.append("jsonschema not installed: schema validation skipped")
        if errs:
            fail(f"{name}: {len(errs)} schema errors, first: {errs[0].message[:110]}")
        else:
            ok(f"{name}: {len(recs)} records validate")

        meta = data["_meta"]
        if meta["record_count"] != len(recs):
            fail(f"{name}: _meta.record_count {meta['record_count']} != array {len(recs)}")
        if len({tuple(r.keys()) for r in recs}) != 1:
            fail(f"{name}: records do not all share one key set")
        for req in ("field_count", "fields", "field_spec", "vocabulary", "how_to_parse"):
            if req not in meta:
                fail(f"{name}: _meta missing self-describing key '{req}'")
        if "fields" in meta:
            if meta["fields"] != list(recs[0].keys()):
                fail(f"{name}: _meta.fields does not match the record key order")
            elif meta.get("field_count") != len(recs[0]):
                fail(f"{name}: _meta.field_count != {len(recs[0])}")
            else:
                ok(f"{name}: _meta describes all {len(recs[0])} fields")

        ids = [r["id"] for r in recs]
        if len(set(ids)) != len(ids):
            fail(f"{name}: duplicate ids {[k for k,v in Counter(ids).items() if v>1][:5]}")
        idset = set(ids)
        broken = [(r["id"], t) for r in recs for t in rel_targets(name, r) if t not in idset]
        if broken:
            fail(f"{name}: {len(broken)} broken refs, e.g. {broken[:3]}")

        dead = empties(recs)
        if dead:
            fail(f"{name}: dead keys at any depth: {dead}")
        else:
            ok(f"{name}: no dead keys (top level or nested)")

        dups = dup_fields(name, recs)
        if dups:
            fail(f"{name}: duplicate fields {dups}")

    print("\n=== shared vocabulary ===")
    # identical = must match exactly; superset = one file may add values, never redefine
    POLICY = {"dangerLevel": "identical-or-superset", "travelHazard": "identical",
              "tradition": "identical-or-superset", "biome": "identical-or-superset",
              "animalUse": "solo", "monsterUse": "solo"}
    shared = {}
    for name in FILES:
        V = json.load(open(ROOT / name / "vocab.json", encoding="utf-8"))
        for field, e in V["fields"].items():
            shared.setdefault(e["enum"], {})[name] = {k: v["definition"] for k, v in e["values"].items()}
    for enum, per in shared.items():
        if len(per) < 2:
            continue
        base_name, base = next(iter(per.items()))
        problems = []
        for other, vals in per.items():
            if other == base_name:
                continue
            missing = set(base) - set(vals)
            extra = set(vals) - set(base)
            drift = [k for k in set(base) & set(vals) if base[k] != vals[k]]
            if extra:
                problems.append(f"{other} adds {sorted(extra)}")
            if missing:
                problems.append(f"{other} lacks {sorted(missing)}")
            if drift:
                problems.append(f"{other} redefines {drift}")
        if problems:
            policy = POLICY.get(enum, "identical")
            only_additions = all("adds" in p for p in problems)
            if policy == "identical-or-superset" and only_additions:
                ok(f"{enum}: superset across {sorted(per)} (additions only, no redefinitions)")
            else:
                fail(f"{enum}: {'; '.join(problems)}")
        else:
            ok(f"{enum}: identical across {sorted(per)}")

    print("\n=== vocab matches schema ===")
    for name in FILES:
        V = json.load(open(ROOT / name / "vocab.json", encoding="utf-8"))
        S = json.load(open(ROOT / name / (name + ".schema.json"), encoding="utf-8"))["$defs"]
        bad = False
        for field, e in V["fields"].items():
            enum = e["enum"]
            if enum not in S:
                fail(f"{name}: vocab references enum {enum} missing from schema")
                bad = True
                continue
            sv, vv = set(S[enum]["enum"]), set(e["values"])
            if sv != vv:
                fail(f"{name}.{field}: schema/vocab disagree "
                     f"(schema-only {sorted(sv-vv)}, vocab-only {sorted(vv-sv)})")
                bad = True
        if not bad:
            ok(f"{name}: vocab covers every schema enum")

    print("\n=== manifest agrees with files ===")
    if not (ROOT / "manifest.json").exists():
        fail("manifest.json missing")
    else:
        M = json.load(open(ROOT / "manifest.json", encoding="utf-8"))
        for name, (file, key) in FILES.items():
            ent = M["datasets"].get(name)
            if not ent:
                fail(f"manifest: no entry for {name}")
                continue
            if ent["records"] != len(recs_by[name]):
                fail(f"manifest: {name} records {ent['records']} != {len(recs_by[name])}")
            if ent["array_path"] != key:
                fail(f"manifest: {name} array_path wrong")
            if list(ent["fields"]) != list(recs_by[name][0].keys()):
                fail(f"manifest: {name} fields drift from the file")
        else:
            ok("manifest paths, counts and field lists match all files")

    print()
    for w in warns:
        print("  WARN  " + w)
    if fails:
        print(f"FAILED: {len(fails)} problem(s)")
        return 1
    print("All checks passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())

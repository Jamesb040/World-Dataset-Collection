#!/usr/bin/env python3
"""
Generate datasets/manifest.json — the machine-readable index of every dataset.

Purpose: a consumer (human or model) picks a file, reads the manifest, and knows
how to parse it without opening 3.3 MB of data or guessing. Each entry carries
the file path, record count, the array path holding the records, the enums in
play, and a field spec with types and prose for every key.

    python3 datasets/build_manifest.py
"""
import json
from collections import OrderedDict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent

NOTES = {
"animals": {
 "id":"Stable slug, primary key. Referenced by similar_species.",
 "scientific_name":"Binomial name; null where the taxon is described loosely.",
 "taxonomy":"class/order/family/diet. Filter on class and diet, not family.",
 "size":"Metric. length_cm and mass_kg are [min,max]; shoulder_cm is one value. null = honestly unknown.",
 "biomes":"Controlled vocabulary, 18 values.",
 "regions":"Human-readable regions, not coordinates.",
 "danger":"level is the filter; venomous means injected venom only.",
 "uses":"What people DO with the animal (roles).",
 "products":"What they TAKE OFF it (materials). Never overlaps uses.",
 "conservation":"IUCN style; 'extinct' is a dataset extension.",
 "extinct":"True when no living population remains anywhere.",
 "worldbuilding":"Mechanical flags plus a one-line hook.",
 "similar_species":"Ids in this same file. Every entry resolves."},
"monsters": {
 "id":"Stable slug, primary key.",
 "kind":"individual | species | group | class. Filter on this, never on inclusion_class.",
 "inclusion_class":"The original catalogue's free-text label. Kept for nuance; do not filter.",
 "tradition":"Controlled vocabulary shared with the gods dataset.",
 "origin":"Verbatim source fields; region may be mythic, not geographic.",
 "attestation":"Earliest source and how certain that dating is.",
 "size":"Metric ranges; 'reported' is false when no dimension had a sourced figure.",
 "biomes":"Controlled vocabulary shared with the animals dataset.",
 "habitat":"Original free-text habitat strings, verbatim.",
 "danger":"level is derived from text. derived:true says so.",
 "uses":"Narrative function: what the entity does in a story or to a person.",
 "related":"Ids in this same file, bidirectional.",
 "examples":"Named individuals belonging to a species or group record.",
 "batch":"Original compilation batch 1-12. Provenance only."},
"gods": {
 "id":"<tradition>_<slug(name)>, stable primary key.",
 "tradition":"Controlled vocabulary shared with the monsters dataset.",
 "pantheon":"The source's own string (351 distinct). Do not filter; use tradition.",
 "culture_group":"The source's macro-group, verbatim. This is what tradition was derived from.",
 "rank":"Derived from the type cell.",
 "type":"The source's type cell, verbatim (577 distinct).",
 "gender":"Includes nonbinary (source 'NB') and group (source 'Group').",
 "disposition":"unknown on 1,850 records: the source gives no alignment.",
 "domains":"Sphere of influence. The core filter. Different from biomes by design.",
 "domain_raw":"The source domain cell, verbatim. 282 records have no enum value but keep their text here.",
 "abode":"Where the deity dwells, verbatim.",
 "worship":"cult_raw holds every cult citation; the others are keyword-sorted subsets.",
 "relations":"Ids in this same file. parent_of and sibling_of are derived by back-reference.",
 "danger":"level is derived from text, with a floor for primordial/monstrous types.",
 "sr_no":"Source CSV row number, verbatim."},
}
DESC = {
 "animals":"Real animals, living and recently extinct, for worldbuilding.",
 "monsters":"Mythological, folkloric and fantastic entities.",
 "gods":"Deities across 23 traditions, with genealogy.",
}
FILES = {"animals":("animals.json","animals"), "monsters":("monsters.json","monsters"),
         "gods":("gods.json","gods")}
PY = {"str":"string","int":"integer","float":"number","bool":"boolean","list":"array","dict":"object"}

def py(v):
    return PY.get(type(v).__name__, "any")

def describe(v):
    t = py(v)
    if t == "array":
        inner = py(v[0]) if v else "any"
        return OrderedDict([("type","array"),("items",inner)])
    if t == "object":
        return OrderedDict([("type","object"),("keys",OrderedDict((k, py(x)) for k,x in v.items()))])
    return OrderedDict([("type",t)])

def field_spec(recs, notes):
    out = OrderedDict()
    for k in recs[0]:
        vals = [r[k] for r in recs]
        d = describe(recs[0][k])
        if d["type"] == "array" and d["items"] == "any":
            kinds = {py(x) for x in recs[0][k]}
            d["items"] = sorted(kinds)[0] if len(kinds) == 1 else "any"
        if any(x is None for x in vals):
            d["nullable"] = True
        if k in notes:
            d["description"] = notes[k]
        out[k] = d
    return out

manifest = OrderedDict()
manifest["$comment"] = ("Machine-readable index of every dataset. Pick a file, read its entry, and you can "
                        "parse it without opening the data. Generated by build_manifest.py; do not hand-edit.")
manifest["generated_on"] = date.today().isoformat()
manifest["conventions"] = OrderedDict([
 ("independent_files", "Each dataset defines only the fields it can fill. None requires the others; any one can be used alone."),
 ("shared_vocabulary", ["dangerLevel", "travelHazard", "tradition"]),
 ("id_style", "snake_case, stable, never renamed. Each file has its own id namespace."),
 ("null_policy", "Missing facts are null or [] and the key is still present. Absent keys never happen, so consumers never need defensive checks."),
 ("no_dead_keys", "A field empty on every record is deleted, not reserved for a future source."),
 ("self_describing", "Each file's _meta carries field_count, fields (names in order), vocabulary and how_to_parse. The manifest repeats this so you can choose a file without opening it."),
])
manifest["datasets"] = OrderedDict()
for name, (file, key) in FILES.items():
    D = json.load(open(ROOT / name / file, encoding="utf-8"))
    R = D[key]
    vocab = json.load(open(ROOT / name / "vocab.json", encoding="utf-8"))
    manifest["datasets"][name] = OrderedDict([
        ("file", f"datasets/{name}/{file}"),
        ("schema", f"datasets/{name}/{name}.schema.json"),
        ("vocab", f"datasets/{name}/vocab.json"),
        ("description", DESC[name]),
        ("records", len(R)),
        ("root_keys", list(D.keys())),
        ("array_path", key),
        ("standalone", True),
        ("enums", OrderedDict((f, e["enum"]) for f, e in vocab["fields"].items())),
        ("fields", field_spec(R, NOTES[name])),
    ])
json.dump(manifest, open(ROOT / "manifest.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
open(ROOT / "manifest.json", "a", encoding="utf-8").write("\n")
print("wrote manifest.json:", dict((k, v["records"]) for k, v in manifest["datasets"].items()))
print("  fields:", {k: len(v["fields"]) for k, v in manifest["datasets"].items()})

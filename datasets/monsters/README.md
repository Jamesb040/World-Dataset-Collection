# Monsters & Mythical Entities Dataset (v2)

352 mythological, folkloric and fantastic entities — one valid JSON document you can actually query.

```
datasets/monsters/
├── monsters.json         # {_meta, monsters[352]}
├── monsters.schema.json  # JSON Schema draft 2020-12
├── vocab.json            # every controlled value, defined, with live counts
└── README.md
```

**Why this file exists.** The original `monsters_data.json` was not usable as data. It was
**12 concatenated JSON documents** (a single `json.load()` throws *Extra data*), it had **10 different
key-sets**, `entity_kind` had **63 free-text values**, `origin.tradition` had **227**, `habitat` had
**565 distinct strings**, and `inclusion_class` had **335 values across 352 records** — one per record,
so it could not be filtered at all. It also mixed in redirect stubs, a completion declaration and
cross-reference clusters as if they were creatures.

v2 keeps every word of the original research and adds the layer that was missing: **enums you can
filter on**, one record shape everywhere, and a query surface identical to
[`datasets/animals/animals.json`](../animals/) so one script reads both.

## What changed

| v1 | v2 |
|---|---|
| 12 concatenated documents | one `{_meta, monsters}` document |
| 10 key-sets, 5–19 keys per record | 23 keys on every record, same order |
| `entity_kind`: 63 values | `kind`: `individual` / `species` / `group` / `class` |
| `origin.tradition`: 227 values | `tradition`: 29 values (original text kept in `origin`) |
| `habitat`: 565 free strings | `biomes`: 20 values (original strings kept in `habitat`) |
| `weakness_or_defeat` | `weaknesses` |
| `size_m` | `size`, metric, with an honest `reported` flag |
| `related_record_ids` (6 broken) | `related` — repaired, **bidirectional**, all resolving |
| — | `danger`, `uses`, `worldbuilding` (derived, filterable) |
| stubs/declarations/clusters mixed in | moved to `_meta`: `redirects`, `editorial_records`, `cross_references` |

Record count: **352 entities**. The other 30 v1 records were 9 redirect stubs, 13 editorial/meta
records and 8 cross-reference clusters; they are preserved in `_meta`, not deleted.

## The record (fixed key order, 23 keys)

```json
{
  "id": "greek-medusa",
  "name": "Medusa",
  "aliases": ["Gorgon Medusa", "Medousa"],
  "kind": "individual",
  "inclusion_class": "mortal Gorgon",
  "tradition": "greek",
  "origin": { "tradition": "Greek mythology", "culture": "Pan-Hellenic", "region": "Remote western Ocean" },
  "attestation": { "summary": "…", "certainty": "high" },
  "appearance": { "summary": "…", "variant_notes": "…" },
  "size": { "height_m": [1.6, 2.0], "length_m": null, "wingspan_m": [3, 5],
            "diameter_m": null, "confidence": "medium", "basis": "…", "reported": true },
  "biomes": ["sky", "coastal", "wilderness"],
  "habitat": ["Remote western lands", "A lair near Ocean"],
  "abilities": ["Petrifying gaze", "Living serpent hair", "Flight in some versions", "…"],
  "weaknesses": "Perseus avoids direct eye contact using a reflective surface…",
  "behavior": "Varies by source; often encountered sleeping rather than actively hunting.",
  "danger": { "level": "high", "venomous": false, "disease_risk": null, "derived": true },
  "uses": ["punishment", "threat"],
  "worldbuilding": { "mount": false, "hazard_to_travel": "high", "fantasy_hook": "…" },
  "related": ["greek-gorgons-species", "greek-pegasus", "…"],
  "examples": [],
  "modern_reuse": "…",
  "source_refs": ["Hesiod, Theogony 270-280", "…"],
  "notes": null,
  "batch": 1
}
```

### Reading the derived fields honestly

`kind`, `tradition`, `biomes`, `danger`, `uses` and `worldbuilding.mount` are **derived mechanically**
from the original text (deterministic keyword rules over `abilities`, `behavior`, `appearance`,
`weaknesses`, `modern_reuse`). They are **filters, not scholarly claims**:

- `danger.level` is a keyword read of the description plus the size range — not an editorial judgement.
  Medusa reads `high` because her description says "petrifying"; Cerberus reads `moderate` because his
  size range is modest and the text stresses guarding rather than killing.
- `uses` describe **narrative function**, not economy: what the entity does in a story. That is why the
  vocabulary (`guardian`, `oracle`, `tempter`, `omen`) is different from the animals file's `uses`
  (`food`, `transport`, `ploughing`), which describe what people do with the animal.
- `danger.derived: true` on every record says so, in-band.
- `inclusion_class` is the original free-text label, kept for nuance. **Never filter on it** — filter
  on `kind`.

## Schema scope

23 fields. `notes` was removed after an audit found it empty on all 352 records — the original prose
survives in `modern_reuse`, `weaknesses`, `behavior` and `appearance`.

This file is **standalone**. It shares no record shape with the animals or gods datasets: different
things, different fields, no schema `$ref` crossing files. It does share three vocabularies —
`danger.level`, `worldbuilding.hazard_to_travel`, `tradition` — and the `biome` values for natural
terrain, all with the same wording. Its `use` enum is **not** the animals one: here it describes what
the entity does in a story (`guardian`, `tempter`), there it describes what people do with the animal
(`food`, `ploughing`). The two are named `monsterUse` and `animalUse` in the schemas so they cannot be
joined by accident.

`_meta.fields`, `_meta.field_spec` and `_meta.how_to_parse` describe every key, so the file can be
parsed from its header.

## Coverage

| Tradition | n | Tradition | n | Tradition | n |
|---|---|---|---|---|---|
| greek | 81 | celtic | 14 | persian | 6 |
| norse_germanic | 41 | egyptian | 13 | christian | 6 |
| south_asian | 34 | chinese | 12 | basque | 3 |
| oceanic | 23 | mesopotamian | 11 | southeast_asian | 3 |
| jewish | 15 | slavic | 11 | roman | 2 |
| african | 15 | islamic | 11 | french | 2 |
| americas | 15 | japanese | 11 | iberian | 2 |
| | | | | alpine_germanic, western_european, american_folklore, cross_cultural, other | 1 each |

Kinds: 183 species, 138 individuals, 25 groups, 6 classes.
Danger: 18 extreme, 151 high, 137 moderate, 44 low, 2 none.
`worldbuilding.mount` is true for 32 entities — Sleipnir, the kelpie, the tatzelwurm, Pan.

## Using it

```bash
# what lurks in a cave?
jq -r '.monsters[] | select(.biomes | index("underground")) | "\(.name)\t\(.danger.level)"' monsters.json

# a mountable creature for a northern campaign
jq -r '.monsters[] | select(.worldbuilding.mount) | select(.tradition | test("norse|celtic|slavic")) | .name' monsters.json

# things that tempt or bargain, for a villain's ally
jq -r '.monsters[] | select(.uses | index("tempter")) | .name' monsters.json

# guardians that are not also treasure hoards
jq -r '.monsters[] | select(.uses | index("guardian")) | select(.uses | index("treasure_guard") | not) | .name' monsters.json

# everything Greek that is an individual with a sourced attestation
jq -r '.monsters[] | select(.tradition=="greek" and .kind=="individual" and .attestation.certainty=="high") | .name' monsters.json

# walk the graph: Medusa's neighbours
jq -r '.monsters[] | select(.id=="greek-medusa") | .related[]' monsters.json | xargs -I{} jq -r --arg i {} '.monsters[] | select(.id==$i) | .name' monsters.json
```

Pair with the animals dataset to populate a region:

```bash
# real hazards + mythic ones in the same biome vocabulary
jq -r '.animals[]  | select(.biomes|index("montane")) | "\(.name)  [real, \(.danger.level)]"' ../animals/animals.json
jq -r '.monsters[] | select(.biomes|index("montane")) | "\(.name)  [myth, \(.danger.level)]"' monsters.json
```

## Validation

```bash
pip install jsonschema
python -c "import json,jsonschema; jsonschema.Draft202012Validator(
  json.load(open('monsters.schema.json'))).validate(json.load(open('monsters.json'))); print('valid')"
```

Checked on build: 0 schema errors, 352 unique ids, every `related` entry resolves, no self-references,
relations bidirectional, `_meta.record_count` matches, all 12 batches represented, redirect targets and
cluster references all resolve.

Two cluster references in the source pointed at records that never existed (`greek-striges`,
`japanese-kitsune-in-east-asian`); they are dropped and listed in `_meta.dropped_references` rather than
silently pointing nowhere.

## Provenance

Ids are unchanged from v1, so links to the old catalogue still work.
Cite as: *Monsters, Mythical Creatures and Fantastic Entities, v2.0.0, World-Dataset-Collection.*

Ancient mythological concepts are generally public domain; particular modern designs, stories and
adaptations may remain protected. Credit living cultures when using Indigenous or sacred material.

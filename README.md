# World-Dataset-Collection
Data of the World , Real , Mythical or Fantasy .

## Datasets

Each dataset is a single valid JSON document with a `_meta` header and one uniform record shape,
a JSON Schema, and a `vocab.json` that defines every controlled value.

| Path | Records | What it is |
|---|---|---|
| [`datasets/animals/`](datasets/animals/README.md) | 150 | Real animals (living + recently extinct) for worldbuilding: biome, danger, human uses, mount/pack/livestock flags. |
| [`datasets/monsters/`](datasets/monsters/README.md) | 352 | Mythological, folkloric and fantastic entities: tradition, kind, biome, danger, narrative function, sourced attestation. |
| `monsters_data.json` | 382 | **Legacy v1** of the monsters catalogue. Superseded by `datasets/monsters/monsters.json`; kept for provenance. |
| [`datasets/gods/`](datasets/gods/README.md) | 2200 | Deities: tradition, rank, domains, abode, symbols, cult texts, **genealogy** (parent/child/consort/sibling), danger. Built from the Creators Quest *God - 2200* CSV. |
| `The UnBelievable with Dan Aykroyd.json` | — | Episode/story compilation for the History Channel series. |

## Using one dataset on its own

Each dataset is a complete, standalone file. Pick any one; you never need the others, and you never
need to read the whole thing to learn its shape.

```bash
# the header tells you everything: field names, types, prose, enums, and how to walk it
jq '._meta | {record_count, field_count, fields, how_to_parse}' datasets/gods/gods.json
```

Every file carries, in `_meta`:

| Key | What it gives you |
|---|---|
| `record_count` | how many records |
| `field_count`, `fields` | every key, in the exact order the records use them |
| `field_spec` | type, nullability and a one-line description per field |
| `vocabulary` | which enums apply and which file holds their definitions |
| `how_to_parse` | the path to the array and the contract in one sentence |

`datasets/manifest.json` repeats all of it for all three files in one small document, so a tool — or a
model — can choose a file and write a parser without opening any data at all.

**Independence is tested, not claimed:** `datasets/check.py` copies each file to an empty directory and
parses it with no other file present, and confirms no schema `$ref` crosses between datasets.

## Schemas: different shapes, shared vocabulary

**There is deliberately no common record schema.** A god is not a monster and a monster is not a
beast; forcing one shape on all three would mean every file carrying fields it can never fill.

What the three files *do* share is a vocabulary, and only where they genuinely overlap:

| Shared | Values | Why |
|---|---|---|
| `danger.level` | none / low / moderate / high / extreme (+ `unknown` for gods) | the one scale all three can answer |
| `worldbuilding.hazard_to_travel` | none / low / moderate / high | same |
| `tradition` | 29 in monsters, 30 in gods (gods adds `fictional`) | same cultures, same names |
| `biomes` | 20 | monsters and animals both inhabit a world |

Everything else is per-file by design: `uses` means *what people do with the animal* in animals
(`food`, `ploughing`) and *what the entity does in a story* in monsters (`guardian`, `tempter`). Those
two are different concepts, so they are deliberately **not** one enum — the schemas name them
`animalUse` and `monsterUse` to make it impossible to join them by accident.
Related-entity links are `similar_species` (animals), `related` (monsters) and `relations` — a full
kinship graph (gods). Those are different things and are named differently on purpose.

The definitions of shared values are word-for-word identical across files, so `danger.level: high`
means the same thing everywhere. `datasets/check.py` enforces this, and fails the build if any file
drifts:

```bash
python3 datasets/check.py         # schema validity, ids, refs, dead keys, enums, manifest, independence
python3 datasets/build_vocab.py   # regenerate all three vocab.json from one definition file
python3 datasets/build_manifest.py && python3 datasets/embed_spec.py
```

```bash
# everything dangerous in a mountain biome, real and mythic
jq -r '.animals[]  | select(.biomes|index("montane")) | "REAL  \(.name)\t\(.danger.level)"'  datasets/animals/animals.json
jq -r '.monsters[] | select(.biomes|index("montane")) | "MYTH  \(.name)\t\(.danger.level)"' datasets/monsters/monsters.json
# same danger scale, different question, same script
jq -r '.gods[]     | select(.danger.level=="high") | "GOD   \(.name)\t\(.tradition)"'         datasets/gods/gods.json
```

## Why `monsters_data.json` is legacy

It is **12 concatenated JSON documents**, so `json.load()` fails with *Extra data*; it has 10 different
key-sets, 63 `entity_kind` values, 227 `origin.tradition` values, 565 distinct `habitat` strings, and
`inclusion_class` is unique per record (335 values across 352 records) so it cannot be filtered.
`datasets/monsters/` fixes all of that without discarding any of the original research — original
free-text is preserved alongside the normalised enums. See its README for the full change table.

Reading the legacy file as a stream:

```python
import json
src = open("monsters_data.json").read()
dec, i, docs = json.JSONDecoder(), 0, []
while i < len(src):
    while i < len(src) and src[i] in " \n\r\t":
        i += 1
    if i >= len(src):
        break
    doc, i = dec.raw_decode(src, i)
    docs.append(doc)
```

## Conventions

- Data lives under `datasets/<name>/`: the data, `<name>.schema.json`, `vocab.json`, `README.md`,
  and the script that builds it (`build_<name>.py`).
- **No shared record schema.** Each dataset defines only its own fields. Bloat is a bug.
- **No dead keys.** A field that is empty on every record gets deleted, not reserved. `check.py` fails on one.
- **Shared enums are identical in value and definition** across every file that uses them.
- Ids are stable slugs and are never reused or renamed.
- Unknown values are `null` or `[]`, never invented and never omitted.
- Every derived or normalised field says so in `_meta.derivation_notes` and keeps the source text next to it.

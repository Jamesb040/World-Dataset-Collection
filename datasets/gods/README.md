# Pantheon Dataset — 2,200 deities

Built from your `gods-filtered.csv`. 2,200 rows in, 2,200 records out, schema-valid, deterministic rebuild.

```
datasets/gods/
├── gods.json                 # {_meta, gods[2200]} — 22 fields per record
├── gods.schema.json          # JSON Schema draft 2020-12, enums enforced
├── build_gods.py             # the converter (idempotent: same CSV -> identical JSON)
├── source/gods-filtered.csv  # your export, kept verbatim as provenance
└── example/                  # the earlier 40-row sample, no longer used
```

```bash
python3 datasets/gods/build_gods.py datasets/gods/source/gods-filtered.csv
```

## Field mapping — CSV column → JSON field

| CSV column | JSON | Treatment |
|---|---|---|
| `sr_no` | `sr_no`, `source_row` | verbatim audit key |
| `name` | `name`, `id` | id is `<tradition>_<slug(name)>` |
| `pantheon` | `pantheon` | verbatim, 351 distinct values |
| `culture_group` | `culture_group`, `tradition` | verbatim + 16→23 tradition mapping |
| `gender` | `gender` | `M`/`F`/`Group`/`NB` → `masculine`/`feminine`/`group`/`nonbinary` |
| `type` | `type`, `rank` | verbatim (577 values) + 6-value rank |
| `domain` | `domain_raw`, `domains` | verbatim + 84-value enum |
| `aliases` | `aliases` | split on `;` |
| `father`/`mother` | `relations.child_of` | resolved to ids |
| `father_type`/`mother_type` | `relations.parent_types` | verbatim |
| `consort_spouse` | `relations.consort_of` | resolved, made symmetric |
| `abode` | `abode` | verbatim |
| `symbols_attributes` | `symbols`, `sacred_animals`, `implements` | split + 83-animal / 63-object word lists |
| `festivals_texts_cult` | `worship.cult_raw`, `.texts`, `.temples`, `.festivals` | split, then keyword-sorted |
| `description` | `description`, `danger`, `disposition`, `worldbuilding.patronage` | verbatim + derived |

Derived and back-referenced: `parent_of` and `sibling_of` are computed from the parent links, so
genealogy is traversable both ways — the source only points upward.

Only fields this CSV can actually fill are present (**22**). Six reserved-for-later keys were removed
after an audit found them empty on every one of the 2,200 records:

`epithets`, `notes`, `danger.to_mortals`, `worldbuilding.fantasy_hook`, `worship.offerings`,
`relations.rival_of` — plus `source_row`, which duplicated `sr_no` exactly.

A field that never carries data is bloat. `datasets/check.py` now walks **every nested path** and fails
the build if one reappears, and also fails on two fields holding identical values on every record.

`domains` is gods-only. It is not the same thing as `biomes` in the animals and monsters files
(where a thing lives) and is deliberately not merged with it.

## What the data actually looks like

| | |
|---|---|
| Traditions | 23 — south_asian 280, americas 200, greek 180, african 158, chinese 155, egyptian 150, mesopotamian 142, southeast_asian 131, oceanic 121, roman 120, norse_germanic 120, japanese 120, persian 84, celtic 71, baltic_finnic 32, slavic 31, western_european 26, cross_cultural 23, korean 17, islamic 11, christian 11, fictional 10, jewish 7 |
| Rank | deity 1791, spirit 222, hero 96, primordial 48, titan 26, personification 17 |
| Gender | masculine 1245, feminine 715, group 143, nonbinary 97 |
| Domains mapped | 1918 / 2200 (87%) across 84 values |
| Genealogy | 673 with resolved parents, 335 with resolved children, 618 with consorts |
| Danger | low 1490, high 434, none 144, moderate 132 |

## Honest limits — read before trusting a field

These are the places where the conversion is a **filter, not scholarship**. Each is visible in the
data so you can correct it.

1. **282 records have `domains: []`.** The source lists spheres like *Afterthought; Excuses;
   Hindsight*, *Flatulence*, *Children's first speech*. They get no enum value, but nothing is lost:
   the original is in `domain_raw`, which is searchable. I did not invent a category for them.

2. **`danger.level` is keyword-derived**, with a floor: anything typed monstrous, demonic, titanic or
   primordial cannot rate below `moderate`. It reads *what the text says*, not what you would rule at a
   table. Medusa is `high`, Hestia is `low`, Chaos is `high`. `derived: true` on every record.

3. **`disposition` is `unknown` for 1,850 of 2,200.** The CSV gives spheres and a one-line description,
   not alignment. Anything else would be fabrication dressed as data.

4. **551 kin references are unresolved**, and 7 are ambiguous. Names like `Ernmas`, `Vishrava`,
   `Kaikesi` appear as parents but have no row in this file; `Oceanus` exists in both Greek and Roman,
   so the same-pantheon match is used and anything still ambiguous is **listed, not guessed** —
   see `_meta.unresolved_kin` and `_meta.ambiguous_kin`. Every `relations` id that *is* present resolves
   (0 broken refs, verified).

5. **`sacred_animals` and `implements` are extracted from the symbol column** (524 and 375 records).
   That column mixes iconography with abstract attributes, so a "lion" there may be a throne ornament
   rather than a sacred animal. Zeus→eagle, Athena→owl, Poseidon→trident are right; treat the long tail
   with suspicion.

6. **Tradition is a 16→23 mapping.** `pantheon` (351 values) is kept verbatim beside it. `Continental`
   was mapped to `norse_germanic`; if the source meant continental Europe more broadly, that is one
   line in `PANTHEON_RULES`.

7. **The tail is deliberate.** 10 rows are modern parody/religion entries (Pastafarianism, Invisible
   Pink Unicorn, Jediism). They are `tradition: "fictional"`, not silently dropped.

## Validation

```bash
pip install jsonschema
python -c "import json,jsonschema; jsonschema.Draft202012Validator(
  json.load(open('datasets/gods/gods.schema.json'))).validate(json.load(open('datasets/gods/gods.json'))); print('valid')"
```

Checked: 0 schema errors, 2200 unique ids, **22 keys on every record**, 0 broken relation refs, consorts
symmetric, parent/child links mirrored, `_meta.record_count` matches, no dead keys at any depth,
rebuild is byte-identical.

This file is **standalone**: `python3 datasets/check.py` copies it to an empty directory and parses it
with no other file present. `_meta.how_to_parse`, `_meta.fields` and `_meta.field_spec` mean you can
write a parser from the header alone — you never need to open 3.3 MB to learn the shape.

## Queries

```bash
# a sea deity for a port city, any tradition
jq -r '.gods[] | select(.domains|index("sea")) | "\(.name)\t\(.tradition)"' gods.json | head

# who are Zeus's children?
jq -r '.gods[] | select(.name=="Zeus") | .relations.parent_of[]' gods.json | \
  xargs -I{} jq -r --arg i {} '.gods[] | select(.id==$i) | .name' gods.json

# gods dangerous to travellers, with a hearth domain
jq -r '.gods[] | select(.worldbuilding.hazard_to_travel=="high" and (.domains|index("household"))) | .name' gods.json

# the tail the enums cannot hold
jq -r '.gods[] | select(.domains==[]) | .domain_raw' gods.json | head -20
```

## Shared vocabulary

This file shares `danger.level`, `worldbuilding.hazard_to_travel` and `tradition` with
`datasets/monsters` and `datasets/animals`, and those values are defined identically in all three
`vocab.json` files. Everything else — `rank`, `gender`, `disposition`, `domains`, `abode`, `worship`,
`relations` — is specific to deities and would be dead weight anywhere else.

Regenerate the vocabulary after any rebuild:

```bash
python3 datasets/build_vocab.py    # regenerates all three vocab.json files from datasets/vocab_defs.py
python3 datasets/check.py
```

## Provenance

Source: Creators Quest, *God - 2200*, via your CSV export. Kept at `source/gods-filtered.csv` unchanged.
This conversion adds structure only. Check the source page for its own terms before redistribution.

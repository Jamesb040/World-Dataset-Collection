# Worldbuilder Animals Dataset

150 real animals — living and recently extinct — described for **worldbuilding**, not for taxonomy.
One valid JSON file, one flat record per species, a fixed 20-key order you can rely on.

```
datasets/animals/
├── animals.json         # the dataset: {_meta, animals[150]}
├── animals.schema.json  # JSON Schema draft 2020-12, enums enforced ($defs)
├── vocab.json           # every controlled value, defined, with live counts
└── README.md
```

This is the mechanical companion to the repo's scholarly `monsters_data.json` (382 mythical entities).
That file tells you what a culture *believed*; this one tells you what a culture could actually
**eat, ride, wear, trade, fear and plough with**.

## Why it is built this way

Most animal datasets are either field guides (huge, numeric, no culture) or thesaurus lists
(names only). Both are useless at a table. This one answers the four questions a worldbuilder
actually asks:

| Question | Field |
|---|---|
| What lives in my biome? | `biomes`, `regions`, `habitat_note` |
| Is it going to kill someone? | `danger.level`, `danger.to_humans`, `danger.venomous`, `worldbuilding.hazard_to_travel` |
| What does my culture get from it? | `uses` (roles) and `products` (materials) |
| What can I build a story from? | `worldbuilding.fantasy_hook`, `similar_species`, `conservation` |

Deliberately absent: lifespan, speed, gestation, litter size, citation lists. Those are field-guide
data and would double the size without helping anyone design a world.

## The record (fixed key order)

```json
{
  "id": "horse",
  "name": "Horse",
  "scientific_name": "Equus ferus caballus",
  "aliases": [],
  "taxonomy": { "class": "mammal", "order": "Perissodactyla", "family": "Equidae", "diet": "herbivore" },
  "size": { "length_cm": [220, 280], "mass_kg": [380, 700], "shoulder_cm": 152 },
  "biomes": ["temperate_grassland", "agricultural", "savanna", "montane", "desert"],
  "regions": ["Worldwide"],
  "habitat_note": "Steppe, pasture and stable; a domesticated animal with feral populations.",
  "behavior": "Herd and flight animal; strong memory and social bonds; startles easily.",
  "diet_note": "Grass, hay, grain and fodder.",
  "danger": {
    "level": "moderate",
    "to_humans": "Kicks and bites injure handlers; falls are the main killer.",
    "venomous": false,
    "disease_risk": null
  },
  "uses": ["sport", "ploughing", "transport", "messenger", "war"],
  "products": ["meat", "hide", "hair", "bone"],
  "domestication": "domesticated",
  "conservation": "least_concern",
  "extinct": false,
  "worldbuilding": {
    "mount": true, "pack_animal": true, "livestock": false, "pet": false,
    "hazard_to_travel": "moderate",
    "fantasy_hook": "The speed of news, the shock of cavalry and the value of a good stallion."
  },
  "similar_species": ["donkey", "plains_zebra", "camel"],
  "notes": "Domestication on the Eurasian steppe around 3500 BCE reshaped warfare and trade."
}
```

Rules the data keeps:

- **Every key is always present.** Missing facts are `null` or `[]`. No defensive checks needed.
- **No invented numbers.** If sources disagree wildly (`giant_squid`, `reticulated_python`) the
  size field is `null` rather than a guess. Ranges are `[typical_min, typical_max]`.
- **`uses` are roles, `products` are materials.** `uses` answers "what does it do for people"
  (`transport`, `war`, `pollination`); `products` answers "what do you take off it" (`hide`, `wool`,
  `venom`). They never overlap.
- **`danger.venomous` means injected venom only.** Poisonous-on-contact animals (poison dart frog,
  cane toad) are `false`; the mechanism is spelled out in `danger.to_humans`.
- **`similar_species` are ids.** Every entry resolves to a record in the same file (verified on build).
  That gives you a traversable ecology at zero complexity cost.

## Coverage

| Class | Records |
|---|---|
| mammal | 68 |
| bird | 26 |
| reptile | 20 |
| arthropod | 12 |
| fish | 11 |
| amphibian | 5 |
| mollusc | 4 |
| other_invertebrate | 4 |
| **total** | **150** |

Every one of the 18 biomes has at least 10 species, so any map you draw can be populated.

| Biome | n | Biome | n |
|---|---|---|---|
| coastal | 41 | semi_desert | 25 |
| temperate_grassland | 39 | desert | 25 |
| montane | 37 | alpine | 20 |
| wetland | 35 | river | 20 |
| temperate_forest | 30 | urban | 17 |
| tropical_rainforest | 29 | tundra | 16 |
| savanna | 29 | polar_ice | 14 |
| agricultural | 26 | taiga | 11 |
| tropical_seasonal_forest | 25 | mangrove | 10 |

Danger spread: 15 extreme, 33 high, 33 moderate, 45 low, 24 none.
Conservation spread: 83 least concern, 19 vulnerable, 12 endangered, 9 critically endangered,
9 near threatened, 11 not evaluated, 6 extinct, 1 data deficient.

Flags: 13 species are usable as mounts, 11 as pack animals, 22 as livestock, 4 as pets.

## Using it

```bash
# what is dangerous in a mangrove swamp?
jq -r '.animals[] | select(.biomes | index("mangrove")) | "\(.name)\t\(.danger.level)"' animals.json

# what pack animals are available in a desert?
jq -r '.animals[] | select(.biomes | index("desert")) | select(.worldbuilding.pack_animal) | .name' animals.json

# what can be eaten, and what is left after the kill?
jq -r '.animals[] | select(.uses | index("food")) | "\(.name): \(.products | join(", "))"' animals.json

# anything that injects venom and is lethal
jq -r '.animals[] | select(.danger.venomous and .danger.level == "extreme") | .name' animals.json

# recently extinct species, for ruins and empty landscapes
jq -r '.animals[] | select(.extinct) | "\(.name) — \(.regions | join(", "))"' animals.json
```

## Validation

Schema: JSON Schema draft 2020-12. `animals.json` validates clean, ids are unique, every
`similar_species` reference resolves, no self-references, all key orders identical, ranges ordered,
and `_meta.record_count` matches the array length.

This file is **standalone**. Nothing here requires the monsters or gods datasets. `_meta.fields`,
`_meta.field_spec` and `_meta.how_to_parse` describe every key, so a parser can be written from the
header alone without loading the file.

Its `uses` enum (`food`, `ploughing`, `transport`) describes what people do with the animal. The
monsters dataset's `use` enum describes something else entirely (narrative function) and is named
`monsterUse` precisely so the two are never conflated.

```bash
pip install jsonschema
python -c "import json,jsonschema; jsonschema.Draft202012Validator(
  json.load(open('animals.schema.json'))).validate(json.load(open('animals.json'))); print('valid')"
```

## Adding records

1. Pick an `id` (`snake_case`, stable forever) and add it in class order, then alphabetical by name.
2. Fill all 20 keys — `null` or `[]` where you honestly do not know.
3. Only use values that appear in `animals.schema.json` enums; `vocab.json` defines them.
4. Add at least one `similar_species` reference that already exists.
5. Bump `dataset_version` and `_meta.record_count`, then re-run the validator.

## Licence

CC BY 4.0. Cite as: *Worldbuilder Animals Dataset, World-Dataset-Collection.*
Sizes and IUCN categories follow public reference works and the IUCN Red List; wording of the
notes is original. This is worldbuilding reference material, not a substitute for a field guide.

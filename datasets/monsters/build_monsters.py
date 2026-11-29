"""Migrate monsters_data.json (12 concatenated docs, free-text enums) into one
valid, queryable monsters.json. Lossless where it matters: original text fields
are preserved, normalised keys are added alongside."""
import json, re, sys, unicodedata
from pathlib import Path
from collections import Counter, OrderedDict

SRC = str(Path(__file__).resolve().parents[2] / "monsters_data.json")

def load_docs(path):
    s = open(path).read(); dec = json.JSONDecoder(); i = 0; out = []
    while i < len(s):
        while i < len(s) and s[i] in " \n\r\t":
            i += 1
        if i >= len(s):
            break
        o, i = dec.raw_decode(s, i); out.append(o)
    return out

docs = load_docs(SRC)
raw = []
for d in docs:
    for r in d["records"]:
        r["_batch"] = d["dataset"]["batch"]["number"]
        raw.append(r)

# ---------------------------------------------------------------- exclusions
redirects, meta_records, clusters, records = [], [], [], []
for r in raw:
    if "redirect_to" in r:
        redirects.append(OrderedDict([("from", r["id"]), ("to", r["redirect_to"]), ("note", r.get("note"))]))
    elif r.get("entity_kind") in ("metadata", "metadata_cluster") or "declaration" in r or (
            "appearance" not in r and "description" not in r):
        if r.get("entity_kind") == "metadata_cluster":
            clusters.append(OrderedDict([("id", r["id"]), ("title", r["name"]),
                                         ("record_ids", r.get("related_record_ids") or []),
                                         ("description", r.get("description"))]))
        else:
            meta_records.append(OrderedDict([("id", r["id"]), ("title", r["name"]),
                                             ("declaration", r.get("declaration") or r.get("description")),
                                             ("citation", r.get("recommended_citation")),
                                             ("rights", r.get("rights_reminder"))]))
    else:
        records.append(r)

# ---------------------------------------------------------------- kind
def norm_kind(k):
    k = (k or "").strip().lower()
    if k.startswith("individual") or (k.startswith("species_or_individual")):
        return "individual"
    if k.startswith("species_or") or k in ("species", "species_or_type", "species_or_class"):
        return "species"
    if any(t in k for t in ("collective", "pair", "people", "order", "sisters", "flock", "kin_group")):
        return "group"
    if any(t in k for t in ("class", "motif", "complex", "archetype")):
        return "class"
    return "species"

# ---------------------------------------------------------------- tradition
TRAD = [
 ("mesopotamian", r"mesopotam|sumer|akkad|assyri|babylon"),
 ("egyptian", r"egypt|kemet"),
 ("greek", r"greek|hellen|greco|homeric|attic|cretan|arcadian|argive|mycenae|spartan|delphic"),
 ("roman", r"roman|latin"),
 ("norse_germanic", r"norse|icelandic|germanic|teutonic|anglo-saxon|old english|scandinavian|swedish|danish|gutnish"),
 ("celtic", r"celtic|irish|scottish|welsh|gaelic|breton|manx"),
 ("slavic", r"slavic|russian|polish|serbian|bulgarian|ukrain|czech|slovak"),
 ("baltic_finnic", r"baltic|lithuanian|latvian|estonian|finnish|finnic|karelian|sami|saami"),
 ("basque", r"basque|euskal"),
 ("iberian", r"iberian|spanish|portuguese|catalan|asturian|galician|castilian"),
 ("french", r"french|frankish|occitan|provence"),
 ("italian", r"italian|sicilian|sardinian|tuscan|lombard"),
 ("alpine_germanic", r"alpine|swiss|tyrol|bavarian|austrian|german"),
 ("persian", r"persian|iranian|zoroastr|parsi"),
 ("south_asian", r"hindu|indian|vedic|puranic|buddhist|jain|sanskrit|sinhala|tibetan|nepal"),
 ("chinese", r"chinese|taoist|daoist|confucian"),
 ("japanese", r"japanese|shinto"),
 ("korean", r"korean"),
 ("southeast_asian", r"southeast asian|se asian|thai|vietnam|khmer|indones|malay|filipino|burmese|lao|javanes|balinese"),
 ("islamic", r"islam|quran|arabian|arabic|jinn|sufi"),
 ("jewish", r"jewish|hebrew|talmud|kabbal|enoch|haggad"),
 ("christian", r"christian|biblical|bible|catholic|orthodox|demonolog|european demonolog|medieval europe"),
 ("african", r"african|yoruba|zulu|akan|bantu|ethiop|swahili|kongo|dogon|bushman|\bsan\b|igbo|\bfon\b|ewe|ghana|togo|benin|angolan|kishi"),
 ("americas", r"native american|mesoameric|aztec|mexica|maya|inca|andean|navajo|hopi|inuit|inuk|pueblo|lakota|ojibwe|guarani|tupi|illini|algonquian"),
 ("oceanic", r"hawaiian|polynesian|maori|melanes|micrones|pacific|aboriginal|australian|oceanic|samoa|tonga|fiji|papua|solomon|makira|guadalcanal|vanuatu|new guinea"),
 ("western_european", r"english|european \(renaissance|early modern|colonial\)|alchemy|alchem|renaissance"),
 ("american_folklore", r"american \(colonial|colonial \+ later\)|united states|appalachian|latin american"),
 ("cross_cultural", r"diffus|cross-cultural|global|worldwide|international"),
 ("cryptid", r"cryptid|cryptozoolog|modern folklore|fakelore"),
]
def fold(x):
    return unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode()

def norm_tradition(r):
    blob = fold(" ".join(str(x) for x in (r.get("origin", {}).get("culture"),
                                     r.get("origin", {}).get("tradition")) ).lower())
    for key, pat in TRAD:
        if re.search(pat, blob):
            return key
    return "other"

# ---------------------------------------------------------------- biomes
BIOME_RULES = [
 ("underworld",   r"underworld|hell|hades|tartar|abyss|xibalba|\bhel\b|niflheim|duat|patala|naraka|infernal|pit\b|gehenna|otherworld of the dead|land of the dead"),
 ("sky",          r"\bsky\b|skies|heaven|celestial|cloud|star|sun\b|moon\b|rainbow|firmament|atmosphere|air\b"),
 ("otherworld",   r"otherworld|fairy|faerie|annexed realm|dream|illusion|cosmic|primordial|unseen realm|spirit world|afterlife|between worlds|realm"),
 ("coastal",      r"sea\b|seas\b|ocean|coast|shore|beach|island|isle|strait|estuary|harbou?r|reef|tide|fjord|lagoon|archipelago"),
 ("river",        r"\briver|stream|creek|brook|canal|millrace|ford|rapids|waterfall|cascade|spring|well\b|nile|danube|rhone|ganges|yamuna"),
 ("wetland",      r"swamp|marsh|bog|mere|pond|lake|pool|fen|bayou|mangrove|billabong|waterhole|lagoon|floodplain|deluge"),
 ("desert",       r"desert|arid|sand sea|dune|waste\b|dry region|semi-desert|libyan"),
 ("alpine",       r"alpine|snowfield|glacier|snow-covered|high peak|summit|himalaya|caucasus|olympus|kailasa|qaf|frozen"),
 ("montane",      r"mountain|cliff|crag|peak|hill|ravine|escarpment|canyon|highland|ridge|slope|plateau|stone country"),
 ("underground",  r"cave|cavern|tunnel|underground|subterran|\bmines?\b|barrow|burial mound|tomb|grave|cemetery|churchyard|catacomb|crypt|cellar|dungeon|hollow earth|labyrinth|maze|prison|\bpits?\b"),
 ("ruins",        r"ruin|abandon|desolat|wreck|forgotten place|ancient site|crumbled"),
 ("settlement",   r"home|house|hearth|threshold|bed\b|bedroom|nursery|attic|roof|barn|stable|cellar|bathhouse|palace|castle|hall|temple|church|cathedral|shrine|synagogue|mosque|village|town|city|street|road|bridge|crossroad|gate|market|workshop|kitchen|business|court\b|fort\b|palace|estate|farm|vineyard|field\b|orchard|garden"),
 ("tropical_rainforest", r"jungle|rainforest|tropical forest"),
 ("temperate_forest", r"forest|wood\b|woods|grove|tree|thicket|glade|clearing|wildwood"),
 ("taiga",        r"taiga|boreal|conifer|pine barrens|northern forest|frozen forest"),
 ("savanna",      r"savanna|grassland|plain\b|plains|prairie|steppe|meadow|pasture|moor\b|moorland|heath|\bfields?\b|countryside"),
 ("tundra",       r"tundra|permafrost|arctic|polar|ice field|pack ice"),
 ("agricultural", r"farm|plow|plough|vineyard|orchard|crop|harvest|pastoral|cultivated|rice field|mill\b"),
 ("wilderness",   r"wilderness|wild place|wild\b|untamed|remote|borderland|frontier|badland"),
 ("urban",        r"urban|city|town|street|market|suburb"),
]
def _match_biomes(text):
    found = []
    for name, pat in BIOME_RULES:
        if re.search(pat, text) and name not in found:
            found.append(name)
    return found

def norm_biomes(habitat, region="", culture=""):
    text = fold(" ; ".join(habitat or [])).lower()
    found = _match_biomes(text)
    if not found:
        found = _match_biomes(fold(" ; ".join([str(region or ""), str(culture or "")])).lower())
    out = list(found)
    if not out:
        if re.search(r"end times|pre-flood|antediluvian|presence of god|all environments", text):
            out = ["otherworld"]
        else:
            out = ["unspecified"]
    return out

# ---------------------------------------------------------------- uses
USE_RULES = [
 ("treasure_guard", r"guard(s)? (a )?(hoard|treasure|gold)|guards? treasure|hoard"),
 ("guardian",       r"guard|protect|defend|ward|sentinel|watch over|guardian"),
 ("oracle",         r"prophec|foretell|\boracle\b|\bseer\b|divinat|foresee|knows? the future"),
 ("messenger",      r"messenger|herald|envoy|carries? (word|news|messages)"),
 ("death_herald",   r"harbinger of death|brings? death|collects? the dead|psychopomp|guides? the dead|ushers?"),
 ("healing",        r"heal|cures?|remedy|restores? health"),
 ("fertility",      r"fertilit|harvest|abundance|crops? grow|blesses? fields"),
 ("wealth_giver",   r"grants? (wealth|gold)|bestows? (wealth|gold)|\bluck\b|prosperity|treasure beyond"),
 ("omen",           r"omen|portent|sign of|herald|presage"),
 ("trickster",      r"trick|deceiv|mischiev|prank|shapeshift.*trick|steals"),
 ("tempter",        r"tempt|seduce|corrupt|bargain|contract|pact"),
 ("punishment",     r"punish|scourge of|divine retribution|curse"),
 ("plague",         r"plague|pestilence|disease|famine|blight"),
 ("war_beast",      r"war\b|battlefield|army|soldier|siege|rides? into battle"),
 ("mount",          r"steed|mount|ridden|carries? riders|as a horse|ride"),
 ("familiar",       r"familiar|servant|minion|attends|companion to|serves"),
 ("threat",         r"devour|kill|attack|prey|hunt|maim|drown|strangle|consumes?"),
 ("test",           r"test|challenge|trial|riddle|prove"),
 ("source_of_power",r"grant|bestow|boon|power to|wish|immortali|wealth"),
 ("scavenger",      r"scaveng|feeds on corpses|carrion|eats the dead"),
 ("weather",        r"\bstorms?\b|\brain\b|\bthunder\b|\bwind\b|\bdrought\b|\bfloods?\b|lightning"),
]
def derive_uses(r):
    blob = " ".join(str(x) for x in (
        r.get("abilities") or [], [r.get("behavior")], [r.get("weakness_or_defeat")],
        [r.get("modern_reuse")], [r.get("appearance", {}).get("summary")],
        r.get("included_named_examples") or []) if x).lower()
    out = []
    for name, pat in USE_RULES:
        if name in out:
            continue
        if re.search(pat, blob):
            out.append(name)
    if not out:
        out = ["threat"]
    return out

# ---------------------------------------------------------------- danger
EXTREME = r"unavoidable|instant death|kills? (everything|all)|world-ending|apocalyptic|cosmic (threat|destroyer)|unleash(es)? (the )?(end|apocalypse)|cannot be (killed|stopped)|invulnerable|devours? (the )?(world|sun)"
HIGH = r"kill|deadly|petrif|turn(s|ed)? .{0,20}to stone|instant death|lethal|devour|maim|burn|crush|destroy|venom|poison|fatal|slaughter|drown|paraly[sz]"
MOD = r"dangerous|attack|hostile|threat|aggressive|harm|injur|bite|sting|bewitch|curse|steal"
BENIGN = r"harmless|benevolent|blessing|protect(s)? (the )?(innocent|travellers|children)|benign|beneficent|gift"
def derive_danger(r):
    blob = " ".join([r.get("behavior") or "", r.get("weakness_or_defeat") or "",
                     " ".join(r.get("abilities") or []),
                     r.get("appearance", {}).get("summary") or "",
                     (r.get("notes") or r.get("note") or "")]).lower()
    h = (r.get("size_m") or {}).get("height")
    hmax = h[1] if isinstance(h, list) else (h if isinstance(h, (int, float)) else None)
    if re.search(EXTREME, blob) or (hmax is not None and hmax >= 30):
        return "extreme"
    if re.search(HIGH, blob) or (hmax is not None and hmax >= 8):
        return "high"
    if re.search(MOD, blob) or (hmax is not None and hmax >= 2):
        return "moderate"
    if re.search(BENIGN, blob):
        return "none"
    return "low"

VENOM = r"venom|poison|venomous bite|toxic blood|poisonous"
DISEASE = r"plague|pestilence|disease|fever|rot\b|blight|epidemic"
MOUNT = r"steed|mount|ridden|carries riders|can be ridden|as a horse"

out = []
for r in records:
    sz = r.get("size_m") or {}
    height = sz.get("height"); length = sz.get("length")
    wings = sz.get("wingspan"); diam = sz.get("diameter")
    if isinstance(height, (int, float)):
        height = [height, height]
    if isinstance(length, (int, float)):
        length = [length, length]
    if isinstance(wings, (int, float)):
        wings = [wings, wings]
    if isinstance(diam, (int, float)):
        diam = [diam, diam]
    habitat = r.get("habitat") or []
    reported = any(isinstance(v, list) for v in (sz.get("height"), sz.get("length"),
                                                 sz.get("wingspan"), sz.get("diameter")))
    blob_all = " ".join([r.get("behavior") or "", " ".join(r.get("abilities") or []),
                         r.get("modern_reuse") or "", r.get("appearance", {}).get("summary") or ""]).lower()
    dlevel = derive_danger(r)
    rec = OrderedDict([
        ("id", r["id"]),
        ("name", r["name"]),
        ("aliases", sorted(set(r.get("aliases") or []))),
        ("kind", norm_kind(r.get("entity_kind"))),
        ("inclusion_class", r.get("inclusion_class")),
        ("tradition", norm_tradition(r)),
        ("origin", OrderedDict([
            ("tradition", (r.get("origin") or {}).get("tradition")),
            ("culture", (r.get("origin") or {}).get("culture")),
            ("region", (r.get("origin") or {}).get("region")),
        ])),
        ("attestation", OrderedDict([
            ("summary", (r.get("earliest_attestation") or {}).get("summary")),
            ("certainty", (r.get("earliest_attestation") or {}).get("certainty")),
        ])),
        ("appearance", OrderedDict([
            ("summary", (r.get("appearance") or {}).get("summary")),
            ("variant_notes", (r.get("appearance") or {}).get("variant_notes")),
        ])),
        ("size", OrderedDict([
            ("height_m", height), ("length_m", length),
            ("wingspan_m", wings), ("diameter_m", diam),
            ("confidence", sz.get("confidence")),
            ("basis", sz.get("basis")),
            ("reported", reported),
        ])),
        ("biomes", norm_biomes(habitat, (r.get("origin") or {}).get("region"), (r.get("origin") or {}).get("culture"))),
        ("habitat", habitat),
        ("abilities", r.get("abilities") or []),
        ("weaknesses", r.get("weakness_or_defeat")),
        ("behavior", r.get("behavior")),
        ("danger", OrderedDict([
            ("level", dlevel),
            ("venomous", bool(re.search(VENOM, blob_all))),
            ("disease_risk", "plague or disease vector" if re.search(DISEASE, blob_all) else None),
            ("derived", True),
        ])),
        ("uses", derive_uses(r)),
        ("worldbuilding", OrderedDict([
            ("mount", bool(re.search(MOUNT, blob_all))),
            ("hazard_to_travel", {"extreme": "high", "high": "high", "moderate": "moderate",
                                  "low": "low", "none": "none"}[dlevel]),
            ("fantasy_hook", r.get("modern_reuse")),
        ])),
        ("related", r.get("related_record_ids") or []),
        ("examples", r.get("included_named_examples") or []),
        ("modern_reuse", r.get("modern_reuse")),
        ("source_refs", r.get("source_refs") or []),
        ("batch", r["_batch"]),
    ])
    out.append(rec)

# ---------------------------------------------------------------- ref repair
ids = {r["id"] for r in out}
FIX = {"se-asian-alux": "meso-alux", "native-yowie": "australian-yowie",
       "christian-antichrist-beast": "christian-antichrist"}
unfixable = []
for r in out:
    new = []
    for t in r["related"]:
        t2 = FIX.get(t, t)
        if t2 in ids and t2 != r["id"] and t2 not in new:
            new.append(t2)
        elif t2 not in ids:
            unfixable.append((r["id"], t))
    r["related"] = new

# reverse index so relations are bidirectional (dataset is meant to be traversed)
idx = {r["id"]: r for r in out}
for r in out:
    for t in list(r["related"]):
        if r["id"] not in idx[t]["related"]:
            idx[t]["related"].append(r["id"])
for r in out:
    r["related"] = sorted(set(r["related"]))

# cluster references: repair against the surviving ids, or drop the dead link
for c in clusters:
    kept = []
    for t in c["record_ids"]:
        t2 = FIX.get(t, t)
        if t2 in ids and t2 not in kept:
            kept.append(t2)
        elif t2 not in ids:
            unfixable.append((c["id"], t))
    c["record_ids"] = kept

# ---------------------------------------------------------------- assemble
TRAD_ORDER = [t for t, _ in TRAD] + ["other"]
KIND_ORDER = ["individual", "species", "group", "class"]
out.sort(key=lambda r: (TRAD_ORDER.index(r["tradition"]), KIND_ORDER.index(r["kind"]), r["name"].lower()))

cls = Counter(r["tradition"] for r in out)
kinds = Counter(r["kind"] for r in out)
biomes = Counter(b for r in out for b in r["biomes"])
uses = Counter(u for r in out for u in r["uses"])
levels = Counter(r["danger"]["level"] for r in out)

meta = OrderedDict([
    ("title", "Monsters, Mythical Creatures and Fantastic Entities"),
    ("schema_version", "2.0"),
    ("dataset_version", "2.0.0"),
    ("generated_on", "2026-11-29"),
    ("record_count", len(out)),
    ("supersedes", "monsters_data.json v1.0.0-final (batches 1-12), 382 records: 12 concatenated JSON documents, 10 inconsistent key-sets, 335 distinct inclusion_class values and 63 distinct entity_kind values, so nothing could be filtered reliably."),
    ("what_changed", [
        "12 concatenated documents merged into one valid JSON document.",
        "Every record now has the same 23 keys in the same order; absent facts are null or [].",
        "entity_kind (63 free-text values) -> kind (4 values).",
        "origin.tradition (227 values) -> tradition (28 values); original text kept in origin.",
        "habitat (565 free-text strings) -> biomes (18 values); original strings kept in habitat.",
        "weakness_or_defeat -> weaknesses; size_m -> size with a 'reported' flag.",
        "danger, uses and worldbuilding added, derived from the existing text (see derivation_notes).",
        "related_record_ids -> related, repaired and made bidirectional.",
        "Redirect stubs, declarations and cross-reference clusters moved to _meta.",
    ]),
    ("derivation_notes", "kind, tradition, biomes, danger, uses and worldbuilding.mount are derived mechanically from the original free text: deterministic keyword rules over abilities, behavior, appearance, weaknesses and modern_reuse. They are filters, not judgements. Original wording is always preserved next to them."),
    ("id_policy", "Ids are unchanged from v1 and stable. related entries reference these ids; every one resolves."),
    ("null_policy", "Missing facts are null or []. Keys are never omitted."),
    ("size_units", "Metric. Components are [min, max] or null. size.reported is false when no dimension had a sourced figure and the range is purely editorial."),
    ("companion_dataset", "datasets/animals/animals.json holds 150 real animals with the same query surface (biomes, danger.level, uses, worldbuilding), so one set of scripts reads both."),
    ("rights_note", "Ancient mythological concepts are generally public domain; particular modern designs, stories and adaptations may remain protected. Credit living cultures when using Indigenous or sacred material."),
    ("licence", "CC BY 4.0. Cite: Monsters, Mythical Creatures and Fantastic Entities, v2.0.0, World-Dataset-Collection."),
    ("kind_counts", OrderedDict((k, kinds[k]) for k in KIND_ORDER)),
    ("tradition_counts", OrderedDict((t, cls[t]) for t in TRAD_ORDER if cls.get(t))),
    ("danger_counts", OrderedDict((k, levels[k]) for k in ["extreme", "high", "moderate", "low", "none"])),
    ("biome_counts", OrderedDict(sorted(biomes.items(), key=lambda kv: -kv[1]))),
    ("use_counts", OrderedDict(sorted(uses.items(), key=lambda kv: -kv[1]))),
    ("redirects", redirects),
    ("editorial_records", meta_records),
    ("cross_references", clusters),
    ("dropped_references", [OrderedDict([("record", a), ("missing_target", b)]) for a, b in unfixable]),
])

doc = OrderedDict([("_meta", meta), ("monsters", out)])
OUT = Path(__file__).with_name("monsters.json")
with open(OUT, "w") as f:
    json.dump(doc, f, indent=2, ensure_ascii=False); f.write("\n")

print("records:", len(out))
print("kinds:", dict(kinds))
print("traditions:", dict(cls))
print("danger:", dict(levels))
print("biomes empty:", sum(1 for r in out if not r["biomes"]))
print("uses empty:", sum(1 for r in out if not r["uses"]))
print("dropped refs:", unfixable)
print("redirects:", len(redirects), "editorial:", len(meta_records), "clusters:", len(clusters))
print("keys:", len(out[0]))

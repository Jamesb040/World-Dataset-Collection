#!/usr/bin/env python3
"""
Build datasets/gods/gods.json from the Creators Quest "God - 2200" CSV export.

    python3 datasets/gods/build_gods.py datasets/gods/source/gods-filtered.csv

Source columns (17):
    sr_no, pantheon, culture_group, name, gender, type, domain, aliases,
    father, father_type, mother, mother_type, consort_spouse, abode,
    symbols_attributes, festivals_texts_cult, description

Design rules
------------
* The CSV is the source of truth. Nothing is invented: fields the CSV lacks are
  null/[]. Provenance is kept for every derived value (tradition, domains, rank,
  genealogy, symbols) so a wrong mapping is visible and fixable.
* Deterministic: same CSV in, byte-identical JSON out.
* Coverage is printed, not hidden: unmapped pantheons, unresolved kin, and
  anything dropped are reported so they can be corrected before shipping.
"""
import csv, json, re, sys, unicodedata
from collections import Counter, defaultdict, OrderedDict
from datetime import date
from pathlib import Path

OUT = Path(__file__).with_name("gods.json")

# --------------------------------------------------------------- helpers
def fold(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    return s.encode("ascii", "ignore").decode().lower().strip()

def slug(s):
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", fold(s))).strip("_")

def nz(v):
    """Empty/'-' become None; everything else is trimmed and kept verbatim."""
    v = (v or "").strip()
    return None if v in ("", "-") else v

COMMENTARY = re.compile(r"^\s*[-\u2013\u2014]\s*$|^\s*\(|\(.*\)\s*$")
def clean_kin(v):
    """'- (virgin)' and '- (celibate)' are notes, not parents."""
    v = (v or "").strip()
    if not v or re.fullmatch(r"[-\u2013\u2014]", v):
        return None
    if v.startswith("-") or v.startswith("\u2014"):
        v = re.sub(r"^[-\u2013\u2014]\s*", "", v)
    if COMMENTARY.match(v) and ";" not in v:
        return None
    return v.strip() or None

def split_semi(v):
    v = nz(v)
    if not v:
        return []
    return [p.strip() for p in re.split(r"\s*;\s*", v) if p.strip()]

# --------------------------------------------------------------- tradition
# culture_group is the cleanest signal (16 values); pantheon is the fallback.
CULTURE_GROUP_MAP = {
    "classical europe - hellenic": "greek",
    "classical europe - italic": "roman",
    "northern europe - norse + germanic": "norse_germanic",
    "europe - western/northern/eastern + uralic": "western_european",
    "nile valley - northeast africa": "egyptian",
    "ancient near east - fertile crescent + anatolia": "mesopotamian",
    "west asia - levant + persia + arabia + caucasus": "persian",
    "south asia - indian": "south_asian",
    "south asia + east asia - dharmic": "south_asian",
    "east asia - chinese (taoist/folk/buddhist)": "chinese",
    "east asia - japanese archipelago": "japanese",
    "asia - korea + steppe + siberia + southeast asia + archipelago": "southeast_asian",
    "africa - yoruba/akan/igbo/fon/dogon/bantu/nilotic/berber": "african",
    "americas - indigenous": "americas",
    "oceania - pacific islands + australia": "oceanic",
    "worldwide - monotheistic + vodou/santeria + gnostic + new religions": "cross_cultural",
}
PANTHEON_RULES = [
    ("fictional",       r"pastafari|discordian|subgenius|jedi|kopim|maradon|scientolog|"
                        r"ra[eë]l|happy science|invisible pink|standalone \(modern\)"),
    ("greek",           r"greek|hellenic|minoan|mycenae|orphic"),
    ("roman",           r"roman|italic|etruscan|latium"),
    ("norse_germanic",  r"norse|german|teuton|anglo|saxon|continental"),
    ("celtic",          r"celtic|irish|welsh|gaulish|brittonic|gaelic"),
    ("slavic",          r"slavic|slav|russian|polish|baltic slav"),
    ("baltic_finnic",   r"finnish|baltic|lithuan|lithuanian|latvian|estonian|sami|kalevala|uralic"),
    ("egyptian",        r"egypt|kemet|nile"),
    ("mesopotamian",    r"sumer|akkad|babylon|assyri|hittite|hurrian|elamite|mesopot|anunnaki|ugarit"),
    ("persian",         r"zoroastr|persian|iran|mazda|manichae|mithra"),
    ("south_asian",     r"hindu|vedic|jain|buddh|sikh|indian|south asia|dharmic|rigveda"),
    ("chinese",         r"chinese|taoist|daoist|shang|zhou|han"),
    ("japanese",        r"shinto|japanese|ryukyuan"),
    ("korean",          r"korean|mugyo"),
    ("southeast_asian", r"vietnam|thai|khmer|indones|malay|filipino|burmese|lao|java|bali|philipp|turkic|mongol|siberia|steppe|tengri"),
    ("islamic",         r"islam|arabian|pre-islamic|jinn|sufi"),
    ("jewish",          r"jewish|hebrew|israel|canaan|ugarit|kabbal"),
    ("christian",       r"christian|gnostic|catholic|orthodox|saint|angel|cao dai|tenrikyo|falun"),
    ("african",         r"yoruba|akan|igbo|fon\b|dogon|bantu|nilotic|berber|african|orisha|vodou|voodoo|santeria|zulu|ethiop"),
    ("americas",        r"aztec|mexica|maya|inca|andean|inuit|navajo|hopi|pueblo|olmec|toltec|tupi|guarani|mapuche|native"),
    ("oceanic",         r"hawaiian|maori|polynes|melanes|micrones|aboriginal|australian|samoan|tonga|fiji|papua|inuit"),
]
def norm_tradition(culture_group, pantheon):
    cg = fold(culture_group)
    if cg in CULTURE_GROUP_MAP:
        base = CULTURE_GROUP_MAP[cg]
        # Within a macro-group the pantheon still decides the finer family.
        p = fold(pantheon)
        for key, pat in PANTHEON_RULES:
            if re.search(pat, p):
                return key
        return base
    p = fold(pantheon)
    for key, pat in PANTHEON_RULES:
        if re.search(pat, p):
            return key
    return "other"

# --------------------------------------------------------------- domains
DOMAIN_RULES = [
    ("sky", r"\bsky\b|heaven|celestial|\bair\b|ether|firmament|upper world|rainbow"),
    ("sun", r"\bsun\b|solar|daylight|dawn|sunrise|sunset"),
    ("moon", r"\bmoon\b|lunar|moonlight"),
    ("stars", r"star|constellation|zodiac|planet|astronom"),
    ("storm", r"storm|thunder|lightning|tempest|hurricane|monsoon wind"),
    ("rain", r"\brain\b|monsoon|dew|moisture|downpour"),
    ("wind", r"\bwind\b|breeze|gale|breath|whirlwind"),
    ("fire", r"\bfire\b|flame|ember|hearth fire|sacred fire"),
    ("earth", r"\bearth\b|soil|ground|\bland\b|geolog|terra|earthquake"),
    ("sea", r"\bseas?\b|\bocean\b|tide|wave|deep sea|marine|salt water|calm water"),
    ("rivers", r"\briver\b|stream|flood|current|rapids"),
    ("freshwater", r"\blakes?\b|pond|well\b|spring water|fresh ?water|cistern"),
    ("water", r"\bwater\b|hydro|aquatic|underground water"),
    ("underworld", r"underworld|abyss|\bhell\b|infernal|land of the dead|nether|tartarus|duat|xibalba"),
    ("death", r"\bdeath\b|dying|mortuary|funer|grave|slaughter|murder"),
    ("afterlife", r"afterlife|resurrect|rebirth|reincarn|paradise|eternal life"),
    ("fate", r"\bfate\b|destiny|fortune|luck|providence|karma"),
    ("time", r"\btime\b|eternity|age\b|calendar|season cycle"),
    ("war", r"\bwar\b|battle|combat|strife|conflict|siege|warrior|violence|slaughter in battle"),
    ("victory", r"victor|triumph|conquest"),
    ("hunt", r"\bhunt\b|hunting|prey|chase|wild game"),
    ("harvest", r"harvest|grain|cereal|reap|autumn|bounty of fields|maize|\bcorn\b|\brice\b|orchards?|fruit|vintage crop"),
    ("agriculture", r"agricultur|farm|plough|crop|\bsoil fertility\b|sowing"),
    ("livestock", r"cattle|herd|livestock|shepherd|flock|goats?\b|sheep|pasture|horses?|mules?|donkeys?|cavalry"),
    ("fertility", r"fertil|fecund|conception|procreation|abundance|vegetation|\bgrowth\b|bloom"),
    ("birth", r"\bbirth\b|childbirth|midwif|newborn|pregnan"),
    ("healing", r"heal|cure|medicine|remedy|restor|physician"),
    ("plague", r"plague|pestilence|disease|sickness|famine|epidemic"),
    ("love", r"\blove\b|desire|passion|erotic|romance|attraction"),
    ("beauty", r"beaut|grace|splendour|splendor|elegance"),
    ("marriage", r"marriage|wedding|matrimon|union|couples"),
    ("wisdom", r"wisdom|prudence|counsel|insight|enlightenment"),
    ("knowledge", r"knowledge|truth|learning|science|secret|mystery"),
    ("writing", r"writ|script|scrib|record|literacy|language|hieroglyph|calligraph"),
    ("crafts", r"craft|artifact|weaving|pottery|architecture|invention|artisan|textile|glass"),
    ("metalwork", r"metal|forge|smith|iron|bronze|gold ?work|silver ?work"),
    ("trade", r"trade|commerce|merchant|market|exchange|barter|ports?\b|harbours?|keys\b|coinage"),
    ("travel", r"travel|journey|voyage|wander|pilgrim|migration|departures?|travellers?|exile"),
    ("roads", r"\broad\b|path|crossroad|gate\b|threshold|boundar|doorway"),
    ("messengers", r"messeng|herald|envoy|news|intercession"),
    ("law", r"\blaw\b|\border\b|statute|code|cosmic order|ma'?at|dharma"),
    ("justice", r"justice|righteous|vengeance|retribution|judg|punish"),
    ("oaths", r"oath|vow|contract|sworn|treaty"),
    ("kingship", r"king|sovereign|throne|rulership|empire|royal|pharaoh|emperor|imperial cult|\bstate\b"),
    ("wealth", r"wealth|riches|treasure|prosperity|plenty|gold\b|opulence"),
    ("mining", r"mining|ore|quarry|underground wealth"),
    ("music", r"music|song|lyre|hymn|melody|chant|flute|drum"),
    ("dance", r"\bdance\b|dancing|choral"),
    ("wine", r"\bwine\b|vintage|vineyard|grape|brewing|beer|mead"),
    ("intoxication", r"intoxic|drunken|ecstasy|inebriat|soma\b|haoma"),
    ("festivity", r"festiv|revelry|carnival|celebration|feast|\bjoy\b|mirth|merriment|rejoicing"),
    ("dreams", r"dream|sleep|vision|nightmare"),
    ("prophecy", r"prophec|oracle|foretell|omen|seer|divinat"),
    ("magic", r"magic|sorcer|spell|witchcraft|enchant|occult|alchemy|ritual power"),
    ("trickery", r"trick|deceit|cunning|mischief|illusion|shapeshift|prank"),
    ("thieves", r"thief|thieves|stealth|robbery|thievery"),
    ("strife", r"\bstrife\b|discord|quarrel|contention|feud"),
    ("chaos", r"chaos|discord|destruction|disorder|entropy|void|abyss|\banger\b|rage|wrath"),
    ("islands", r"\bisland|isle\b|archipelago|atoll|islet|nesoi"),
    ("seasons", r"\bseasons?\b|\bsummer\b|\bwinter\b|\bspring\b|\bautumn\b|solstice|equinox|harvest tide"),
    ("fame", r"\bfame\b|renown|glory\b|kleos|reputation|honou?r"),
    ("monstrosity", r"monster|monstrous|petrif|beast-?mother|grotesque"),
    ("protection", r"protect|guard|ward|shelter|defe[ns]|safeguard|\bpeace\b"),
    ("household", r"household|\bhome\b|hearth|family|domestic|ancestral house|motherhood|fatherhood|children|infants|cradles|brides|marriage bed"),
    ("ancestry", r"ancestor|lineage|\bclan\b|\bkin\b|descent|forebears|genealog"),
    ("thresholds", r"threshold|doorway|gatekeep|liminal|border gate"),
    ("wilderness", r"wilderness|wild\b|untamed|desolate|wasteland"),
    ("mountains", r"mountain|peak|highland|crag|summit|volcano"),
    ("volcanoes", r"volcan|lava|magma|eruption|crater"),
    ("forests", r"forest|wood\b|grove|tree|jungle|timber"),
    ("animals", r"\banimal|beast\b|creature|fauna|wildlife"),
    ("birds", r"\bbird|feather|eagle|hawk|owl|raven|crow|falcon|ibis|vulture"),
    ("serpents", r"serpent|snake|dragon|worm\b|cobra|naga"),
    ("insects", r"insect|bee\b|locust|\bant\b|scarab|butterfl|spider"),
    ("creation", r"creation|creator|maker|demiurge|cosmogony|cosmos origin|shaped the world"),
    ("destruction", r"destruction|destroyer|annihilat|razes?|devourer"),
    ("light", r"\blight\b|radiance|illuminat|brightness|dawn light"),
    ("darkness", r"darkness|shadow|\bnight\b|eclipse|blackness|dark\b"),
    ("poetry", r"poetry|poet\b|verse|saga|eloquence|rhetoric"),
    ("archery", r"arch(er|ery)|\bbow\b|arrow"),
    ("fortune", r"fortune|\bluck\b|prosperity|plenty|good harvest"),
    ("sacrifice", r"sacrific|blood offering|offering of captives|ritual kill"),
    ("truth", r"\btruth\b|honesty|veracity|sincerity"),
    ("evil", r"\bevil\b|malice|corruption|deception|the lie\b|demon"),
    ("intoxication", r"\bsoma\b|\bhaoma\b"),
]
# Parenthetical glosses are commentary, not spheres: "Guidance; Protection; Stars (...)"
GLOSS = re.compile(r"\([^)]*\)")
def norm_domains(domain_text, type_text=""):
    blob = fold(GLOSS.sub(" ", " ".join(x for x in (domain_text, type_text) if x)))
    out = []
    for name, pat in DOMAIN_RULES:
        if name not in out and re.search(pat, blob):
            out.append(name)
    return out

# --------------------------------------------------------------- rank
TYPE_RANK = [
    ("primordial",      r"primordial|cosmic|primal"),
    ("titan",           r"titan"),
    ("spirit",          r"spirit|kami|nymph|elemental|orisha|yazata|muses|demon|jinn|deva|apsara|yaksha"),
    ("personification", r"personif|abstract"),
    ("hero",            r"hero|mortal|immortal hero|saint"),
    ("demigod",         r"demigod|half-?god|demi-god"),
]
def norm_rank(type_text):
    t = fold(type_text)
    for key, pat in TYPE_RANK:
        if re.search(pat, t):
            return key
    if re.search(r"supreme|high god|king of (the )?gods", t):
        return "deity"
    return "deity"

GENDER_MAP = {"m": "masculine", "f": "feminine", "group": "group",
              "nb": "nonbinary", "n/b": "nonbinary", "": "unknown"}

# --------------------------------------------------------------- danger / disposition
DANGER_RULES = [
    ("extreme", r"destroy(er|s)? (the )?(world|cosmos)|apocalyp|world-?ending|end of days|primordial chaos|devour(s|er) (the )?(sun|world)|unstoppable"),
    ("high",    r"\bwar\b|death|destroy|destroyer|plague|pestilence|punish|wrath|smite|terror|"
                r"devour|slaughter|vengeance|monster|demon|storm|\bkill|\bslay|\bmurder|"
                r"chaos|void|abyss|darkness|judg|fury|doom|petrif|\bcurse|gorgon"),
    ("moderate", r"trick|deceiv|jealous|capricious|strife|discord|blight|famine|hunt"),
    ("none",    r"\bbenevolent|\bcompassion|\bmercy|\bheal|\bprotect|\bguardian|\bnurtur|\bkind\b"),
]
ORDER = ["none", "low", "moderate", "high", "extreme"]
def norm_danger(domain_text, type_text, desc, rank=None):
    blob = fold(GLOSS.sub(" ", " ".join(x for x in (domain_text, type_text, desc) if x)))
    level = "low"
    for name, pat in DANGER_RULES:
        if re.search(pat, blob):
            level = name
            break
    # A floor, not a guess: a primordial or a demon is not "low risk" by any
    # reading, even when its sphere is love or light.
    floor = "none"
    if re.search(r"monster|demon|titan|primordial|chaos|destroyer", fold(type_text)):
        floor = "moderate"
    if re.search(r"monster|demon|destroyer", fold(type_text)):
        floor = "high"
    if ORDER.index(floor) > ORDER.index(level):
        level = floor
    return level

DISPOSITION_RULES = [
    ("malevolent", r"\bevil\b|malevol|corrupt|deceiv|destroyer|demon|punish|plague|terror|vengeance|wrath"),
    ("benevolent", r"benevolent|compassion|mercy|heal|protect|nurtur|guardian|blessing|giver of"),
    ("capricious", r"capricious|unpredictable|jealous|fickle|trick|mischief|strife"),
]
def norm_disposition(domain_text, type_text, desc):
    blob = fold(GLOSS.sub(" ", " ".join(x for x in (domain_text, type_text, desc) if x)))
    for name, pat in DISPOSITION_RULES:
        if re.search(pat, blob):
            return name
    return "unknown"

# --------------------------------------------------------------- worldbuilding
PATRON_RULES = [
    ("sailors", r"\bsea\b|ocean|voyage|ship|tide|harbour|harbor|fisher"),
    ("fishers", r"fish|river|lake|water"),
    ("farmers", r"harvest|grain|agricultur|plough|crop|soil|fertility|\brain\b"),
    ("herders", r"cattle|herd|shepherd|livestock|flock|pasture|horse"),
    ("merchants", r"trade|commerce|market|wealth|prosperity|fortune"),
    ("craftspeople", r"craft|weav|potter|architect|invention|artisan|textile"),
    ("smiths", r"forge|smith|metal|iron|bronze"),
    ("miners", r"mining|ore|quarry|volcan"),
    ("soldiers", r"\bwar\b|battle|victory|combat|archery|warrior"),
    ("hunters", r"\bhunt\b|wilderness|forest|beast|animal"),
    ("rulers", r"king|sovereign|throne|rulership|law|justice|pharaoh|emperor"),
    ("priests", r"oracle|prophec|temple|ritual|sacrifice|magic|hymn"),
    ("scholars", r"wisdom|knowledge|writing|learning|truth|enlightenment"),
    ("healers", r"heal|medicine|cure"), ("midwives", r"\bbirth\b|childbirth|fertility"),
    ("travelers", r"travel|road|messeng|journey|pilgrim|threshold"),
    ("thieves", r"thief|stealth|trick|deceit"),
    ("performers", r"music|dance|song|poetry|festiv|wine"),
    ("athletes", r"contest|athlet|wrestl|sport"),
    ("outcasts", r"outcast|exile|stranger|underworld|death"),
]
def norm_patronage(domains):
    blob = " ".join(domains)
    return [k for k, pat in PATRON_RULES if re.search(pat, blob)]

HAZARD = {"extreme": "high", "high": "moderate", "moderate": "low", "low": "low", "none": "none"}

# --------------------------------------------------------------- symbols
ANIMAL_WORDS = ("lion","lioness","bull","cow","cattle","eagle","owl","hawk","falcon","vulture",
    "raven","crow","dove","swan","goose","ibis","snake","serpent","cobra","dragon","horse",
    "stallion","mare","wolf","dog","jackal","fox","cat","lynx","bear","boar","pig","ram","ewe",
    "goat","deer","stag","hind","antelope","gazelle","leopard","tiger","panther","elephant",
    "monkey","baboon","peacock","pheasant","rooster","hen","fish","dolphin","whale","shark",
    "turtle","tortoise","crocodile","hippopotamus","scarab","beetle","bee","ant","scorpion",
    "spider","frog","toad","mouse","rat","hare","rabbit","bat","camel","mule","donkey",
    "phoenix","griffin","sphinx","manticore","lamb","calf","seal","otter","swallow","nightingale")
IMPLEMENT_WORDS = ("spear","javelin","trident","hammer","axe","sword","dagger","knife","bow",
    "arrow","quiver","shield","staff","sceptre","scepter","rod","wand","whip","club","mace",
    "net","sickle","scythe","plough","plow","scales","mirror","lyre","harp","flute","drum",
    "horn","bell","torch","lamp","lantern","cup","chalice","goblet","bowl","vessel","key",
    "crown","diadem","anvil","tongs","distaff","loom","spindle","caduceus","thunderbolt",
    "bolt","vajra","chakra","goad","hook","noose","book","scroll","pen","stylus","tablet",
    "sail","oar","anchor","basket","cornucopia","wing","flame","goat-skin","aegis","spearhead")

def split_tokens(v):
    v = nz(v)
    if not v:
        return []
    parts = re.split(r"\s*[;,]\s*", v)
    return [p.strip() for p in parts if p.strip()]

def pick(tokens, words):
    out = []
    for t in tokens:
        low = fold(t)
        if any(re.search(r"\b" + re.escape(w) + r"\b", low) for w in words) and t not in out:
            out.append(t)
    return out

TEMPLE_PAT = re.compile(r"shrine|temple|sanctuary|precinct|altar|oracle of|ziggurat|pyramid|\bheiau\b|cathedral|monastery", re.I)
FEST_PAT   = re.compile(r"festival|games|rites|mysteries|procession|feast|celebrat|\bvesak\b|equinox|solstice|\bcult of\b", re.I)
TEXT_PAT   = re.compile(r"hymn|theogony|edda|veda|purana|upanishad|gita|sutra|bible|quran|talmud|"
                        r"book of|epic|iliad|odyssey|aeneid|popol|codex|scripture|hesiod|homer|"
                        r"ovid|plato|virgil|saga|chronicle|hieroglyph|papyrus|shiji|k?ojiki|nihon", re.I)

# --------------------------------------------------------------- genealogy
def kin_index(rows):
    """name(folded) -> list of ids, so a bare 'Gaia' in the father column resolves."""
    idx = defaultdict(list)
    for r in rows:
        idx[fold(r["_name"])].append(r["_id"])
    return idx

def resolve_kin(value, own_id, idx, own_pantheon=None):
    """One CSV kin cell -> (resolved ids, unresolved names, ambiguous names)."""
    ids, missing, ambiguous = [], [], []
    v = clean_kin(value)
    for part in split_semi(v) if v else []:
        key = fold(GLOSS.sub("", part))
        key = re.sub(r"\s*\(.*?\)\s*", " ", key).strip()
        hits = [h for h in idx.get(key, []) if h != own_id]
        if len(set(hits)) == 1:
            ids.append(hits[0])
        elif hits:
            # same name in several pantheons: take the same-pantheon match only
            same = [h for h in hits if h.startswith(own_pantheon + "_")] if own_pantheon else []
            if len(set(same)) == 1:
                ids.append(same[0])
            else:
                ambiguous.append(part)     # never guess
        else:
            missing.append(part)
    return ids, missing, ambiguous

# --------------------------------------------------------------- build
def build(csv_path, out_path=None):
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        rows_in = list(csv.DictReader(f))
    if not rows_in:
        sys.exit("empty CSV")

    # pass 1: ids
    used = set()
    for r in rows_in:
        name = nz(r.get("name")) or ""
        trad = norm_tradition(r.get("culture_group"), r.get("pantheon"))
        base = f"{trad}_{slug(name)}"
        gid, n = base, 1
        while gid in used:                      # same slug twice in one tradition
            n += 1
            gid = f"{base}_{n}"
        used.add(gid)
        r["_id"], r["_name"], r["_tradition"] = gid, name, trad
    idx = kin_index(rows_in)

    gods, unresolved, ambiguous = [], Counter(), Counter()
    for n, r in enumerate(rows_in, start=1):
        name = r["_name"]
        desc = nz(r.get("description"))
        dom_raw = nz(r.get("domain"))
        type_raw = nz(r.get("type"))
        domains = norm_domains(dom_raw, type_raw)
        cult = split_semi(r.get("festivals_texts_cult"))
        level = norm_danger(dom_raw, type_raw, desc, norm_rank(type_raw))

        ptrad = r["_id"].rsplit("_", 1)[0]
        father_ids, miss_f, amb_f = resolve_kin(r.get("father"), r["_id"], idx, ptrad)
        mother_ids, miss_m, amb_m = resolve_kin(r.get("mother"), r["_id"], idx, ptrad)
        consort_ids, miss_c, amb_c = resolve_kin(r.get("consort_spouse"), r["_id"], idx, ptrad)
        for m in miss_f: unresolved[f"father: {m}"] += 1
        for m in miss_m: unresolved[f"mother: {m}"] += 1
        for m in miss_c: unresolved[f"consort: {m}"] += 1
        for m in amb_f + amb_m + amb_c: ambiguous[f"{m}"] += 1

        gods.append(OrderedDict([
            ("id", r["_id"]),
            ("name", name),
            ("aliases", split_semi(r.get("aliases"))),
            ("tradition", r["_tradition"]),
            ("pantheon", nz(r.get("pantheon"))),
            ("culture_group", nz(r.get("culture_group"))),
            ("rank", norm_rank(type_raw)),
            ("type", type_raw),
            ("gender", GENDER_MAP.get(fold(r.get("gender")), "unknown")),
            ("disposition", norm_disposition(dom_raw, type_raw, desc)),
            ("domains", domains),
            ("domain_raw", dom_raw),
            ("abode", nz(r.get("abode"))),
            ("symbols", split_tokens(r.get("symbols_attributes"))),
            ("sacred_animals", pick(split_tokens(r.get("symbols_attributes")), ANIMAL_WORDS)),
            ("implements", pick(split_tokens(r.get("symbols_attributes")), IMPLEMENT_WORDS)),
            ("description", desc),
            ("worship", OrderedDict([
                ("temples", [t for t in cult if TEMPLE_PAT.search(t)]),
                ("festivals", [t for t in cult if FEST_PAT.search(t)]),
                ("texts", [t for t in cult if TEXT_PAT.search(t)]),
                ("cult_raw", list(cult)),
            ])),
            ("relations", OrderedDict([
                ("consort_of", consort_ids),
                ("parent_of", []),                 # filled by back-reference below
                ("child_of", sorted(set(father_ids + mother_ids))),
                ("sibling_of", []),
                ("parent_types", OrderedDict([
                    ("father", nz(r.get("father_type"))),
                    ("mother", nz(r.get("mother_type"))),
                ])),
            ])),
            ("danger", OrderedDict([("level", level), ("derived", True)])),
            ("worldbuilding", OrderedDict([
                ("patronage", norm_patronage(domains)),
                ("hazard_to_travel", HAZARD[level]),
            ])),
            ("sr_no", int(r["sr_no"]) if str(r.get("sr_no", "")).strip().isdigit() else n),
        ]))

    # --- genealogy: derive children and siblings from the parent links, so a
    #     record is traversable in both directions (the source only goes up).
    by_id = {g["id"]: g for g in gods}
    for g in gods:
        for parent in g["relations"]["child_of"]:
            by_id[parent]["relations"]["parent_of"].append(g["id"])
    for g in gods:
        sibs = set()
        for parent in g["relations"]["child_of"]:
            sibs.update(by_id[parent]["relations"]["parent_of"])
        sibs.discard(g["id"])
        g["relations"]["sibling_of"] = sorted(sibs)
    for g in gods:
        for k in ("consort_of", "parent_of", "child_of", "sibling_of"):
            g["relations"][k] = sorted(set(g["relations"][k]))
        # consorts are symmetric
        for c in g["relations"]["consort_of"]:
            if g["id"] not in by_id[c]["relations"]["consort_of"]:
                by_id[c]["relations"]["consort_of"] = sorted(
                    set(by_id[c]["relations"]["consort_of"]) | {g["id"]})

    # sort: tradition, then rank, then name
    RANK_ORDER = ["primordial", "titan", "deity", "demigod", "hero", "personification", "spirit", "demon", "unknown"]
    TRAD_ORDER = list(dict.fromkeys(list(CULTURE_GROUP_MAP.values()) +
                                    [k for k, _ in PANTHEON_RULES] + ["other"]))
    gods.sort(key=lambda g: (TRAD_ORDER.index(g["tradition"]) if g["tradition"] in TRAD_ORDER else 99,
                             RANK_ORDER.index(g["rank"]), g["name"].lower()))

    trads = Counter(g["tradition"] for g in gods)
    doms = Counter(d for g in gods for d in g["domains"])
    levels = Counter(g["danger"]["level"] for g in gods)
    ranks = Counter(g["rank"] for g in gods)

    linked = sum(1 for g in gods if g["relations"]["child_of"])
    kids = sum(1 for g in gods if g["relations"]["parent_of"])
    doc = OrderedDict([
        ("_meta", OrderedDict([
            ("title", "Worldbuilder Pantheon Dataset"),
            ("schema_version", "1.0"),
            ("dataset_version", "1.0.0"),
            ("generated_on", date.today().isoformat()),
            ("record_count", len(gods)),
            ("source", OrderedDict([
                ("title", "Creators Quest - God 2200 (filtered CSV export)"),
                ("url", "https://creators-quest.blogspot.com/p/god-2200.html"),
                ("file", Path(csv_path).name),
                ("columns", ["sr_no", "pantheon", "culture_group", "name", "gender", "type",
                             "domain", "aliases", "father", "father_type", "mother",
                             "mother_type", "consort_spouse", "abode", "symbols_attributes",
                             "festivals_texts_cult", "description"]),
                ("retrieved_on", None),
                ("retrieval_method", "supplied by the user"),
            ])),
            ("id_policy", "id is <tradition>_<slug(name)>, unique across the file. sr_no is kept verbatim for auditing back to the CSV row."),
            ("null_policy", "Fields absent from the CSV are null or []. '-' in the source is treated as null."),
            ("ingest_notes", "Only tradition, domains, rank, gender, disposition, danger, patronage and the derived kin links are computed. Everything else is verbatim from the CSV. danger.derived is true on every record."),
            ("genealogy_notes", "child_of, consort_of, sibling_of and parent_of are resolved against names in this file. A kin name that matches no record, or matches more than one, is left unresolved and listed in meta.unresolved_kin rather than guessed."),
            ("coverage_notes", f"{linked} gods have resolved parents; {kids} have resolved children; {sum(unresolved.values())} kin references could not be resolved."),
            ("licence", "Source compilation by Creators Quest. This conversion adds structure only; check the source page for its own terms before redistribution."),
            ("tradition_counts", OrderedDict(sorted(trads.items(), key=lambda kv: -kv[1]))),
            ("rank_counts", OrderedDict(sorted(ranks.items(), key=lambda kv: -kv[1]))),
            ("danger_counts", OrderedDict(sorted(levels.items(), key=lambda kv: -kv[1]))),
            ("domain_counts", OrderedDict(sorted(doms.items(), key=lambda kv: -kv[1]))),
            ("unresolved_kin", OrderedDict(unresolved.most_common(60))),
            ("ambiguous_kin", OrderedDict(ambiguous.most_common(60))),
        ])),
        ("gods", gods),
    ])

    out_path = Path(out_path) if out_path else OUT
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"wrote {out_path}")
    print(f"  rows       : {len(rows_in)}  ->  records: {len(gods)}")
    print(f"  traditions : {dict(trads)}")
    print(f"  ranks      : {dict(ranks)}")
    print(f"  genealogy  : {linked} with parents, {kids} with children, "
          f"{sum(unresolved.values())} unresolved refs")
    print(f"  no domains : {[g['name'] for g in gods if not g['domains']][:8]}")
    if unresolved:
        print("  UNRESOLVED kin (top 6):")
        for k, v in unresolved.most_common(6):
            print(f"    {v:4d}  {k}")
    if ambiguous:
        print(f"  AMBIGUOUS kin (needs disambiguation): {sum(ambiguous.values())}")
    print(f"  domainless : {sum(1 for g in gods if not g['domains'])} "
          f"(raw sphere kept in domain_raw)")

def _refresh_spec():
    """Keep _meta.field_spec in step with the data. Best-effort: never fail a build over docs."""
    try:
        import subprocess, sys
        here = Path(__file__).parent.parent
        subprocess.run([sys.executable, str(here / "build_manifest.py")], check=True,
                       stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, str(here / "embed_spec.py")], check=True,
                       stdout=subprocess.DEVNULL)
    except Exception as e:
        print(f"  note: field_spec not refreshed ({e})")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    _refresh_spec()

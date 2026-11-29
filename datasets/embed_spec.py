import json
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).parent
M = json.load(open(ROOT/"manifest.json"))["datasets"]
# requires build_manifest.py to have run first

for name,(file,key) in {"animals":("animals.json","animals"),
                        "monsters":("monsters.json","monsters"),
                        "gods":("gods.json","gods")}.items():
    p = ROOT/name/file
    D = json.load(open(p), object_pairs_hook=OrderedDict)
    ent = M[name]
    meta = D["_meta"]
    # insert the self-describing block right after record_count
    new = OrderedDict()
    for k,v in meta.items():
        new[k]=v
        if k=="record_count":
            new["field_count"]=len(ent["fields"])
            new["fields"]=[f for f in ent["fields"]]
            new["field_spec"]=ent["fields"]
            new["vocabulary"]=ent["enums"]
            new["how_to_parse"]=(
                "This file is standalone: {root} -> {arr}[n] -> the fields below. Every record has all "
                "{n} keys in the same order; missing facts are null or []. Enums are listed in "
                "vocabulary and defined in vocab.json. Ids are unique within this file; any field "
                "named related/similar_species/relations holds ids from this same file.".format(
                    root="`_meta` + `"+key+"`", arr=key, n=len(ent["fields"])))
    D["_meta"]=new
    json.dump(D, open(p,"w"), indent=2, ensure_ascii=False)
    open(p,"a").write("\n")
    print(f"{name}: _meta gained field_count/fields/field_spec/vocabulary/how_to_parse ({len(ent['fields'])} fields)")

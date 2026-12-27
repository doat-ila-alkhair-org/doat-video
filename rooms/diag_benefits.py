"""فلتر الفوائد على عدة دروس عامة (بلا Gemini): واش يبقى وواش يتروك ولماذا. قراءة فقط من الصفحات العامة.
python3 rooms/diag_benefits.py OUT [n_lessons]"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SITE, get
from passage import benefit_ok
out = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 10; os.makedirs(out, exist_ok=True)
ids = []
def harvest(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ("id", "contentId") and isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_-]{16,30}", v): ids.append(v)
            harvest(v)
    elif isinstance(x, list):
        for v in x: harvest(v)
tried = []
for path in ("/api/contents", "/api/contents?visibility=public", "/api/public/contents", "/api/lessons"):
    try: harvest(get(SITE + path, timeout=60)); tried.append([path, "ok", len(ids)])
    except Exception as e: tried.append([path, str(e)[:80]])
IDRE = re.compile(r"(?:contents?|lessons?|durus|dars)[/=\"':]+([A-Za-z0-9_-]{16,30})")
for path in ("/", "/lessons", "/contents", "/durus"):
    try: html = get(SITE + path, binary=True, timeout=60).decode("utf8", "ignore"); n0 = len(ids); ids += IDRE.findall(html); tried.append([path, "ok", len(ids) - n0])
    except Exception as e: tried.append([path, str(e)[:80]])
R = {"tried": tried, "found_ids": len(set(ids)), "lessons": []}
seen = set()
for cid in ids:
    if cid in seen: continue
    seen.add(cid)
    try: m = get(f"{SITE}/api/contents/{cid}/material", timeout=90)
    except Exception as e: R["lessons"].append({"id": cid, "error": str(e)[:60]}); continue
    c, mat = m.get("content", {}), m.get("material", {})
    if c.get("visibility") != "public" or c.get("kind") == "council": R["lessons"].append({"id": cid, "skipped": "not public lesson"}); continue
    bs = [{"text": b.get("text", ""), "ok": benefit_ok(b.get("text", ""))[0], "why": benefit_ok(b.get("text", ""))[1], "timed": b.get("startMs") is not None} for b in mat.get("benefit", [])]
    R["lessons"].append({"id": cid, "title": c.get("title", ""), "segments": len(mat.get("segment", [])), "benefits": bs})
    if sum(1 for x in R["lessons"] if "benefits" in x) >= N: break
json.dump(R, open(os.path.join(out, "benefits.json"), "w"), ensure_ascii=False, indent=1)
for l in R["lessons"]:
    if "benefits" in l: print(l["title"][:50], "| kept", sum(b["ok"] for b in l["benefits"]), "dropped", sum(not b["ok"] for b in l["benefits"]))
print("found", R["found_ids"], tried)

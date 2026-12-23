"""اختيار درس عام جديد آليًا (للتجربة وللخدمة): يقرأ الصفحات العامة للموقع (قراءة فقط، GET)، ويختار درسًا عامًا في المسجد
فيه تفريغ بتوقيت وفوائد، ولم يُصنع منه فيديو قريبًا (state/ideas.json). لا يكتب شيئًا في الموقع.
python3 rooms/discover.py <work>   → يطبع حتى 3 دروس مرشحة (سطر لكل واحد)، ويكتب work/discover.json (ما جُرّب وما اختير)"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SITE, get

work = sys.argv[1]; os.makedirs(work, exist_ok=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ideas = json.load(open(os.path.join(ROOT, "state", "ideas.json"))) if os.path.exists(os.path.join(ROOT, "state", "ideas.json")) else []
recent = {i.get("contentId") for i in ideas[-20:]}
tried, ids = [], []
IDRE = re.compile(r"(?:contents?|lessons?|durus|dars)[/=\"':]+([A-Za-z0-9_-]{16,30})")


def harvest(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ("id", "contentId") and isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_-]{16,30}", v): ids.append(v)
            harvest(v)
    elif isinstance(x, list):
        for v in x: harvest(v)


for path in ("/api/contents", "/api/contents?visibility=public", "/api/public/contents", "/api/lessons"):
    try: harvest(get(SITE + path, timeout=60)); tried.append([path, "ok", len(ids)])
    except Exception as e: tried.append([path, str(e)[:80]])
for path in ("/", "/lessons", "/contents", "/durus"):
    try:
        html = get(SITE + path, binary=True, timeout=60).decode("utf8", "ignore"); n0 = len(ids)
        ids += IDRE.findall(html); tried.append([path, "ok", len(ids) - n0])
    except Exception as e: tried.append([path, str(e)[:80]])
seen, picks, later = set(), [], []
for cid in ids:
    if cid in seen or cid in recent: continue
    seen.add(cid)
    if len(seen) > 40: break
    try: m = get(f"{SITE}/api/contents/{cid}/material", timeout=90)
    except Exception as e: tried.append([cid, str(e)[:60]]); continue
    c, mat = m.get("content", {}), m.get("material", {})
    nb = len([b for b in mat.get("benefit", []) if b.get("startMs") is not None]); ns = len(mat.get("segment", []))
    tried.append([cid, c.get("visibility"), c.get("kind"), ns, nb])
    seerah = re.search(r"السيرة|السيره|غزوة|غزوه|الصحابة|الصحابه|سيرة", c.get("title", ""))   # دروس السيرة تحكي عن النبي ﷺ والصحابة: آخر خيار
    if c.get("visibility") == "public" and c.get("kind") != "council" and ns > 50 and nb >= 3 and seerah:
        if os.environ.get("DOAT_SKIP_SEERAH", "1") != "1": later.append(cid)
        continue
    if c.get("visibility") == "public" and c.get("kind") != "council" and ns > 50 and nb >= 3:
        picks.append(cid)
        if len(picks) >= 3: break
picks = (picks + later)[:3]
json.dump({"tried": tried, "picks": picks, "found": len(seen)}, open(os.path.join(work, "discover.json"), "w"), ensure_ascii=False, indent=1)
if not picks: sys.exit("لم نجد درسًا عامًا جديدًا")
print("\n".join(picks))

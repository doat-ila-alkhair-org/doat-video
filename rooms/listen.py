"""غرفة ١ — الاستماع: تفريغ الدرس من صفحته العامة في الموقع (نص الشيخ بتوقيت كل مقطع، والفوائد).
توقيت كل كلمة يأتي لاحقًا في غرفة السيناريو، على الجمل المختارة فقط (أسرع وأوفر).
يرفض كل ما ليس درسًا عامًا في المسجد.
python3 rooms/listen.py <contentId> <itemId|auto> work   → work/lesson.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ID, SITE, get

cid, item, work = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(work, exist_ok=True)
if not ID.match(cid) or not (item == "auto" or ID.match(item)): sys.exit("معرّف غير صالح")

m = get(f"{SITE}/api/contents/{cid}/material")
c = m["content"]
if c.get("visibility") != "public" or c.get("kind") == "council":
    sys.exit("هذا ليس درسًا عامًا في المسجد: لا فيديو")
mat = m.get("material", {})
segs = []
for s in sorted(mat.get("segment", []), key=lambda x: x.get("startMs") or 0):
    if s.get("startMs") is None or s.get("endMs") is None: continue
    t = " ".join(str(s.get("text", "")).split())
    if t: segs.append({"i": len(segs), "s": int(s["startMs"]), "e": int(s["endMs"]), "text": t})
bens = [{"id": b["id"], "text": b.get("text", ""), "s": b.get("startMs"), "e": b.get("endMs")}
        for b in mat.get("benefit", []) if b.get("id")]
if not segs: sys.exit("لا تفريغ بتوقيت لهذا الدرس")
if item != "auto" and not any(b["id"] == item for b in bens): sys.exit("الفائدة غير موجودة")
lesson = {"contentId": cid, "itemId": item, "title": c.get("title", ""), "sheikh": c.get("sheikhName") or os.environ.get("DOAT_SHEIKH") or json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"))).get("brand", {}).get("default_sheikh", ""),
          "segments": segs, "benefits": bens}
json.dump(lesson, open(os.path.join(work, "lesson.json"), "w"), ensure_ascii=False, indent=1)
print("الاستماع:", len(segs), "مقطع،", len(bens), "فائدة،", round((segs[-1]["e"] - segs[0]["s"]) / 60000, 1), "دقيقة")

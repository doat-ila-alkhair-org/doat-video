"""يجمع نتيجة مقارنة الكتّاب في جدول واحد: نجح المدقق؟ كم محاولة، الأخطاء في كل محاولة، النداءات، الرموز، الوقت، الفكرة، عدد الصور المختلفة،
وفهم الدارجة (كل عبارة بالفصحى وبالإنجليزية جنبًا إلى جنب، ليراجعها إنسان)."""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from meanings import GROUP
work, out = sys.argv[1], sys.argv[2]
rows, gloss = [], {}
for f in sorted(glob.glob(os.path.join(work, "sb_*.json"))):
    name = os.path.basename(f)[3:-5]; failed = name.endswith("_failed")
    key = name[:-7] if failed else name
    d = json.load(open(f)); sb = d.get("best") if failed else d
    wr = d if failed else d.get("writer", {})
    u = [json.loads(l) for l in open(os.path.join(work, f"usage_{key}.jsonl")) if l.strip()] if os.path.exists(os.path.join(work, f"usage_{key}.jsonl")) else []
    beats = (sb or {}).get("beats", [])
    rows.append({"writer": key, "passed": not failed, "tries": wr.get("calls"), "errors_per_try": wr.get("per_try"), "last_errors": wr.get("errors", [])[:6],
                 "calls_ok": sum(1 for x in u if x.get("ok")), "calls_429": sum(1 for x in u if x.get("code") == 429),
                 "tokens": sum(x.get("tokens", 0) for x in u), "sec": wr.get("sec"), "idea": (sb or {}).get("idea"),
                 "cast": (sb or {}).get("cast"), "distraction": (sb or {}).get("distraction"), "beats": len(beats),
                 "pictures": len({GROUP.get(b.get("meaning")) for b in beats if b.get("meaning") in GROUP}),
                 "meanings": [b.get("meaning") for b in beats], "shows": [b.get("at", "") + " → " + b.get("meaning", "") + ": " + b.get("shows", "")[:120] for b in beats]})
    gp = os.path.join(work, f"gloss_{key}.json")
    gloss[key] = json.load(open(gp)).get("gloss", []) if os.path.exists(gp) else (sb or {}).get("gloss", [])
    rows[-1]["repairs"] = wr.get("repairs"); rows[-1]["passed_by_repair"] = wr.get("passed_by_repair")
json.dump({"rows": rows, "gloss": gloss}, open(os.path.join(out, "compare.json"), "w"), ensure_ascii=False, indent=1)
md = ["# مقارنة كتّاب السيناريو على نفس المقطع", ""]
for r in rows:
    md += [f"## {r['writer']}", f"- المدقق: {'نجح' if r['passed'] else 'فشل'}{' (بعد إصلاح)' if r.get('passed_by_repair') else ''} | محاولات: {r['tries']} | منها إصلاح: {r.get('repairs')} | أخطاء كل محاولة: {r['errors_per_try']}",
           f"- نداءات ناجحة: {r['calls_ok']} | 429: {r['calls_429']} | رموز: {r['tokens']} | ثواني: {r['sec']}",
           f"- الفكرة: {r['idea']} | الأشخاص: {r['cast']} | الجذب: {r['distraction']} | صور مختلفة: {r['pictures']}"]
    md += ["- " + x for x in r["shows"]]
    if r["last_errors"]: md += ["- آخر الأخطاء: " + " / ".join(r["last_errors"])]
    md.append("")
md += ["## فهم الدارجة (عبارة بعبارة)", ""]
for k, g in gloss.items():
    md.append(f"### {k}")
    md += [f"- {x.get('phrase', '')} ← {x.get('msa', '')} ← {x.get('meaning_en', '')}" for x in g[:30]]
    md.append("")
open(os.path.join(out, "compare.md"), "w").write("\n".join(md)); print("\n".join(md[:60]))

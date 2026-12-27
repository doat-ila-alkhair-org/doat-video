"""تشخيص التوقيت (بلا Gemini): هل كلام الشيخ في الصوت في نفس الوقت اللي يقولو التفريغ؟
python3 rooms/diag_timing.py WORK OUT "124-128" "124,125,126,127"   (WORK فيه lesson.json)
- لكل مقطع: Whisper على نافذة واسعة (±90 ث)، نلقاو وين الكلام بالضبط، ونقيسو الفرق (offset).
- منحنى الانزياح على طول الدرس: نفس القياس في 8 نقاط.
- وكل مقطع/مجموعة: نسبة الكلمات المسموعة في النافذة العادية (±1.5 ث) كيما يديرها السيناريو، وبعد تصحيح الفرق."""
import json, os, sys, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PART, align, cut_clean, norm, part_audio, sim, whisper_words

work, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
L = json.load(open(os.path.join(work, "lesson.json"))); S = L["segments"]; cid = L["contentId"]
R = {"contentId": cid, "title": L["title"], "probes": [], "groups": []}


def asr_window(a_ms, b_ms, tag):
    part = a_ms // PART + 1; mp3 = part_audio(cid, part, work)
    w = os.path.join(out, f"w_{tag}.wav"); w0 = max(0, a_ms - (part - 1) * PART); cut_clean(mp3, w0, b_ms - (part - 1) * PART, w)
    return [{**x, "t": x["t"] + w0 + (part - 1) * PART, "e": x["e"] + w0 + (part - 1) * PART} for x in whisper_words(w)]


def heard(words, asr, exp_t):
    """كم كلمة من النص نلقاوها في التفريغ الآلي قريبة من وقتها (كيما script.py)، وأحسن تطابق مع الوقت الحقيقي."""
    al, n = align(words, asr)
    return al, n


def offset_of(ids, pad=90000):
    a, b = S[ids[0]]["s"], S[ids[-1]]["e"]
    asr = asr_window(max(0, a - pad), b + pad, f"{ids[0]}_{ids[-1]}_wide")
    words = " ".join(S[i]["text"] for i in ids).split()
    al, n = align(words, asr)
    # الفرق: وقت الكلمة في الصوت − الوقت المتوقع من التفريغ (نوزّع كلمات كل مقطع على مدته)
    exp = []
    for i in ids:
        ws = S[i]["text"].split(); d = (S[i]["e"] - S[i]["s"]) / max(1, len(ws))
        exp += [S[i]["s"] + d * k for k in range(len(ws))]
    offs = [x["t"] - e for x, e in zip(al, exp) if x.get("t") is not None]
    return {"ids": [ids[0], ids[-1]], "words": len(words), "matched_wide": n, "offset_ms_median": round(statistics.median(offs)) if offs else None,
            "asr_text_sample": " ".join(x["w"] for x in asr if a - 3000 <= x["t"] <= a + 12000)[:300], "site_text_sample": " ".join(words[:25])}


def narrow_heard(ids, shift=0):
    a, b = S[ids[0]]["s"] + shift, S[ids[-1]]["e"] + shift
    asr = asr_window(max(0, a - 1500), b + 1500, f"{ids[0]}_{ids[-1]}_n{shift}")
    words = " ".join(S[i]["text"] for i in ids).split()
    al, _ = align(words, asr)
    h = sum(1 for x in al if any(sim(norm(x["w"]), norm(y["w"])) >= .6 and abs(y["t"] - x["t"]) < 700 for y in asr))
    return {"ids": [ids[0], ids[-1]], "shift_ms": shift, "heard": h, "of": len(words)}


def parse(g):
    if "-" in g: a, b = map(int, g.split("-")); return list(range(a, b + 1))
    return [int(x) for x in g.split(",")]


n = len(S)
for k in range(0 if os.environ.get("NO_PROBES") else 8):                     # منحنى الانزياح على طول الدرس
    i = min(n - 2, int((k + .5) * n / 8)); R["probes"].append(offset_of([i, i + 1], pad=60000)); print("probe", R["probes"][-1]["ids"], R["probes"][-1]["offset_ms_median"], flush=True)
for g in sys.argv[3:]:
    for part in ([parse(g)] if "-" in g else [[x] for x in parse(g)]):
        o = offset_of(part); r0 = narrow_heard(part); sh = o["offset_ms_median"] or 0
        r1 = narrow_heard(part, sh) if abs(sh) > 700 else r0
        R["groups"].append({"wide": o, "as_script": r0, "shifted": r1}); print("group", part[0], part[-1], "offset", sh, "matched in wide window", o["matched_wide"], "/", o["words"], "| heard as script", r0["heard"], "/", r0["of"], "→ shifted", r1["heard"], flush=True)
        print("   site:", o["site_text_sample"][:200], flush=True); print("   asr :", o["asr_text_sample"][:300], flush=True)
json.dump(R, open(os.path.join(out, "timing.json"), "w"), ensure_ascii=False, indent=1)

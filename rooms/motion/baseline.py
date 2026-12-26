"""البوابة الثانية (قاعدة سامي 23 ديسمبر): «الفيديو اللي يتنشر غدوة لازم يكون خير من اللي قبلو».
آخر فيديو مقبول محفوظ في state/baseline/ (لقطات + نصه + معانيه). الفيديو الجديد يتقارن معاه جنب لجنب عند نموذج يشوف الصور:
هل الصورة تقول ما يُقال، تنوّع المشاهد، الحركة، القصة. النموذج يشوفهم بالترتيبين ونأخذ المعدل. يتنشر غير إذا المجموع أعلى من المرجع والمعنى على الأقل قدّو؛ وإلا ما يتنشرش حتى لو نجح في الحكم 7+.
python3 rooms/motion/baseline.py compare WORK OUT      → OUT/baseline_compare.json (better: true/false/null)
python3 rooms/motion/baseline.py promote WORK VIDEO    → الفيديو يولّي هو المرجع (عند النشر)
python3 rooms/motion/baseline.py methods               → يطبع المعاني اللي استعملها آخر فيديو (للتنويع)"""
import base64, glob, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
BASE = os.path.join(ROOT, os.environ.get("BASELINE_DIR") or os.path.join("state", "baseline")); NF = 8      # BASELINE_DIR: مقارنة إضافية مع فيديو آخر (للتجربة فقط)
BC_FILE = os.environ.get("BC_FILE", "baseline_compare.json")


def load():
    p = os.path.join(BASE, "baseline.json")
    return json.load(open(p)) if os.path.exists(p) else None


def frames_of(video, outdir, n=NF):
    os.makedirs(outdir, exist_ok=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip())
    fs = []
    for k in range(n):
        f = os.path.join(outdir, f"f{k}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{(dur - .3) * (k + .5) / n:.2f}", "-i", video, "-frames:v", "1", "-vf", "scale=-2:640", "-q:v", "5", f], check=True)
        fs.append(f)
    return fs, dur


def promote(work, video):
    sb = json.load(open(os.path.join(work, "storyboard.json"))); st = json.load(open(os.path.join(work, "story.json")))
    sc = json.load(open(os.path.join(work, "scenario.json"))) if os.path.exists(os.path.join(work, "scenario.json")) else {}
    for f in glob.glob(os.path.join(BASE, "frames", "*.jpg")): os.remove(f)
    fs, dur = frames_of(video, os.path.join(BASE, "frames"))
    beats = sb.get("beats", [])
    rec = {"contentId": st.get("contentId"), "itemId": st.get("itemId"), "lesson": st.get("lesson"), "text": st.get("benefit", ""),
           "meaning": sc.get("meaning", ""), "idea": sb.get("idea", ""), "opening": beats[0]["meaning"] if beats else "",
           "meanings": [b["meaning"] for b in beats], "duration": round(dur, 1), "frames": [os.path.relpath(f, ROOT) for f in fs],
           "since": time.strftime("%Y-%m-%d")}
    json.dump(rec, open(os.path.join(BASE, "baseline.json"), "w"), ensure_ascii=False, indent=1)
    H = os.path.join(BASE, "history.json"); h = json.load(open(H)) if os.path.exists(H) else []
    h.append({k: rec[k] for k in ("contentId", "itemId", "opening", "meanings", "since")}); json.dump(h[-12:], open(H, "w"), ensure_ascii=False, indent=1)
    print("المرجع الجديد:", rec["lesson"], rec["opening"])


def _img(p):
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(p, "rb").read()).decode()}}


def compare(work, out):
    b = load(); res = {"better": None}
    if not b: res["reason"] = "no baseline yet"; json.dump(res, open(os.path.join(out, BC_FILE), "w")); print("لا مرجع: البوابة الثانية مفتوحة"); return res
    key = os.environ.get("GEMINI_API_KEY")
    video = os.path.join(out, "video.mp4")
    if not key or not os.path.exists(video):
        res["reason"] = "no key or no video"; json.dump(res, open(os.path.join(out, BC_FILE), "w")); return res
    st = json.load(open(os.path.join(work, "story.json")))
    sc = json.load(open(os.path.join(work, "scenario.json"))) if os.path.exists(os.path.join(work, "scenario.json")) else {}
    nf, _ = frames_of(video, os.path.join(out, "bcmp"))
    bf = [os.path.join(ROOT, f) for f in b["frames"]]
    K = ("meaning", "variety", "motion", "story")
    def ask_text(lx, ly):
        return ("You compare two short vertical videos for the same channel, frame by frame. Each has a speaker's words (in the captions) and pictures drawn in code: "
                "faceless figures of light, symbols, everyday scenes. Rate each video 0-10 on four things: "
                "meaning (does each picture show what the words at that moment say? the most important), variety (how many clearly different pictures and scenes), "
                "motion (camera and movement keep the eye, inferred from how frames change), story (one clear story from start to end). "
                "Judge each on its own lesson; do not prefer a topic, and do not prefer a video for coming first or second. Also say if the two tell their stories the same way (same opening, same images). "
                f'X lesson: "{lx}". Y lesson: "{ly}". '
                'Return JSON: {"x": {"meaning": 0, "variety": 0, "motion": 0, "story": 0}, "y": {"meaning": 0, "variety": 0, "motion": 0, "story": 0}, '
                '"same_way": false, "why": "two sentences"}')
    la = b.get("meaning") or b.get("text", "")[:300]; lb = sc.get("meaning") or st.get("benefit", "")[:300]
    from llm import _gemini_models, _json_from, _post
    n = [0]
    def ask(fx, fy, lx, ly):
        parts = [{"text": ask_text(lx, ly)}, {"text": f"Video X, {len(fx)} frames in order:"}] + [_img(f) for f in fx] + [{"text": f"Video Y, {len(fy)} frames in order:"}] + [_img(f) for f in fy]
        for rnd in range(2):
            ms = _gemini_models(key) + ["gemini-flash-lite-latest", "gemini-flash-latest"]
            for model in [m for m in ms if "lite" in m] + [m for m in ms if "lite" not in m]:
                if n[0] >= 4: return None                       # سقف: 2 طلبات عادةً، 4 على الأكثر
                n[0] += 1
                try:
                    body, _ = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                    {"contents": [{"role": "user", "parts": parts}], "generationConfig": {"temperature": .2, "responseMimeType": "application/json"}},
                                    {"x-goog-api-key": key}, timeout=200)
                    d = json.loads(body); r_ = _json_from("".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought"))); r_["by"] = model; return r_
                except Exception as e: print("مقارنة:", model, str(e)[:120])
            time.sleep(40)
        return None
    r1 = ask(bf, nf, la, lb)                    # المرجع أولًا
    r2 = ask(nf, bf, lb, la) if r1 else None    # ثم الجديد أولًا: نزيل ميل النموذج لمن يجي الأول
    if not r1 or not r2:
        res.update({"reason": "Gemini did not answer both orders", "requests": n[0]}); json.dump(res, open(os.path.join(out, BC_FILE), "w")); print("المقارنة: ما كملتش"); return res
    def sc_(r_, side): return {k: float((r_.get(side) or {}).get(k, 0)) for k in K}
    A = {k: round((sc_(r1, "x")[k] + sc_(r2, "y")[k]) / 2, 2) for k in K}
    B = {k: round((sc_(r1, "y")[k] + sc_(r2, "x")[k]) / 2, 2) for k in K}
    ta, tb = round(sum(A.values()), 2), round(sum(B.values()), 2)
    same = bool(r1.get("same_way")) and bool(r2.get("same_way"))
    better = tb > ta and B["meaning"] >= A["meaning"] and not same          # «خير منه»: أعلى من المرجع، والمعنى على الأقل قدّو
    r = {"a": A, "b": B, "repeats_a": same, "verdict": "B better" if better else "B not better", "why": f"{r1.get('why', '')} | {r2.get('why', '')}",
         "orders": {"baseline_first": r1, "new_first": r2}}
    r.update({"total_a": ta, "total_b": tb, "better": better, "baseline": b.get("lesson"), "requests": n[0]})
    json.dump(r, open(os.path.join(out, BC_FILE), "w"), ensure_ascii=False, indent=1)
    print("المقارنة مع آخر فيديو مقبول:", ta, "←", tb, "| أحسن منه:", better, "|", r.get("why", "")[:200])
    return r


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "compare": compare(sys.argv[2], sys.argv[3])
    elif cmd == "promote": promote(sys.argv[2], sys.argv[3])
    elif cmd == "methods": b = load(); print(json.dumps({"opening": b.get("opening"), "meanings": b.get("meanings")} if b else {}, ensure_ascii=False))

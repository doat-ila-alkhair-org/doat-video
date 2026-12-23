"""البوابة الثانية (قاعدة سامي 23 ديسمبر): «الفيديو اللي يتنشر غدوة لازم يكون خير من اللي قبلو».
آخر فيديو مقبول محفوظ في state/baseline/ (لقطات + نصه + معانيه). الفيديو الجديد يتقارن معاه جنب لجنب عند نموذج يشوف الصور:
هل الصورة تقول ما يُقال، تنوّع المشاهد، الحركة، القصة. إذا كان أضعف ما يتنشرش حتى لو نجح في الحكم 7+.
python3 rooms/motion/baseline.py compare WORK OUT      → OUT/baseline_compare.json (better: true/false/null)
python3 rooms/motion/baseline.py promote WORK VIDEO    → الفيديو يولّي هو المرجع (عند النشر)
python3 rooms/motion/baseline.py methods               → يطبع المعاني اللي استعملها آخر فيديو (للتنويع)"""
import base64, glob, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
BASE = os.path.join(ROOT, "state", "baseline"); NF = 8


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
    if not b: res["reason"] = "no baseline yet"; json.dump(res, open(os.path.join(out, "baseline_compare.json"), "w")); print("لا مرجع: البوابة الثانية مفتوحة"); return res
    key = os.environ.get("GEMINI_API_KEY")
    video = os.path.join(out, "video.mp4")
    if not key or not os.path.exists(video):
        res["reason"] = "no key or no video"; json.dump(res, open(os.path.join(out, "baseline_compare.json"), "w")); return res
    st = json.load(open(os.path.join(work, "story.json")))
    sc = json.load(open(os.path.join(work, "scenario.json"))) if os.path.exists(os.path.join(work, "scenario.json")) else {}
    nf, _ = frames_of(video, os.path.join(out, "bcmp"))
    bf = [os.path.join(ROOT, f) for f in b["frames"]]
    ask = ("You compare two short vertical videos for the same channel, frame by frame. Video A is the last video the owner approved. Video B is a new one. "
           "Each has a speaker's words (in the captions) and pictures drawn in code: faceless figures of light, symbols, everyday scenes. "
           "The owner's rule: a new video is published only if it is at least as good as the last one, never weaker, because followers leave when quality drops "
           "or the same way repeats. Rate each video 0-10 on four things: "
           "meaning (does each picture show what the words at that moment say? the most important), variety (how many clearly different pictures and scenes), "
           "motion (camera and movement keep the eye, inferred from how frames change), story (one clear story from start to end). "
           "Judge B on its own lesson and A on its own lesson; do not prefer a topic. Also say if B repeats A's way of telling (same opening, same images). "
           f'A lesson: "{b.get("meaning") or b.get("text", "")[:300]}". B lesson: "{sc.get("meaning") or st.get("benefit", "")[:300]}". '
           'Return JSON: {"a": {"meaning": 0, "variety": 0, "motion": 0, "story": 0}, "b": {"meaning": 0, "variety": 0, "motion": 0, "story": 0}, '
           '"repeats_a": false, "verdict": "B better|equal|B weaker", "why": "two sentences"}')
    parts = [{"text": ask}, {"text": f"Video A, {len(bf)} frames in order:"}] + [_img(f) for f in bf] + [{"text": f"Video B, {len(nf)} frames in order:"}] + [_img(f) for f in nf]
    from llm import _gemini_models, _json_from, _post
    r = None; n = 0
    for rnd in range(2):
        ms = _gemini_models(key) + ["gemini-flash-lite-latest", "gemini-flash-latest"]
        for model in [m for m in ms if "lite" in m] + [m for m in ms if "lite" not in m]:
            n += 1
            if n > 3: break                                     # سقف الطلبات
            try:
                body, _ = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                {"contents": [{"role": "user", "parts": parts}], "generationConfig": {"temperature": .2, "responseMimeType": "application/json"}},
                                {"x-goog-api-key": key}, timeout=200)
                d = json.loads(body); r = _json_from("".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought"))); r["by"] = model; break
            except Exception as e: print("مقارنة:", model, str(e)[:120])
        if r or n > 3: break
        time.sleep(40)
    if not r: res["reason"] = "Gemini did not answer"; json.dump(res, open(os.path.join(out, "baseline_compare.json"), "w")); print("المقارنة: Gemini لم يرد"); return res
    def tot(x): return round(sum(float((r.get(x) or {}).get(k, 0)) for k in ("meaning", "variety", "motion", "story")), 1)
    ta, tb = tot("a"), tot("b"); ma, mb = float((r.get("a") or {}).get("meaning", 0)), float((r.get("b") or {}).get("meaning", 0))
    better = tb >= ta and mb >= ma and not r.get("repeats_a") and "weaker" not in str(r.get("verdict", "")).lower()
    r.update({"total_a": ta, "total_b": tb, "better": better, "baseline": b.get("lesson"), "requests": n})
    json.dump(r, open(os.path.join(out, "baseline_compare.json"), "w"), ensure_ascii=False, indent=1)
    print("المقارنة مع آخر فيديو مقبول:", ta, "←", tb, "| أحسن أو قدّو:", better, "|", r.get("why", "")[:200])
    return r


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "compare": compare(sys.argv[2], sys.argv[3])
    elif cmd == "promote": promote(sys.argv[2], sys.argv[3])
    elif cmd == "methods": b = load(); print(json.dumps({"opening": b.get("opening"), "meanings": b.get("meanings")} if b else {}, ensure_ascii=False))

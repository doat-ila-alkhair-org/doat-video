"""فحص القصة بلا صوت وبلا كتابة: نموذج يرى اللقطات الثابتة (بلا كتابة) بالترتيب ويحكي ما فهم، ثم يقيس قربها من معنى الفائدة.
لا نُرخي الميزان ليمر الفيديو: إن كانت القصة بعيدة يُعاد السيناريو بملاحظة النموذج.
python3 rooms/story_check.py work out   (يخرج بـ 1 إن كانت القصة لا تُفهم أو بعيدة)"""
import base64, glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm import LOG, _gemini_models, _json_from, _post

work, out = sys.argv[1], sys.argv[2]
sc = json.load(open(os.path.join(work, "scenario.json")))
keys = sorted(glob.glob(os.path.join(out, "key_*.jpg")))
key = os.environ.get("GEMINI_API_KEY")
if not key or not keys: print("فحص القصة: غير متاح"); sys.exit(0)
SBP = os.path.join(work, "storyboard.json"); EXP = []
if os.path.exists(SBP) and len(keys) == len(json.load(open(SBP)).get("stills_expect", [])): EXP = json.load(open(SBP))["stills_expect"]
_EP = os.path.join(out, "expect.json")                    # لقطات الفيديو الكامل: ما يجب أن تبيّنه كل لقطة (للبلوك)
if os.path.exists(_EP) and len(json.load(open(_EP)).get("expect", [])) == len(keys): EXP = json.load(open(_EP))["expect"]
FIRST = ("FIRST QUESTION, the most important: the picture must show what the words mean. For each frame below, here is the meaning it should show; "
         "rate each frame 0-2 (0 = a viewer could not tell this meaning from the picture, 2 = clear) in per_frame, and explain the weakest one. "
         + " ".join(f"Frame {i + 1}: {e}." for i, e in enumerate(EXP)) + " ") if EXP else ""
parts = [{"text": (FIRST + "Also count distinct_pictures: how many clearly different pictures appear across the frames (different place, scale or subject; the same figure in the same setting counts once). " + "These are frames, in order, from a short silent animation with faceless figures (no sound; ignore any caption text). "
                   "First, describe in 2-3 English sentences the story you see happening, as a viewer who knows nothing else. "
                   f"Then rate 0-10 how clearly this silent story conveys this lesson: \"{sc.get('meaning')}\" (expected: \"{sc.get('silent_expect')}\"). "
                   "Be strict: 8+ only if a normal viewer would get the lesson from the images alone. List what is confusing. "
                   "Then look hard at every frame for anything ODD or DISRESPECTFUL in how objects and bodies are handled: a book or Quran near the mouth, "
                   "on the floor, or next to food; something looking like it is being eaten that is not food; limbs pointing in impossible directions; "
                   "a hug that does not look like a hug; bodies overlapping; duplicated objects. List them in odd. "
                   "If anything odd involves a book/Quran or disrespect, the score must be 4 or less. "
                   'Return JSON: {"story": "...", "score": 0, "per_frame": [0], "weakest": "...", "distinct_pictures": 0, "confusing": ["..."], "odd": ["..."], "fix": "one concrete change to the storyboard"}')}]
import cv2
for k in keys:
    im = cv2.imread(k); im = cv2.resize(im, (im.shape[1] * 512 // im.shape[0], 512))
    parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()).decode()}})
res = None
import time
n_req = 0
for rnd in range(3):
    ms = _gemini_models(key) + ["gemini-flash-lite-latest", "gemini-flash-latest"]
    for model in [m for m in ms if "lite" in m] + [m for m in ms if "lite" not in m]:     # الفحص على Lite: حصة Flash الكامل للسيناريو
        n_req += 1
        if n_req > 4: break                                     # سقف: كل طلب بعد الضغط ينقص من الحصة
        try:
            body, _ = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                            {"contents": [{"role": "user", "parts": parts}], "generationConfig": {"temperature": .2, "responseMimeType": "application/json"}},
                            {"x-goog-api-key": key}, timeout=200)
            d = json.loads(body); res = _json_from("".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought")))
            res["by"] = model; break
        except Exception as e: LOG.append(f"check {model}: {str(e)[:160]}")
    if res: break
    time.sleep(40 * (rnd + 1))
if not res: print("فحص القصة: Gemini لم يرد"); json.dump({"ok": None, "log": LOG[-6:]}, open(os.path.join(out, "silent_check.json"), "w")); sys.exit(0)
pf = [min(2., max(0., float(x))) for x in res.get("per_frame") or [] if isinstance(x, (int, float))] if EXP else []
res["meaning_shown"] = round(sum(pf) / (2 * len(pf)), 2) if pf else None          # قاعدة سامي: نسبة اللقطات اللي تبيّن معناها
ok = float(res.get("score", 0)) >= 6.5 and (res["meaning_shown"] is None or res["meaning_shown"] >= .6)
res["ok"] = ok
json.dump(res, open(os.path.join(out, "silent_check.json"), "w"), ensure_ascii=False, indent=1)
print("فحص القصة بلا صوت:", res.get("score"), "|", res.get("story", "")[:300])
if not ok: print("الإصلاح:", res.get("fix")); sys.exit(1)

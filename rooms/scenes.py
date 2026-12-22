"""غرفة ٤ — المشاهد: لكل لقطة (عبارة من جملة الشيخ) عدة صور مرشّحة بموضوع واحد بسيط، ثم حَكَم يختار الأقرب للمعنى
والأسلم (لا بشر، لا كتابة، لا أشياء معلّقة). إن ضعفت كلها تُعاد مرة بصياغة الحَكَم. ثم خريطة عمق للحركة (طبقات).
python3 rooms/scenes.py work   → work/scenes/s<i>_<j>.jpg و d<i>_<j>.png و work/scenes.json"""
import json, os, sys, time
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm import CFG, LOG, make_image
from judge import judge

work = sys.argv[1]
st = json.load(open(os.path.join(work, "story.json")))
D = os.path.join(work, "scenes"); os.makedirs(D, exist_ok=True)
IC = CFG["image"]; W, H = IC["width"], IC["height"]
N, ROUNDS, GOOD = IC.get("candidates", 3), IC.get("rounds", 2), IC.get("good", 6.5)
GRADE = {"warm": "warm golden light, deep emerald tones", "soft": "soft morning light, cream and emerald tones",
         "contrast": "dramatic light, glowing gold on deep emerald shadows"}
style = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "styles", st["style"] + ".json")))
SUFFIX = f", {GRADE.get(style.get('grade'), GRADE['warm'])}, cinematic, painterly 3d render, sharp focus, simple composition, no people, no text"
try:
    FACE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    PROFILE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
    HOG = cv2.HOGDescriptor(); HOG.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
except Exception as e:
    sys.exit(f"فحص «لا بشر» غير متاح ({type(e).__name__}): لا صور بلا فحص")


def people(img):
    g = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    f = FACE.detectMultiScale(g, 1.1, 7, minSize=(60, 60)); p = PROFILE.detectMultiScale(g, 1.1, 8, minSize=(70, 70))
    _, wts = HOG.detectMultiScale(cv2.resize(img, (img.shape[1] // 2, img.shape[0] // 2)), winStride=(8, 8), scale=1.05)
    return len(f) + len(p) + sum(1 for w in (np.array(wts).ravel() if len(wts) else []) if w > 1.2)


def drawn(seed):
    """بديل مرسوم: ضوء ذهبي، بلا أي شخص."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * (.35 + .3 * ((seed * 37) % 10) / 10), H * .42; r = np.hypot(x - cx, y - cy) / H
    base = np.stack([np.full_like(r, 32), np.full_like(r, 62), np.full_like(r, 7)], -1)
    glow = np.exp(-r * 4.2)[..., None] * np.array([80, 170, 230], np.float32)
    return np.clip(base + glow, 0, 255).astype(np.uint8)


_DEPTH = None
def depth_map(img):
    """عمق تقريبي (قريب = أبيض) بنموذج مفتوح صغير؛ وإلا تدرّج بسيط من الأسفل للأعلى."""
    global _DEPTH
    try:
        from PIL import Image
        from transformers import pipeline
        if _DEPTH is None:
            _DEPTH = pipeline("depth-estimation", model=IC.get("depth_model", "depth-anything/Depth-Anything-V2-Small-hf"), device=-1)
        d = np.array(_DEPTH(Image.fromarray(img[:, :, ::-1]))["depth"], np.float32)
        d = cv2.resize(d, (img.shape[1], img.shape[0]))
        d = (d - d.min()) / max(1e-6, d.max() - d.min())
    except Exception as e:
        LOG.append(f"depth: {type(e).__name__} {str(e)[:120]}")
        d = np.tile(np.linspace(0, 1, img.shape[0], dtype=np.float32)[:, None], (1, img.shape[1]))
    return (cv2.GaussianBlur(d, (0, 0), 6) * 255).astype(np.uint8)


shots_meta = []
for i, s in enumerate(st["sentences"]):
    for j, sh in enumerate(s["shots"]):
        prompt = sh["subject"]; best = None; tried = []
        for rnd in range(ROUNDS):
            cands = []
            for k in range(N):
                t0 = time.time()
                data, prov = make_image(prompt + SUFFIX, W, H, seed=1000 + i * 97 + j * 31 + rnd * 7 + k)
                print(f"    صورة {i}.{j}.{rnd}.{k}: {prov} {round(time.time() - t0)}ث", flush=True)
                if not data: continue
                img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                if img is None: continue
                if people(img): LOG.append(f"s{i}_{j}: شخص/وجه، تُرمى"); continue
                cands.append((img, prov))
            if not cands: continue
            t0 = time.time()
            verdict = judge(sh.get("mustShow") or prompt, s.get("meaning", ""), [c[0] for c in cands])
            print(f"    حكم {i}.{j}.{rnd}: {[round(v['score'], 1) for v in verdict]} ({verdict[0].get('by')}) {round(time.time() - t0)}ث", flush=True)
            for (img, prov), v in zip(cands, verdict):
                tried.append({"round": rnd, "prompt": prompt, **{k_: v.get(k_) for k_ in ("score", "meaning", "defects", "by", "fix")}})
                if best is None or v["score"] > best[2]["score"]: best = (img, prov, v)
            if best and best[2]["score"] >= GOOD: break
            fixes = [v.get("fix") for v in verdict if v.get("fix")]
            if fixes: prompt = fixes[0]
        path = os.path.join(D, f"s{i}_{j}.jpg"); dpath = os.path.join(D, f"d{i}_{j}.png")
        if best is None or best[2]["score"] < 0:
            img, prov, sc = drawn(i * 10 + j), "drawn", -1
        else:
            img, prov, sc = best[0], best[1], best[2]["score"]
        cv2.imwrite(path, img, [cv2.IMWRITE_JPEG_QUALITY, 93]); cv2.imwrite(dpath, depth_map(img))
        shots_meta.append({"i": i, "j": j, "file": path, "depth": dpath, "provider": prov, "score": round(float(sc), 2),
                           "subject": sh["subject"], "finalPrompt": prompt, "tried": tried})
        print(f"  لقطة {i}.{j}: {prov} درجة {round(float(sc), 1)} — {sh['subject'][:70]}", flush=True)

first = {}
for m in shots_meta: first.setdefault(m["i"], m)
json.dump({"shots": shots_meta, "scenes": [first.get(i) for i in range(len(st["sentences"]))], "log": LOG[-20:]},
          open(os.path.join(work, "scenes.json"), "w"), ensure_ascii=False, indent=1)

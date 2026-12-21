"""غرفة ٤ — المشاهد: صورة جديدة لكل جملة من استعارتها (نموذج صور مجاني)، ثم فحص «لا بشر»: إن ظهر وجه أو شخص
تُعاد بصياغة أشد، ثم بديل مرسوم بالكود. لا صورة مأخوذة من أحد.
python3 rooms/scenes.py work [--only 0,1,2]   → work/scenes/s<i>.jpg و work/scenes.json"""
import json, math, os, sys
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm import CFG, LOG, make_image

work = sys.argv[1]
only = None
if "--only" in sys.argv: only = {int(x) for x in sys.argv[sys.argv.index("--only") + 1].split(",")}
st = json.load(open(os.path.join(work, "story.json")))
D = os.path.join(work, "scenes"); os.makedirs(D, exist_ok=True)
W, H = CFG["image"]["width"], CFG["image"]["height"]
GRADE = {"warm": "warm golden hour light, deep emerald and gold palette", "soft": "soft diffused morning light, cream and emerald palette",
         "contrast": "dramatic cinematic contrast, glowing gold accents on deep emerald shadows"}
style = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "styles", st["style"] + ".json")))
SAFE = ("no people, no humans, no faces, no hands, no human silhouettes, no figures, no characters, no animals, "
        "no text, no letters, no writing, no logos")
try:
    FACE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    PROFILE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
    HOG = cv2.HOGDescriptor(); HOG.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
except Exception as e:
    sys.exit(f"فحص «لا بشر» غير متاح ({type(e).__name__}): لا صور بلا فحص")


def people(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); g = cv2.equalizeHist(g)
    f = FACE.detectMultiScale(g, 1.1, 7, minSize=(60, 60)); p = PROFILE.detectMultiScale(g, 1.1, 8, minSize=(70, 70))
    small = cv2.resize(img, (img.shape[1] // 2, img.shape[0] // 2))
    rects, wts = HOG.detectMultiScale(small, winStride=(8, 8), scale=1.05)
    strong = [w for w in (np.array(wts).ravel() if len(wts) else []) if w > 1.2]
    return len(f) + len(p) + len(strong)


def drawn(i, seed):
    """بديل مرسوم: ضوء ذهبي وأشعة ونقطة، بلا أي شخص."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * (.35 + .3 * ((seed * 37) % 10) / 10), H * .42
    r = np.hypot(x - cx, y - cy) / H
    base = np.stack([np.full_like(r, 32), np.full_like(r, 62), np.full_like(r, 7)], -1)      # BGR زمردي غامق
    glow = np.exp(-r * 4.2)[..., None] * np.array([80, 170, 230], np.float32)
    ang = np.arctan2(y - cy, x - cx); rays = (np.cos(ang * 9 + seed) * .5 + .5) ** 6 * np.exp(-r * 2.2)
    img = np.clip(base + glow + rays[..., None] * np.array([40, 120, 190], np.float32), 0, 255).astype(np.uint8)
    return img


meta = []
for i, s in enumerate(st["sentences"]):
    if only is not None and i not in only: meta.append(None); continue
    path = os.path.join(D, f"s{i}.jpg"); who = None
    base = f"{s['prompt']}. {GRADE.get(style.get('grade'), GRADE['warm'])}, cinematic depth of field, soft volumetric light, painterly 3D digital art, vertical composition. {SAFE}."
    for k, extra in enumerate(["", " Absolutely empty of any person; only objects, nature, light and architecture."]):
        data, prov = make_image(base + extra, W, H, seed=1000 + i * 17 + k * 101)
        if not data: break
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None: continue
        npl = people(img)
        if npl == 0:
            cv2.imwrite(path, img, [cv2.IMWRITE_JPEG_QUALITY, 92]); who = prov; break
        LOG.append(f"s{i}: ظهر شخص/وجه ({npl}) من {prov}، إعادة")
    if not who:
        cv2.imwrite(path, drawn(i, i + 1), [cv2.IMWRITE_JPEG_QUALITY, 92]); who = "drawn"
    meta.append({"i": i, "file": path, "provider": who})
    print(f"  مشهد {i}: {who} — {s['metaphor']}")
old = []
if os.path.exists(os.path.join(work, "scenes.json")): old = json.load(open(os.path.join(work, "scenes.json")))["scenes"]
meta = [m if m is not None else (old[i] if i < len(old) else None) for i, m in enumerate(meta)]
json.dump({"scenes": meta, "log": LOG[-12:]}, open(os.path.join(work, "scenes.json"), "w"), ensure_ascii=False, indent=1)

"""يبني ملف القصة آليًا لفائدة من درس عام في المسجد، من الموقع نفسه (قراءة فقط، صفحة الدرس العامة):
الفائدة ونص الشيخ من تفريغ الموقع، صوته من مجموعة Hugging Face العامة، توقيت كل كلمة بـ faster-whisper،
القص على حدود الجمل، والمشاهد والكلمات الكبيرة من الكلمات المفتاحية في كلامه.

لا يقرأ إلا ما يراه أي زائر للموقع. يرفض المجالس والخاص.
python3 build_story.py <contentId> <itemId> work   → work/story.json و work/voice.wav
"""
import json, os, re, subprocess, sys, urllib.request

SITE = os.environ.get("DOAT_SITE", "https://doat-ila-alkhair.pages.dev").rstrip("/")
DATASET = "Samibenhamadi/doat-ila-alkhair-audio"
PART = 6 * 3600 * 1000
cid, item, work = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(work, exist_ok=True)
if not re.fullmatch(r"[A-Za-z0-9_-]{6,40}", cid) or not (item == "auto" or re.fullmatch(r"[A-Za-z0-9_-]{6,40}", item)):
    sys.exit("معرّف غير صالح")

def get(url, binary=False):
    req = urllib.request.Request(url, headers={"user-agent": "doat-video"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    return data if binary else json.loads(data)

m = get(f"{SITE}/api/contents/{cid}/material")
c = m["content"]
if c.get("visibility") != "public" or c.get("kind") == "council":
    sys.exit("هذا ليس درسًا عامًا في المسجد: لا فيديو")
mat = m.get("material", {})
if item == "auto":
    # طلب آلي عند نشر الدرس: الفائدة التي يقولها الشيخ في نحو نصف دقيقة
    timed = [b for b in mat.get("benefit", []) if b.get("startMs") is not None and b.get("endMs") is not None]
    if not timed: sys.exit("لا فائدة بتوقيت في هذا الدرس")
    item = min(timed, key=lambda b: abs((b["endMs"] - b["startMs"]) - 28000))["id"]
ben = next((b for b in mat.get("benefit", []) if b.get("id") == item), None)
if not ben or ben.get("startMs") is None or ben.get("endMs") is None:
    sys.exit("الفائدة غير موجودة أو بلا توقيت")

# ── الصوت: نافذة حول الفائدة ──
g0, g1 = ben["startMs"], ben["endMs"]
part = g0 // PART + 1
b0, b1 = g0 - (part - 1) * PART, g1 - (part - 1) * PART
w0 = max(0, b0 - 7000); w1 = b1 + 5000
mp3 = os.path.join(work, "lesson.mp3")
path = f"doat-ila-alkhair-{cid}/part-{part}.mp3"
try:
    open(mp3, "wb").write(get(f"https://huggingface.co/datasets/{DATASET}/resolve/main/{path}", True))
except Exception as e:
    print("Hugging Face:", type(e).__name__, "→ Archive.org")
    open(mp3, "wb").write(get(f"https://archive.org/download/doat-ila-alkhair-{cid}/part-{part}.mp3", True))
raw = os.path.join(work, "raw.wav"); voice = os.path.join(work, "voice.wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{w0/1000:.3f}", "-t", f"{(w1-w0)/1000:.3f}", "-i", mp3, "-ac", "1", "-ar", "48000", raw], check=True)
os.remove(mp3)
df = os.environ.get("DOAT_DEEP_FILTER", "")
try:
    if not df: raise RuntimeError("no deep-filter")
    subprocess.run([df, "-a", "18", "-o", os.path.join(work, "df"), raw], check=True, timeout=300, capture_output=True)
    os.replace(os.path.join(work, "df", "raw.wav"), voice)
except Exception as e:
    print("DeepFilterNet:", type(e).__name__); os.replace(raw, voice)

# ── توقيت الكلمات ──
import numpy as np
from faster_whisper import WhisperModel
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", voice, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
model = WhisperModel(os.environ.get("ASR_MODEL", "medium"), device="cpu", compute_type="int8")
segs, _ = model.transcribe(np.frombuffer(pcm, np.float32), language="ar", vad_filter=True, beam_size=1, condition_on_previous_text=False, word_timestamps=True)
asr = [{"t": int(w.start * 1000), "e": int(w.end * 1000), "w": w.word.strip()} for s in segs for w in (s.words or []) if w.word.strip()]

def norm(w):
    w = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]", "", w)
    w = re.sub(r"[إأآٱ]", "ا", w).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"[^\u0621-\u064A0-9]", "", w)
def sim(a, b):
    if not a or not b: return 0.
    if a == b: return 1.
    m_, n_ = len(a), len(b); d = list(range(n_ + 1))
    for i in range(1, m_ + 1):
        prev, d[0] = d[0], i
        for j in range(1, n_ + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] != b[j - 1])); prev, d[j] = d[j], cur
    return 1 - d[n_] / max(m_, n_)

# نص الشيخ من تفريغ الموقع (أدق من Whisper)، ثم توقيت Whisper عليه بمحاذاة شبه شاملة
seg_words = []
for s in sorted(mat.get("segment", []), key=lambda x: x.get("startMs") or 0):
    st, en = s.get("startMs"), s.get("endMs")
    if st is None or en is None: continue
    st -= (part - 1) * PART; en -= (part - 1) * PART
    if en > w0 - 8000 and st < w1 + 8000: seg_words += str(s.get("text", "")).split()
def align(text, asr):
    if not text or not asr: return asr
    A = [norm(x) for x in text]; B = [norm(x["w"]) for x in asr]; m_, n_ = len(A), len(B)
    GT, GA = .75, .6
    S = np.zeros((m_ + 1, n_ + 1)); P = np.zeros((m_ + 1, n_ + 1), np.int8)
    for j in range(1, n_ + 1): S[0, j] = S[0, j - 1] + GA; P[0, j] = 2
    for i in range(1, m_ + 1):
        P[i, 0] = 1
        for j in range(1, n_ + 1):
            s_ = sim(A[i - 1], B[j - 1]); dg = S[i - 1, j - 1] + (1 - s_ if s_ >= .5 else 1.2)
            up, lf = S[i - 1, j] + GT, S[i, j - 1] + GA
            if dg <= up and dg <= lf: S[i, j], P[i, j] = dg, 0
            elif up <= lf: S[i, j], P[i, j] = up, 1
            else: S[i, j], P[i, j] = lf, 2
    bi = int(np.argmin(S[:, n_])); match = [None] * m_; i, j = bi, n_; first, last = bi, -1
    while i > 0 and j > 0:
        p = P[i, j]
        if p == 0:
            if sim(A[i - 1], B[j - 1]) >= .5: match[i - 1] = j - 1; first = i - 1; last = i - 1 if last < 0 else last
            i -= 1; j -= 1
        elif p == 1: i -= 1
        else: j -= 1
    if last < 0: return asr
    out = [{"w": text[k], "t": asr[match[k]]["t"] if match[k] is not None else None, "m": match[k] is not None} for k in range(first, last + 1)]
    for k in range(len(out)):      # كلمات بلا توقيت: بين جارتيها
        if out[k]["t"] is not None: continue
        a = k - 1
        while a >= 0 and out[a]["t"] is None: a -= 1
        b = k + 1
        while b < len(out) and out[b]["t"] is None: b += 1
        ta = out[a]["t"] if a >= 0 else (out[b]["t"] - 300 if b < len(out) else 0)
        tb = out[b]["t"] if b < len(out) else ta + 400 * (b - a)
        for q in range(a + 1, b): out[q]["t"] = int(ta + (tb - ta) * (q - a) / (b - a))
    return out
words = align(seg_words, asr)
for k in range(1, len(words)):
    if words[k]["t"] < words[k - 1]["t"] + 60: words[k]["t"] = words[k - 1]["t"] + 60
if not words: sys.exit("لا كلام في المقطع")

# ── القص على حدود الجمل، 20 إلى 45 ثانية ──
bS, bE = b0 - w0, b1 - w0
ends = lambda w: bool(re.search(r"[.!؟?][\"»”)]?$", w))
a = next((k for k, w in enumerate(words) if w["t"] >= bS - 400), 0)
for k in range(1, len(words)):
    if bS - 6000 <= words[k]["t"] <= bS + 5000 and ends(words[k - 1]["w"]) and abs(words[k]["t"] - bS) < abs(words[a]["t"] - bS) + 2500: a = k
b = -1
for k in range(a, len(words)):
    if ends(words[k]["w"]) and bE - 14000 <= words[k]["t"] <= bE + 3500 and words[k]["t"] - words[a]["t"] <= 45000: b = k
if b < 0:
    b = a
    while b + 1 < len(words) and words[b + 1]["t"] <= min(bE, words[a]["t"] + 45000): b += 1
nxt = words[b + 1]["t"] if b + 1 < len(words) else words[b]["t"] + 2000
main = {"fromMs": max(0, words[a]["t"] - 250), "toMs": min(words[b]["t"] + 1300, nxt - 90)}
seq = words[a:b + 1]
# لمكتب المراجعة: نهاية آخر كلمة نطقها الشيخ، وبداية ما بعدها، ونسبة الكلمات المطابقة بين التفريغ وWhisper
spoken = [x for x in asr if main["fromMs"] <= x["t"] < main["toMs"]]
after = [x["t"] for x in asr if x["t"] >= main["toMs"]]
check = {"asrEnd": max((x["e"] for x in spoken), default=main["toMs"]), "nextStart": min(after, default=main["toMs"] + 3000),
         "lastT": seq[-1]["t"], "firstT": seq[0]["t"],
         "tail": [[x["t"], x["e"]] for x in asr if seq[-1]["t"] - 3000 <= x["t"] <= main["toMs"] + 4000],
         "head": [[x["t"], x["e"]] for x in asr if main["fromMs"] - 4000 <= x["t"] <= seq[0]["t"] + 1000],
         "matched": sum(1 for x in seq if x.get("m", True)), "total": len(seq), "asrWords": len(spoken)}

# ── المشاهد من الكلمات ──
PROPHET = re.compile(r"النبي|الرسول|رسول الله|صلى الله عليه|الصحابه|الصحابي|رضي الله")
LEX = [
    (r"مسجد|المساجد|بيوت الله|الصلاه|يصلي|المصلين", "mosque_out", "المساجد"),
    (r"بناء|البناء|ترميم|عماره|يعمر|تعمير|تشييد|نبني|يبني|نبنيو|بنيو", "build", "العمارة"),
    (r"القران|قران|القراني|الدروس|درس|العلم|حلقه|المجالس|المجلس|تعليم|التعليم|الطلبه|الدورات", "circle", "العلم"),
    (r"حفظ|يحفظ|مراجع|يراجع|قراءه|يقرا|الكتاب|كتاب", "study", "الحفظ"),
    (r"الابناء|الاولاد|اولاد|ابنه|ابنك|الشباب|الصغار|اطفال", "kids", "الأبناء"),
    (r"الوالدين|الوالد|الاب|الام|الاولياء|الاسره|البيت", "care", "الوالدين"),
    (r"المشغلات|الملهيات|الهاتف|التلفون|الانترنت|مواقع|التواصل", "world", "الملهيات"),
    (r"ياكل|يوكل|الماكل|المشرب|طعام|الاكل|يشرب", "food", "الأكل"),
    (r"القلب|قلب|القلوب|الايمان|النيه|الاخلاص|الدعاء|ندعو", "heart", "الدعاء"),
    (r"الطريق|سفر|تحديات|الدنيا|الاخره|الصبر|الابتلاء", "road", "الصبر"),
    (r"سؤال|يسال|اساله|يسقسي|لماذا", "ask", "السؤال"),
    (r"الليل|رمضان|رجب|شعبان|الشهر|الهلال|السماء", "sky", "الشهر"),
]
no_people = bool(PROPHET.search(" ".join(norm(w["w"]) for w in seq) + " " + norm(ben.get("text", ""))))
SAFE = {"mosque_out": "mosque_out", "build": "mosque_out", "circle": "book", "study": "book", "kids": "sky", "care": "mosque_out",
        "world": "sky", "food": "book", "heart": "heart_only", "road": "road_only", "ask": "book", "sky": "sky"}
CYCLE = ["mosque_out", "book", "sky", "road_only"] if no_people else ["circle", "mosque_out", "study", "walk", "heart"]
scenes, keys, used = [], [], set()
last_at = -1e9; last_scene = None; ci = 0; last_key = -1e9
for w in seq:
    n = norm(w["w"]); hit = None
    for rx, sc, label in LEX:
        if re.search(rx, n): hit = (sc, label); break
    t = w["t"]
    if hit:
        sc = SAFE.get(hit[0], hit[0]) if no_people else hit[0]
        if sc != last_scene and t - last_at >= 2200:
            scenes.append({"fromMs": t if scenes else main["fromMs"], "scene": sc}); last_at, last_scene = t, sc
        word = re.sub(r"[،,.:؛!؟?«»]", "", w["w"])
        if t - last_key >= 3000 and len(keys) < 4 and word not in used and len(norm(word)) >= 3:
            keys.append({"fromMs": t, "text": word, "dur": 1.3, "y": 470, "size": 150 if len(word) <= 7 else 120}); last_key = t; used.add(word)
    if t - last_at >= 4200:      # لا يبقى مشهد واحد طويلًا
        sc = CYCLE[ci % len(CYCLE)]; ci += 1
        if sc == last_scene: sc = CYCLE[ci % len(CYCLE)]; ci += 1
        scenes.append({"fromMs": t if scenes else main["fromMs"], "scene": sc}); last_at, last_scene = t, sc
if not scenes or scenes[0]["fromMs"] > main["fromMs"]:
    scenes.insert(0, {"fromMs": main["fromMs"], "scene": CYCLE[0]})

title = re.sub(r"[٠-٩]", lambda d: str("٠١٢٣٤٥٦٧٨٩".index(d.group())), c.get("title", ""))
title = re.sub(r"\b0+(\d)", r"\1", title).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
story = {
    "voice": voice, "main": main, "words": [{"w": w["w"], "t": w["t"]} for w in seq],
    "scenes": scenes, "keywords": keys, "noPeople": no_people,
    "strip1": title[:46], "strip2": c.get("sheikhName") or "الشيخ الدكتور توفيق زكري", "qr": SITE,
    "coverMs": (keys[0]["fromMs"] - main["fromMs"] + 450) if keys else 1500,
    "benefit": ben.get("text", ""), "contentId": cid, "itemId": item, "lesson": c.get("title", ""), "check": check,
}
json.dump(story, open(os.path.join(work, "story.json"), "w"), ensure_ascii=False, indent=1)
print("القصة:", round((main["toMs"] - main["fromMs"]) / 1000, 1), "ث،", len(seq), "كلمة،", len(scenes), "مشهد،", len(keys), "كلمة كبيرة", "(بلا شخصيات)" if no_people else "")

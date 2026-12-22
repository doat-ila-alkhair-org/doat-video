"""غرفة التركيب (طريق الشخصيات): مشاهد السيناريو بالشخصيات والأفعال، كل فعل في وقت كلمة الشيخ التي يشرحها،
انتقال المعيّن الذهبي بين المشاهد، والكتابة كلمة بكلمة مع قراءة الشيخ في صندوق تحت المسرح. صوت الشيخ وحده.
python3 rooms/animate.py work out                 → out/video.mp4 و out/cover.jpg
python3 rooms/animate.py work out --keyframes     → out/key_<n>.jpg (بلا كتابة: لفحص القصة بلا صوت) و out/still_<n>.jpg (بالكتابة)
python3 rooms/animate.py work out --clip 0 8      → out/clip.mp4 (مقطع قصير للمراجعة)"""
import json, math, os, re, subprocess, sys, wave
import numpy as np, skia, uharfbuzz as hb
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "cast"))
from llm import CFG
from stage import Scene, W, H, GROUND, P, blur
from actions import ACTIONS, Beat, cl, ease, inout, CLOSE_ACTS, WIDE_ACTS
from rig import GOLD, GOLD_L, CREAM, col

work, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
KEY = "--keyframes" in sys.argv; CLIP = sys.argv[sys.argv.index("--clip") + 1: sys.argv.index("--clip") + 3] if "--clip" in sys.argv else None
if CLIP and CLIP[0] == "auto": CLIP = ["auto"]
st = json.load(open(os.path.join(work, "story.json"))); SC = json.load(open(os.path.join(work, "scenario.json")))
FPS = CFG["video"]["fps"]; VOICE_END = st["durationMs"] / 1000.
HOLD = 2.6                                      # بعد آخر كلمة: نثبت على لحظة الأثر (الحضن والقلب) قبل الخاتمة
END = VOICE_END + HOLD
S0 = st["sentences"][0]; WORDS = [w for s in st["sentences"] for w in s["words"]]
def wt(k): return WORDS[min(max(0, k), len(WORDS) - 1)]["t"] / 1000.
OUTRO = 2.2; END += OUTRO - .4; STAGE_END = END - OUTRO + .4

# ── المشاهد والأفعال في الزمن ──
scenes = []
raw = SC["scenes"]
for i in range(1, len(raw)):          # نفس المكان: نفس وقت النهار (لا قفزة مفاجئة من المغرب لليل)
    if raw[i].get("place") == raw[i - 1].get("place"): raw[i]["time"] = raw[i - 1].get("time", "day")
starts = [0.] + [wt(min(b.get("_w", 0) for b in s["beats"])) - .25 for s in raw[1:]] + [STAGE_END]
for i, s in enumerate(raw):
    t0, t1 = starts[i], max(starts[i] + 1.2, starts[i + 1])
    sc = Scene(s, SC["cast"], t0, t1, seed=i)
    bl = s["beats"]
    for j, b in enumerate(bl):
        a = b["action"]; bt = max(t0 + .15, wt(b["_w"]) - .15) if j or i else .35
        nxt = wt(bl[j + 1]["_w"]) - .15 if j + 1 < len(bl) else t1 - .2
        dur = ACTIONS[a][0]
        e = min(t1 - .15, max(bt + .9, min(bt + dur * 1.25, max(nxt + .5, bt + dur * .7))))
        sc.beats.append(Beat(b["actor"], a, bt, e, b.get("target") or None, b.get("prop") or None))
    for b in sc.beats:        # ما يسلّم لشخص لا يكون في يده من البداية (ما يكونش زوج صحون)
        if b.action in ("put_down", "give") and b.prop and b.target in sc.cast:
            h0 = sc.cast[b.target].hold0
            for k_ in [k_ for k_, v in h0.items() if v.kind == b.prop]: h0.pop(k_)
    scenes.append(sc)

# ── المخرج: لقطة جديدة كل 2 إلى 4 ثواني (عامة / متوسطة / قريبة) حسب الفعل، ولقطة رد فعل للطرف الآخر ──
NEXT = {"wide": "medium", "medium": "close", "close": "medium"}
def plan(sc):
    shots = []; bl = sorted(sc.beats, key=lambda b: b.t0)
    cuts = [sc.t0] + [b.t0 - .1 for b in bl[1:] if b.t0 - .1 > sc.t0 + .3] + [sc.t1]
    pts = sorted(set(round(x, 2) for x in cuts))
    for a, b_ in zip(pts, pts[1:]):
        live = [b for b in bl if b.t0 - .15 <= a + .2] or bl[:1]; beat = live[-1] if live else None
        kind = "close" if beat and beat.action in CLOSE_ACTS else "wide" if beat and beat.action in WIDE_ACTS else "medium"
        if not shots and kind == "close": kind = "medium"           # كل مشهد يبدأ بلقطة تبين المكان والناس
        ids = {beat.actor} if beat else set()
        if beat and beat.target in sc.cast and beat.target != beat.actor: ids.add(beat.target)   # فعل نحو شخص: الزوج في الصورة
        if beat and kind == "close" and len(ids) == 1:          # قريبة على واحد وجاره لاصق: نأخذهما معًا بدل ما نقطع الجار في الحافة
            near = [k for k, q in sc.cast.items() if k not in ids and abs(q.x0 - sc.cast[beat.actor].x0) < 420 * .75]
            if near: ids.add(near[0])
        t = a
        if beat and beat.action in ("show", "tug") and beat.target in sc.cast and b_ - a > 1.8:
            m = a + (b_ - a) * .5
            shots.append({"t0": a, "t1": m, "kind": "close", "ids": {beat.target}})        # قريبة على الملهي
            shots.append({"t0": m, "t1": b_, "kind": "close", "ids": {beat.actor}})        # قريبة على الكتاب المتجاهَل
            continue
        while b_ - t > 3.6:                                        # فعل طويل: نقطع إلى لقطة أخرى (رد فعل الآخر أو زاوية أوسع)
            m = t + min(3.2, (b_ - t) / 2)
            shots.append({"t0": t, "t1": m, "kind": kind, "ids": set(ids)})
            other = [k for k in sc.cast if k not in ids]
            if kind == "close" and beat and beat.target in sc.cast and beat.target not in ids: ids = {beat.target}
            elif kind == "close" and other: ids = {other[0]}
            elif kind == "close": kind = "medium"; ids = set(sc.cast)
            else: kind = NEXT[kind]
            t = m
        if shots and shots[-1]["kind"] == kind and shots[-1]["ids"] == ids and kind != "wide": kind = NEXT[kind]
        shots.append({"t0": t, "t1": b_, "kind": kind, "ids": ids})
    merged = []
    for sh in shots:                                               # لا لقطة أقصر من ثانية
        if merged and sh["t1"] - sh["t0"] < 1.0: merged[-1]["t1"] = sh["t1"]
        else: merged.append(sh)
    return merged
for sc in scenes: sc.shots = plan(sc)
def shot_at(sc, t): return next((x for x in sc.shots if x["t0"] <= t < x["t1"]), sc.shots[-1] if sc.shots else None)
TURN = None
_tb = SC.get("turn") or {}
_all = sorted((b for s in scenes for b in s.beats), key=lambda b: b.t0)
_sad = next((b.t0 for b in _all if b.action in ("let_down", "sit_alone", "regret", "weak", "fall")), -1)
TURN = next((b for b in _all if b.action == "notice" and b.t0 > _sad), None)      # أول التفاتة بعد الخيبة
if TURN is None:
    try: TURN = scenes[int(_tb["scene"])].beats[int(_tb["beat"])]
    except Exception: TURN = None

# ── الكتابة ──
FD = os.path.join(os.path.dirname(HERE), "fonts")
class Face:
    def __init__(self, path):
        blob = hb.Blob.from_file_path(path); face = hb.Face(blob); self.hb = hb.Font(face); self.upem = face.upem
        self.tf = skia.Typeface.MakeFromFile(path)
    def blob(self, text, size):
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties(); hb.shape(self.hb, buf, {})
        k = size / self.upem; x = 0; g = []; p = []
        for i, q in zip(buf.glyph_infos, buf.glyph_positions):
            g.append(i.codepoint); p.append(skia.Point(x + q.x_offset * k, -q.y_offset * k)); x += q.x_advance * k
        b = skia.TextBlobBuilder(); b.allocRunPos(skia.Font(self.tf, size), g, p); return b.make(), x
AMIRI = Face(f"{FD}/amiri-arabic-700-normal.ttf"); PLEX6 = Face(f"{FD}/ibm-plex-sans-arabic-arabic-600-normal.ttf")
def digits(t):
    t = t.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")); t = re.sub(r"(?<!\d)0+(\d)", r"\1", t)
    return re.sub(r"[٠-٩]+", lambda m: m.group()[::-1], t.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")))
CLEAN = lambda x: digits(re.sub(r"[.…«»\"!:;()\[\]a-zA-Z]", "", x.replace("?", "؟").replace(",", "،")).strip() or x)

def lines_of(words, maxw=W - 200, size=64):
    """مجموعات من سطرين على الأكثر، تنتهي عند علامة وقف إن أمكن."""
    groups, cur, curw = [], [], 0
    for w in words:
        b = AMIRI.blob(CLEAN(w["w"]), size)[1] + size * .3
        cur.append(w); curw += b
        if curw > maxw * 1.85 or (w["w"].endswith((".", "؟", "!", "،", ":")) and curw > maxw * .9):
            groups.append(cur); cur, curw = [], 0
    if cur: groups.append(cur)
    return groups
CUT = re.compile(r"ـ[،,.؟!]*$")
GROUPS = [g for g in (list(w for w in gr if not CUT.search(w["w"])) for gr in lines_of(WORDS)) if g]
BOX = (60, 1420, W - 60, 1700)

def caption(c, t):
    ms = t * 1000; g = next((gr for gr in GROUPS if ms < gr[-1]["e"] + 220), None)
    if g is None or ms < g[0]["t"] - 300: return
    size = 64; sp = size * .3; a0 = ease((ms - g[0]["t"] + 300) / 250)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(*BOX), 34, 34), P(col(6, 44, 34), .88 * a0))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(*BOX), 34, 34), P(GOLD, .35 * a0, Style=skia.Paint.kStroke_Style, StrokeWidth=2))
    rows, cur, cw = [], [], 0
    for w in g:
        bl = AMIRI.blob(CLEAN(w["w"]), size)
        if cur and cw + bl[1] > BOX[2] - BOX[0] - 80: rows.append((cur, cw)); cur, cw = [], 0
        cur.append((w, bl)); cw += bl[1] + sp
    rows.append((cur, cw))
    y = (BOX[1] + BOX[3]) / 2 - (len(rows) - 1) * size * .7 + size * .3
    for row, rw in rows:
        x = W / 2 + (rw - sp) / 2
        for w, (blob, wd) in row:
            said = ms >= w["t"]; cur_ = w["t"] <= ms < max(w["e"], w["t"] + 220)
            colr = GOLD_L if cur_ else (CREAM if said else col(150, 170, 160))
            c.drawTextBlob(blob, x - wd, y, P(colr, a0 * (1 if said else .55)))
            x -= wd + sp
        y += size * 1.4

HEAD = PLEX6.blob("دُعاة إلى الخير", 36); _lt = digits(re.sub(r"[.·:;]", "", st["lesson"])).strip()
SUB = PLEX6.blob((_lt if _lt.startswith("درس") else "من درس " + _lt)[:44], 28)
SHEIKH = PLEX6.blob(st["sheikh"][:40], 28)
def chrome(c):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(W / 2 - HEAD[1] / 2 - 34, 72, W / 2 + HEAD[1] / 2 + 34, 140), 34, 34), P(col(6, 44, 34), .82))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(W / 2 - HEAD[1] / 2 - 34, 72, W / 2 + HEAD[1] / 2 + 34, 140), 34, 34), P(GOLD, .5, Style=skia.Paint.kStroke_Style, StrokeWidth=2))
    c.drawTextBlob(HEAD[0], W / 2 - HEAD[1] / 2, 118, P(GOLD_L, 1.))
    c.drawTextBlob(SUB[0], W / 2 - SUB[1] / 2, 1790, P(CREAM, .85)); c.drawTextBlob(SHEIKH[0], W / 2 - SHEIKH[1] / 2, 1836, P(GOLD_L, .8))

def lower(c):
    c.drawRect(skia.Rect(0, GROUND + 60, W, H), P(col(6, 50, 38)))

def outro(c, t):
    k = ease((t - (END - OUTRO)) / .6)
    c.drawPaint(P(CREAM, k))
    if k < .05: return
    d = skia.Path(); x, y, r = W / 2, 700, 46
    d.moveTo(x, y - r * 1.2); d.lineTo(x + r, y); d.lineTo(x, y + r * 1.2); d.lineTo(x - r, y); d.close(); c.drawPath(d, P(GOLD, k))
    for txt, fs, yy, colr, face in (("دُعاة إلى الخير", 110, 900, col(0, 79, 67), AMIRI), ("اسمع الدرس كاملًا في منصة دعاة إلى الخير", 34, 1010, col(120, 90, 40), PLEX6)):
        b, wd = face.blob(txt, fs); c.drawTextBlob(b, W / 2 - wd / 2, yy, P(colr, k))
    for txt, yy in ((digits(re.sub(r"[.·:;]", "", st["lesson"]))[:44], 1080), (st["sheikh"][:40], 1130)):
        b, wd = PLEX6.blob(txt, 32); c.drawTextBlob(b, W / 2 - wd / 2, yy, P(col(40, 60, 50), k))

def frame(c, t, captions=True):
    i = max(0, next((k for k, s in enumerate(scenes) if t < s.t1), len(scenes) - 1))
    s = scenes[i]
    tt = max(s.t0, min(t, s.t1)); s.draw(c, tt, show_diamond=captions, shot=shot_at(s, tt))
    # قطع نظيف بين المشاهد (لا شاشة خضراء فارغة)
    lower(c); chrome(c)
    if captions: caption(c, t)
    if t > END - OUTRO: outro(c, t)

surf = skia.Surface(W, H)
def render_at(t, captions=True):
    c = surf.getCanvas(); c.clear(0xFF000000); frame(c, t, captions); return surf.makeImageSnapshot()

if KEY:
    allb = sorted((b for s in scenes for b in s.beats), key=lambda b: b.t0)
    pick = [allb[round(k * (len(allb) - 1) / 5)] for k in range(min(6, len(allb)))] if allb else []
    if TURN and TURN not in pick and pick:          # لحظة التحول لازم تكون في اللقطات
        j = min(range(len(pick)), key=lambda k: abs(pick[k].t0 - TURN.t0) if 0 < k < len(pick) - 1 else 1e9); pick[j] = TURN
    pick = sorted(pick, key=lambda b: b.t0)
    seen = []
    for n, b in enumerate(pick):
        t = b.t0 + (b.t1 - b.t0) * .7
        if any(abs(t - x) < .4 for x in seen): t += .5
        seen.append(t)
        render_at(t, False).save(os.path.join(OUT, f"key_{n}.jpg"), skia.kJPEG, 88)
        render_at(t, True).save(os.path.join(OUT, f"still_{n}.jpg"), skia.kJPEG, 88)
    json.dump([{"n": n, "t": round(t, 2), "beat": f"{b.actor}:{b.action}" + (f"→{b.target}" if b.target else "")} for n, (b, t) in enumerate(zip(pick, seen))],
              open(os.path.join(OUT, "keyframes.json"), "w"), ensure_ascii=False)
    print("لقطات ثابتة:", len(pick)); sys.exit(0)

# ── الصوت: الشيخ + نغمة خفيفة عند تبدّل المشهد ──
SR = 48000
with wave.open(st["voice"]) as w: voice = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
n = int(END * SR) + SR; mix = np.zeros(n, np.float32); mix[:min(n, len(voice))] += voice[:n]
def chime(f, sec=1.4):
    t = np.arange(int(sec * SR)) / SR; return ((np.sin(2 * math.pi * f * t) + .4 * np.sin(2 * math.pi * f * 2.01 * t)) * np.exp(-t * 3)).astype(np.float32)
for s in scenes[1:]:
    a = int((s.t0 - .2) * SR); x = chime(784) * .05; mix[a:a + len(x)] += x[:max(0, n - a)]
a = int((END - OUTRO + .2) * SR); x = chime(523, 2.0) * .08; mix[a:a + len(x)] += x[:max(0, n - a)]
mix = np.clip(mix / max(1., np.abs(mix).max() / .95), -1, 1)
aud = os.path.join(work, "mix.wav")
with wave.open(aud, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix[:int(END * SR)] * 32767).astype(np.int16).tobytes())

if CLIP == ["auto"]:          # مقطع المراجعة: من الملهي إلى بعد لحظة التحول
    te = (TURN.t1 + 1.8) if TURN else 12.; CLIP = [max(.3, te - 16.), te]
t_a, t_b = (float(CLIP[0]), float(CLIP[1])) if CLIP else (0., END)
video = os.path.join(OUT, "clip.mp4" if CLIP else "video.mp4")
kbps = int(min(2600, (CFG["video"]["maxMB"] * 8 * 1024 * .92 / max(1, t_b - t_a)) - 128))
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-ss", f"{t_a:.3f}", "-i", aud, "-c:v", "libx264", "-preset", "medium", "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.4)}k",
                       "-bufsize", f"{kbps * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", video],
                      stdin=subprocess.PIPE)
for f in range(int((t_b - t_a) * FPS)):
    ff.stdin.write(render_at(t_a + f / FPS).tobytes())
ff.stdin.close(); ff.wait()
if not CLIP:     # فحص ذاتي كل نصف ثانية: أشياء مكررة، تراكب الشخصيات، إطار فارغ
    qa = []
    for k in range(int(END * 2)):
        t = k / 2.
        if t > END - OUTRO: break
        img = render_at(t, False); arr = np.frombuffer(img.tobytes(), np.uint8).reshape(H, W, 4)[:GROUND, :, :3]
        if arr.std() < 8: qa.append(f"{t:.1f}s: blank frame")
        sc_ = scenes[max(0, next((i for i, s_ in enumerate(scenes) if t < s_.t1), len(scenes) - 1))]
        kinds = [pp.kind for _, pp in sc_.floor] + [pp.kind for ch in sc_.cast.values() for pp in ch.hold.values()]
        for kd in set(kinds):
            if kinds.count(kd) > 1 and kd in ("phone", "meal"): qa.append(f"{t:.1f}s: {kinds.count(kd)} x {kd}")
        cs = sorted(sc_.cast.values(), key=lambda q: q.x)
        for a_, b_ in zip(cs, cs[1:]):
            busy = any(bb.action in ("hug", "kiss_head", "pat_head", "tug", "give", "help_up") and sc_.cast.get(bb.target) in (a_, b_) and bb.t0 <= t <= bb.t1 for bb in sc_.beats)
            if not busy and b_.x - a_.x < 420 * .28: qa.append(f"{t:.1f}s: {a_.id}/{b_.id} overlap")
    json.dump(qa, open(os.path.join(OUT, "qa.json"), "w"), ensure_ascii=False, indent=1)
    print("الفحص الذاتي:", len(qa), "ملاحظة", qa[:8])
if ff.returncode: sys.exit("FFmpeg فشل")
if not CLIP:
    b0 = scenes[0].beats[0] if scenes[0].beats else None
    render_at((b0.t0 + b0.t1) / 2 if b0 else 2.).save(os.path.join(OUT, "cover.jpg"), skia.kJPEG, 88)
    json.dump({"style": "cast", "scenes": len(scenes)}, open(os.path.join(OUT, "layout.json"), "w"))
print("التركيب:", round(os.path.getsize(video) / 1048576, 1), "ميغا،", round(t_b - t_a, 1), "ث")

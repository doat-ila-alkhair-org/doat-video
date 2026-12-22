"""غرفة التركيب (طريق الموشن): يقرأ storyboard.json (معاني حركة مربوطة بكلمات الشيخ) ويرسم فضاءً ثلاثي الأبعاد بكاميرا تغوص وتبتعد،
أنوارًا وخيوطًا وشرارات، والكتابة كلمة بكلمة مع قراءة الشيخ والكلمة المفتاح تضوي. صوت الشيخ وحده. كل شيء مرسوم بالكود.
python3 rooms/motion/render.py work out [--stills] [--clip a b]"""
import json, math, os, random, re, subprocess, sys, wave
import numpy as np, skia, uharfbuzz as hb
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from meanings import MEANINGS

W, H = 1080, 1920; FPS = 30; SH = 1300                    # الصورة فوق صندوق الكتابة
work, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
STILLS = "--stills" in sys.argv; CLIP = sys.argv[sys.argv.index("--clip") + 1: sys.argv.index("--clip") + 3] if "--clip" in sys.argv else None
st = json.load(open(os.path.join(work, "story.json"))); SB = json.load(open(os.path.join(work, "storyboard.json")))
WORDS = [w for s in st["sentences"] for w in s["words"]]; VOICE_END = st["durationMs"] / 1000.
HOLD, OUTRO = 2.6, 2.2; END = VOICE_END + HOLD + OUTRO - .4
def wt(k): return WORDS[min(max(0, k), len(WORDS) - 1)]["t"] / 1000.

def col(r, g, b, a=255): return (a << 24) | (r << 16) | (g << 8) | b
GOLD, GOLD_L, CREAM, GREEN_D = col(215, 170, 80), col(243, 213, 138), col(248, 244, 233), col(4, 34, 28)
COLD = col(140, 200, 255); DARK = col(30, 20, 40)
def cl(x): return max(0., min(1., x))
def ss(x): x = cl(x); return x * x * (3 - 2 * x)
def P(c, a=1., **kw):
    q = skia.Paint(AntiAlias=True, Color=c, **kw); q.setAlphaf(cl(a)); return q
def glow(c, a, sigma):
    q = P(c, a); q.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, max(.5, sigma))); return q

# ── الإيقاع: كل معنى يبدأ عند كلمته ──
from common import norm, sim
NW = [norm(w["w"]) for w in WORDS]
def at_word(ph):
    q = [norm(x) for x in str(ph).split() if norm(x)][:3]
    best, k0 = 0, 0
    for k in range(len(NW)):
        s_ = sum(sim(a, b) for a, b in zip(q, NW[k:k + len(q)])) / max(1, len(q))
        if s_ > best: best, k0 = s_, k
    return k0
BEATS = []
for b in SB["beats"]:
    b = dict(b); b["t"] = wt(at_word(b["at"])) if b.get("at") else 0.; BEATS.append(b)
BEATS.sort(key=lambda b: b["t"])
for i, b in enumerate(BEATS): b["t1"] = BEATS[i + 1]["t"] if i + 1 < len(BEATS) else VOICE_END + HOLD
def since(meaning, subj=None, t=0.):
    """كم مرّ على آخر ظهور لهذا المعنى (وقت البداية والنهاية)، أو None."""
    c = [b for b in BEATS if b["meaning"] == meaning and (subj is None or b.get("subject") == subj) and b["t"] <= t]
    return c[-1] if c else None
def prog(meaning, t, subj=None, dur=None):
    b = since(meaning, subj, t)
    if not b: return 0.
    d = dur or max(.6, b["t1"] - b["t"]); return cl((t - b["t"]) / d)

# ── العالم ثلاثي الأبعاد والكاميرا ──
F = 1000.
rnd = random.Random(7)
STARS = [(rnd.uniform(-3500, 3500), rnd.uniform(-3500, 3500), rnd.uniform(-600, 5000), rnd.random()) for _ in range(520)]
CHILD, PARENT = np.array([0., 170., 0.]), np.array([0., -300., 0.])
NET = []
for i in range(44):     # أسر كثيرة تظهر عند الابتعاد
    x, y, z = rnd.uniform(-1700, 1700), rnd.uniform(-1900, 1900), rnd.uniform(-200, 1400)
    if abs(x) < 420 and abs(y) < 650: x += 900 * (1 if x >= 0 else -1)
    NET.append((np.array([x, y + 170, z]), np.array([x + rnd.uniform(-60, 60), y - 170, z]), rnd.random() < .3))
SPARKS = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(.6, 1.4), rnd.uniform(.5, 1.6), rnd.random()) for _ in range(70)]
GRAINS = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(.2, 1.)) for _ in range(90)]
DARKS = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(.8, 1.3), rnd.uniform(.4, 1.)) for _ in range(40)]

def camera(t):
    """الكاميرا: تقترب ببطء، تغوص، تبتعد بعيدًا، ترجع. كلها من المعاني."""
    cx, cy, cz = 0., -40., -1000.
    cz += 120 * ss(t / 6.)                                         # اقتراب بطيء في البداية
    d = since("dive", None, t)
    if d:
        tgt = CHILD if d.get("subject", "child") == "child" else PARENT
        k = ss((t - d["t"]) / min(2.6, max(1., d["t1"] - d["t"])))
        ty_ = tgt[1] - (150 if since("approach", None, t) else 0)       # الزوج مع بعض في الصورة بعد ما يقرب
        cx += (tgt[0] - cx) * k; cy += (ty_ - cy) * k * .9; cz += (-380 - cz) * k
    p = since("pull_out", None, t)
    if p and (not d or p["t"] > d["t"]):
        k = ss((t - p["t"]) / 2.4); cz = cz + (-2700 - cz) * k; cy += (0 - cy) * k
        nxt = [b for b in BEATS if b["t"] > p["t"] and b["meaning"] in ("dive", "feed_shell", "ignite")]
        if nxt:     # يرجع يغوص للأسرة نفسها
            k2 = ss((t - nxt[0]["t"]) / 1.6); cz = cz + (-560 - cz) * k2; cy += (60 - cy) * k2; cx *= (1 - k2)
    h = since("hold", None, t)
    if h: k = ss((t - h["t"]) / 3.); cz += (-900 - cz) * k * .6
    cx += 18 * math.sin(t * .31); cy += 12 * math.sin(t * .23)     # تنفّس الكاميرا
    return cx, cy, cz

def proj(p, cam):
    cx, cy, cz = cam; dz = p[2] - cz
    if dz < 30: return None
    s = F / dz; return W / 2 + (p[0] - cx) * s, SH * .5 + (p[1] - cy) * s, s

def diamond(c, x, y, r, color, a, core=None, shell=0.):
    d = skia.Path(); d.moveTo(x, y - r * 1.25); d.lineTo(x + r, y); d.lineTo(x, y + r * 1.25); d.lineTo(x - r, y); d.close()
    c.drawPath(d, P(color, a))
    if shell > 0: c.drawPath(d, P(col(222, 180, 96), a * cl(shell), Style=skia.Paint.kStroke_Style, StrokeWidth=r * .28 * shell))
    hpath = skia.Path(); hpath.moveTo(x, y - r * 1.25); hpath.lineTo(x + r, y); hpath.lineTo(x, y); hpath.close()
    c.drawPath(hpath, P(0xFFFFFFFF, a * .35))
    if core is not None:
        k = r * .45; cd = skia.Path(); cd.moveTo(x, y - k * 1.25); cd.lineTo(x + k, y); cd.lineTo(x, y + k * 1.25); cd.lineTo(x - k, y); cd.close()
        c.drawPath(cd, P(col(20, 40, 34) if core < .5 else GOLD_L, a * (abs(core - .5) * 2)))

def state(t):
    S = {}
    pu0 = since("pulse", None, t); dm = since("dim", "child", t)
    rec = ss((t - pu0["t"]) / 1.5) if (pu0 and dm and pu0["t"] > dm["t"]) else 0.       # يرجع يضوي لما يجيه النور
    S["child_a"] = ss(prog("appear", t, "child", 1.2)) * (1 - .55 * ss(prog("dim", t, "child", 1.5)) * (1 - rec))
    S["parent_a"] = ss(prog("appear", t, "parent", 1.2))
    S["thread"] = ss(prog("connect", t, None, 1.0)) * (1 - .8 * ss(prog("thin", t, None, 2.)))
    bf = since("break_free", None, t); ap = since("approach", None, t)
    if bf: S["thread"] = max(S["thread"], .25 + .75 * ss((t - bf["t"]) / 1.4))
    S["distract"] = ss(prog("distract", t, None, 1.4)) * (1 - ss(prog("break_free", t, None, .9)))
    S["scatter"] = prog("break_free", t, None, 1.6)
    S["pull"] = S["distract"]                                     # الوالد يتجرّ بعيد
    S["approach"] = ss(prog("approach", t, None, 1.8))
    pu = since("pulse", None, t); S["pulse_t"] = (t - pu["t"]) if pu else -1
    S["feed"] = ss(prog("feed_shell", t, None, 3.0)); S["ignite"] = ss(prog("ignite", t, None, 1.6))
    S["guard"] = ss(prog("guard", t, None, 2.0)); S["net"] = ss(prog("pull_out", t, None, 2.0))
    if S["ignite"] > 0: S["child_a"] = max(S["child_a"], .7 + .3 * S["ignite"])
    return S

def draw_world(c, t):
    cam = camera(t); S = state(t)
    c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, SH * .45), 1300, [col(10, 70, 56), GREEN_D], [0, 1])))
    for (x, y, z, k) in STARS:                                   # فضاء عميق يتحرك مع الكاميرا (عمق)
        pr = proj((x, y + 40 * math.sin(t * .1 + k * 6), z), cam)
        if not pr or not (-20 < pr[0] < W + 20 and -20 < pr[1] < SH + 20): continue
        c.drawCircle(pr[0], pr[1], max(.6, 2.6 * pr[2]), P(GOLD_L if k > .7 else CREAM, (.25 + .5 * k) * min(1, pr[2] * 2.5)))
    # المجتمع: أسر كثيرة، خيوط قليلة مضوية وأخرى مطفية
    if S["net"] > 0:
        for a_, b_, lit in NET:
            pa, pb = proj(a_, cam), proj(b_, cam)
            if not pa or not pb: continue
            al = S["net"] * min(1, pa[2] * 3)
            c.drawLine(pa[0], pa[1], pb[0], pb[1], P(GOLD if lit else col(90, 110, 100), al * (.8 if lit else .35), Style=skia.Paint.kStroke_Style, StrokeWidth=max(1, 6 * pa[2]),
                                                     PathEffect=None if lit else skia.DashPathEffect.Make([8, 10], 0)))
            for pp, cc_, r in ((pa, GOLD_L if lit else col(140, 150, 130), 30), (pb, CREAM if lit else col(120, 130, 120), 40)):
                c.drawCircle(pp[0], pp[1], r * pp[2] * 2.6, glow(cc_, al * (.65 if lit else .12), r * pp[2] * 1.2))
                diamond(c, pp[0], pp[1], r * pp[2], cc_, al * (1 if lit else .5))
    # الوالد يتجرّ نحو الشرارات، ثم يرجع ويقرب
    par = PARENT + np.array([170 * S["pull"], -60 * S["pull"], 0]) * (1 - S["approach"]) + np.array([0, 210, 0]) * S["approach"]
    pc, pp = proj(CHILD, cam), proj(par, cam)
    # الخيط الذهبي بين النورين
    if pc and pp and S["thread"] > 0:
        mx, my = (pc[0] + pp[0]) / 2 + 60 * pc[2] * math.sin(t * .8), (pc[1] + pp[1]) / 2
        th = skia.Path(); th.moveTo(*pp[:2]); th.quadTo(mx + 80 * pc[2], my, *pc[:2])
        flick = .6 + .4 * math.sin(t * 23) if S["thread"] < .45 else 1.
        c.drawPath(th, glow(GOLD_L, .35 * S["thread"] * flick, 8 * pc[2]))
        c.drawPath(th, P(GOLD, S["thread"] * flick, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.2, (2 + 7 * S["thread"]) * pc[2]), StrokeCap=skia.Paint.kRound_Cap))
        if S["pulse_t"] >= 0:                                      # نور يمشي في الخيط من الوالد للولد
            for k in range(3):
                u = ((S["pulse_t"] * .7 - k * .33) % 1.)
                qx = (1 - u) ** 2 * pp[0] + 2 * (1 - u) * u * (mx + 80 * pc[2]) + u * u * pc[0]; qy = (1 - u) ** 2 * pp[1] + 2 * (1 - u) * u * my + u * u * pc[1]
                c.drawCircle(qx, qy, 26 * pc[2], glow(col(255, 240, 200), .9, 10 * pc[2])); c.drawCircle(qx, qy, 9 * pc[2], P(col(255, 248, 225)))
    # الشرارات الباردة (الشاشات) تدور حول الوالد وتجرّه
    if pp and (S["distract"] > 0 or 0 < S["scatter"] < 1):
        for (a0, rr, sp, k) in SPARKS:
            ang = a0 + t * sp * 1.4; R = (150 + 90 * rr) * (1 + 6 * S["scatter"] ** 1.5)
            x = par[0] + math.cos(ang) * R; y = par[1] + math.sin(ang) * R * .7; z = par[2] + math.sin(ang * 1.3) * 120
            pr = proj((x, y, z), cam)
            if not pr: continue
            a = (S["distract"] if S["scatter"] == 0 else (1 - S["scatter"])) * (.5 + .5 * k)
            w_, h_ = 7 * pr[2], 12 * pr[2]          # شاشات صغيرة حادة مع وهج بارد خفيف وذيل حركة
            tx_, ty_ = -math.sin(ang) * 26 * pr[2], math.cos(ang) * 18 * pr[2]
            c.drawLine(pr[0], pr[1], pr[0] - tx_, pr[1] - ty_, P(COLD, a * .35, Style=skia.Paint.kStroke_Style, StrokeWidth=3 * pr[2], StrokeCap=skia.Paint.kRound_Cap))
            c.drawCircle(pr[0], pr[1], 22 * pr[2], glow(COLD, a * .3, 9 * pr[2]))
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(pr[0] - w_, pr[1] - h_, pr[0] + w_, pr[1] + h_), 2.5 * pr[2], 2.5 * pr[2]), P(col(210, 235, 255), a))
    # الحبوب (الأكل) تملأ القشرة فقط
    if pc and 0 < S["feed"]:
        for (a0, k) in GRAINS:
            u = cl(S["feed"] * 1.6 - k * .6)
            if u <= 0 or u >= 1: continue
            R = (900 * (1 - u) + 60) * pc[2]; ang = a0 + u * 2
            c.drawCircle(pc[0] + math.cos(ang) * R, pc[1] + math.sin(ang) * R, 7 * pc[2], P(col(222, 180, 96), .9))
    # التحديات: نقاط داكنة تدور، وحلقة النور تمنعها
    if pc and S["guard"] > 0:
        for (a0, rr, k) in DARKS:
            ang = a0 + t * .9 * k; R = (260 + 120 * rr) * pc[2] * (1 + .25 * math.sin(t * 3 + a0))
            c.drawCircle(pc[0] + math.cos(ang) * R * 1.3, pc[1] + math.sin(ang) * R, 9 * pc[2], P(DARK, .8 * S["guard"]))
        c.drawCircle(pc[0], pc[1], 220 * pc[2], P(GOLD_L, .55 * S["guard"], Style=skia.Paint.kStroke_Style, StrokeWidth=6 * pc[2]))
        c.drawCircle(pc[0], pc[1], 220 * pc[2], glow(GOLD_L, .25 * S["guard"], 30 * pc[2]))
    # الوالد: نور كريمي
    if pp and S["parent_a"] > 0:
        r = 62 * pp[2]
        c.drawCircle(pp[0], pp[1], r * 3, glow(CREAM, .35 * S["parent_a"], r))
        diamond(c, pp[0], pp[1], r, CREAM, S["parent_a"])
    # الولد: المعيّن الذهبي (القلب)، قشرته تتعبّى بالأكل، وقلبه يشعل
    if pc and S["child_a"] > 0:
        r = 46 * pc[2] * (1 + .06 * math.sin(t * 2.3))
        c.drawCircle(pc[0], pc[1], r * 3.2, glow(GOLD_L, (.25 + .5 * S["ignite"]) * S["child_a"], r * (1 + S["ignite"])))
        core = None
        if S["feed"] > 0 or S["ignite"] > 0: core = .5 - .5 * S["feed"] * (1 - S["ignite"]) + .5 * S["ignite"]
        diamond(c, pc[0], pc[1], r, GOLD, S["child_a"], core=core, shell=S["feed"] * (1 - S["ignite"]))
        if S["ignite"] > 0:                                         # أشعة من الداخل
            for k in range(12):
                ang = k * math.pi / 6 + t * .2; L = r * (2 + 4 * S["ignite"])
                c.drawLine(pc[0] + math.cos(ang) * r * 1.3, pc[1] + math.sin(ang) * r * 1.3, pc[0] + math.cos(ang) * L, pc[1] + math.sin(ang) * L,
                           P(GOLD_L, .5 * S["ignite"], Style=skia.Paint.kStroke_Style, StrokeWidth=4 * pc[2], StrokeCap=skia.Paint.kRound_Cap))
    # تظليل الأطراف
    c.drawRect(skia.Rect(0, 0, W, SH), skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, SH * .5), 950, [0x00000000, 0x88000000], [.55, 1.])))

# ── الكتابة مع الكلمة المفتاح ──
FD = os.path.join(ROOT, "fonts")
class Face:
    def __init__(self, path):
        blob = hb.Blob.from_file_path(path); face = hb.Face(blob); self.hb = hb.Font(face); self.upem = face.upem; self.tf = skia.Typeface.MakeFromFile(path)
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
CUT = re.compile(r"ـ[،,.؟!]*$")
KEYS = {at_word(k) for k in SB.get("keywords", [])}
def groups():
    gs, cur, cw = [], [], 0
    for i, w in enumerate(WORDS):
        if CUT.search(w["w"]): continue
        b = AMIRI.blob(CLEAN(w["w"]), 64)[1] + 20; cur.append((i, w)); cw += b
        if cw > 1600 or (w["w"].endswith((".", "؟", "،")) and cw > 800): gs.append(cur); cur, cw = [], 0
    if cur: gs.append(cur)
    return gs
GROUPS = groups(); BOX = (60, 1420, W - 60, 1700)
def caption(c, t):
    ms = t * 1000; g = next((gr for gr in GROUPS if ms < gr[-1][1]["e"] + 220), None)
    if g is None or ms < g[0][1]["t"] - 300: return
    size = 64; sp = 20; a0 = cl((ms - g[0][1]["t"] + 300) / 250)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(*BOX), 34, 34), P(col(4, 30, 24), .9 * a0))
    rows, cur, cw = [], [], 0
    for i, w in g:
        bl = AMIRI.blob(CLEAN(w["w"]), size)
        if cur and cw + bl[1] > BOX[2] - BOX[0] - 80: rows.append((cur, cw)); cur, cw = [], 0
        cur.append((i, w, bl)); cw += bl[1] + sp
    rows.append((cur, cw)); y = (BOX[1] + BOX[3]) / 2 - (len(rows) - 1) * size * .7 + size * .3
    for row, rw in rows:
        x = W / 2 + (rw - sp) / 2
        for i, w, (blob, wd) in row:
            said = ms >= w["t"]; now = w["t"] <= ms < max(w["e"], w["t"] + 220); key = i in KEYS and said
            if key:     # الكلمة المفتاح تضوي وتبقى ذهبية
                k = cl((ms - w["t"]) / 250)
                c.drawRoundRect(skia.Rect(x - wd - 10, y - size * .95, x + 10, y + size * .35), 18, 18, glow(GOLD, .45 * k * (1.4 if now else 1), 12))
            colr = (GOLD_L if key or now else (CREAM if said else col(150, 170, 160)))
            c.drawTextBlob(blob, x - wd, y, P(colr, a0 * (1 if said else .5)))
            x -= wd + sp
        y += size * 1.4

HEAD = PLEX6.blob("دُعاة إلى الخير", 36); _lt = digits(re.sub(r"[.·:;]", "", st["lesson"])).strip()
SUB = PLEX6.blob((_lt if _lt.startswith("درس") else "من درس " + _lt)[:44], 28); SHEIKH = PLEX6.blob(st["sheikh"][:40], 28)
def chrome(c):
    c.drawRect(skia.Rect(0, SH, W, H), P(GREEN_D))
    c.drawRect(skia.Rect(0, SH - 60, W, SH + 1), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, SH - 60), (0, SH)], [0x00000000, GREEN_D])))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(W / 2 - HEAD[1] / 2 - 34, 72, W / 2 + HEAD[1] / 2 + 34, 140), 34, 34), P(col(4, 30, 24), .8))
    c.drawTextBlob(HEAD[0], W / 2 - HEAD[1] / 2, 118, P(GOLD_L))
    c.drawTextBlob(SUB[0], W / 2 - SUB[1] / 2, 1790, P(CREAM, .85)); c.drawTextBlob(SHEIKH[0], W / 2 - SHEIKH[1] / 2, 1836, P(GOLD_L, .8))
def outro(c, t):
    k = ss((t - (END - OUTRO)) / .6); c.drawPaint(P(CREAM, k))
    if k < .05: return
    for txt, fs, yy, colr, face in (("دُعاة إلى الخير", 110, 900, col(0, 79, 67), AMIRI), ("اسمع الدرس كاملًا في منصة دعاة إلى الخير", 34, 1010, col(120, 90, 40), PLEX6)):
        b, wd = face.blob(txt, fs); c.drawTextBlob(b, W / 2 - wd / 2, yy, P(colr, k))
    diamond(c, W / 2, 700, 46, GOLD, k)

surf = skia.Surface(W, H)
def render_at(t, captions=True):
    c = surf.getCanvas(); c.clear(0xFF000000)
    c.save(); c.clipRect(skia.Rect(0, 0, W, SH)); draw_world(c, min(t, VOICE_END + HOLD)); c.restore()
    chrome(c)
    if captions: caption(c, t)
    if t > END - OUTRO: outro(c, t)
    return surf.makeImageSnapshot()

if STILLS:
    ts = SB.get("stills") or [b["t"] + .8 for b in BEATS[:: max(1, len(BEATS) // 6)]][:6]
    for n, t in enumerate(ts[:6]):
        render_at(t).save(os.path.join(OUT, f"still_{n}.jpg"), skia.kJPEG, 90); render_at(t, False).save(os.path.join(OUT, f"key_{n}.jpg"), skia.kJPEG, 88)
    print("لقطات ثابتة:", len(ts[:6])); sys.exit(0)

SR = 48000
with wave.open(st["voice"]) as w: voice = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
n = int(END * SR) + SR; mix = np.zeros(n, np.float32); mix[:min(n, len(voice))] += voice[:n]
def tone(f, sec, amp, decay=3.):
    tt = np.arange(int(sec * SR)) / SR; return ((np.sin(2 * math.pi * f * tt) + .3 * np.sin(2 * math.pi * f * 2.01 * tt)) * np.exp(-tt * decay) * amp).astype(np.float32)
for b in BEATS:       # نغمة ناعمة على كل معنى (تحت صوت الشيخ)
    f = {"ignite": 659, "break_free": 587, "dive": 440, "pull_out": 392, "pulse": 784}.get(b["meaning"])
    if f: a = int(b["t"] * SR); x = tone(f, 1.6, .045); mix[a:a + len(x)] += x[:max(0, n - a)]
mix = np.clip(mix / max(1., np.abs(mix).max() / .95), -1, 1); aud = os.path.join(work, "mix_motion.wav")
with wave.open(aud, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix[:int(END * SR)] * 32767).astype(np.int16).tobytes())
t_a, t_b = (float(CLIP[0]), float(CLIP[1])) if CLIP else (0., END)
video = os.path.join(OUT, "clip.mp4" if CLIP else "video.mp4"); kbps = int(min(3000, 17.5 * 8 * 1024 * .92 / max(1, t_b - t_a) - 128))
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-ss", f"{t_a:.3f}", "-i", aud,
                       "-c:v", "libx264", "-preset", "medium", "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.4)}k", "-bufsize", f"{kbps * 2}k", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", video], stdin=subprocess.PIPE)
for f_ in range(int((t_b - t_a) * FPS)): ff.stdin.write(render_at(t_a + f_ / FPS).tobytes())
ff.stdin.close(); ff.wait(); print("التركيب:", round(os.path.getsize(video) / 1048576, 1), "ميغا،", round(t_b - t_a, 1), "ث")

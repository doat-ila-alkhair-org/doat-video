"""غرفة ٥ — التركيب: صوت الشيخ وحده، مشهد لكل جملة بحركة كاميرا من الوصفة، انتقال الوصفة بين الجمل،
والكتابة تتحرك كلمة بكلمة مع قراءة الشيخ. مؤثرات خفيفة جدًا تنخفض حين يتكلم، بلا موسيقى. أقل من 18 ميغا.
python3 rooms/assemble.py work out            → out/video.mp4 و out/cover.jpg
python3 rooms/assemble.py work out --stills   → out/still_<i>.jpg (صور للمعاينة قبل الصنع الكامل)"""
import json, math, os, random, re, subprocess, sys, wave
import numpy as np, skia, uharfbuzz as hb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm import CFG

work, OUT = sys.argv[1], sys.argv[2]; STILLS = "--stills" in sys.argv
os.makedirs(OUT, exist_ok=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = json.load(open(os.path.join(work, "story.json")))
SC = json.load(open(os.path.join(work, "scenes.json")))["scenes"]
STY = json.load(open(os.path.join(ROOT, "styles", st["style"] + ".json")))
V = CFG["video"]; W, H, FPS = 1080, 1920, V["fps"]
GOLD = 0xFFD7AA50; GOLD_L = 0xFFF3D58A; EMER = 0xFF004F43; CREAM = 0xFFF8F4E9; WHITE = 0xFFFFFFFF


# ═════════ أدوات ═════════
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
FD = os.path.join(ROOT, "fonts")
FONTS = {"amiri": Face(f"{FD}/amiri-arabic-700-normal.ttf"), "plex": Face(f"{FD}/ibm-plex-sans-arabic-arabic-700-normal.ttf")}
PLEX6 = Face(f"{FD}/ibm-plex-sans-arabic-arabic-600-normal.ttf")

def cl(t): return max(0., min(1., t))
def ease(t): t = cl(t); return 1 - (1 - t) ** 3
def inout(t): t = cl(t); return t * t * t * (t * (t * 6 - 15) + 10)
def lerp(a, b, t): return a + (b - a) * t
def paint(color, alpha=1.0, **kw):
    p = skia.Paint(AntiAlias=True, Color=color, **kw); p.setAlphaf(cl(alpha) * ((color >> 24) & 255) / 255); return p
def blurp(color, sigma, alpha):
    p = paint(color, alpha); p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma)); return p
CLEAN = lambda x: digits(re.sub(r"[.…«»\"!:;()\[\]a-zA-Z]", "", x.replace("?", "؟").replace(",", "،")).strip() or x)


# ═════════ المشاهد والزمن: لقطات لكل جملة، وحركة عمق (طبقات) من خريطة العمق ═════════
import cv2
S = st["sentences"]; N = len(S); END = st["durationMs"]
TR = 520                                    # انتقال بين الجمل
bounds = [0] + [(S[i]["endMs"] + S[i + 1]["startMs"]) / 2 for i in range(N - 1)] + [END]
OUTRO = 1300
SHOTS_META = {(m["i"], m["j"]): m for m in json.load(open(os.path.join(work, "scenes.json"))).get("shots", []) if m}
M = 1.16                                    # هامش للحركة
class Shot:
    def __init__(self, i, j, sh, t0, t1):
        self.i, self.j, self.t0, self.t1 = i, j, t0, t1
        self.cam = sh.get("camera") or "push_in"; self.fx = sh.get("effect") or "none"
        m = SHOTS_META.get((i, j)); self.img = None
        if m and os.path.exists(m["file"]):
            im = cv2.imread(m["file"]); dp = cv2.imread(m.get("depth", ""), cv2.IMREAD_GRAYSCALE) if m.get("depth") else None
            k = max(W * M / im.shape[1], H * M / im.shape[0]); sw, sh_ = int(im.shape[1] * k), int(im.shape[0] * k)
            self.img = cv2.cvtColor(cv2.resize(im, (sw, sh_), interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2BGRA)
            d = cv2.resize(dp, (sw, sh_)) if dp is not None else np.tile(np.linspace(0, 255, sh_, dtype=np.uint8)[:, None], (1, sw))
            self.depth = d.astype(np.float32) / 255.
            g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 25)
            yy, xx = np.unravel_index(int(np.argmax(g)), g.shape)    # أسطع نقطة (للهب)
            self.hot = (xx * k, yy * k)
        rnd = random.Random(i * 13 + j); self.dir = rnd.choice([-1, 1]); self.zoom = 1.0; self.off = (0., 0.)
MAXSHOT = CFG["motion"].get("maxShotMs", 3800)
CUTCAM = ["push_in", "pan", "pull_out", "rise"]
SH = []
for i, s in enumerate(S):
    shots = s.get("shots") or [{"camera": s.get("motion"), "effect": "none", "startMs": s["startMs"]}]
    starts = [bounds[i]] + [x["startMs"] for x in shots[1:]] + [bounds[i + 1]]
    row = []
    for j, sh in enumerate(shots):
        t0, t1 = starts[j], starts[j + 1]; n = max(1, round((t1 - t0) / MAXSHOT))
        for q in range(n):                     # لقطة طويلة: «قطع داخلي» على نفس الصورة بتأطير أقرب وحركة أخرى
            x = Shot(i, j, sh, t0 + (t1 - t0) * q / n, t0 + (t1 - t0) * (q + 1) / n)
            if q:
                x.cam = CUTCAM[(CUTCAM.index(x.cam) + q) % 4] if x.cam in CUTCAM else "push_in"
                x.zoom = 1.18 + .06 * (q % 2); x.off = ((-1) ** q * .18, (.12 if q % 2 else -.1))
            row.append(x)
    SH.append(row)

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
def warp(sh, u):
    """إطار اللقطة عند التقدم u: تقريب/تحريك + اختلاف المنظر حسب العمق (القريب يتحرك أكثر)."""
    Hs, Ws = sh.img.shape[:2]; e = inout(u)
    z, px, py, par = 1.0, 0., 0., 0.
    if sh.cam == "push_in": z = lerp(1.0, 1.10, e); par = lerp(-1, 1, e)
    elif sh.cam == "pull_out": z = lerp(1.10, 1.0, e); par = lerp(1, -1, e)
    elif sh.cam == "pan": px = lerp(-1, 1, e) * sh.dir * W * (M - 1) * .42; par = lerp(-1, 1, e) * sh.dir
    elif sh.cam == "rise": py = lerp(1, -1, e) * H * (M - 1) * .42; par = lerp(-1, 1, e)
    z *= sh.zoom
    cx = Ws / 2 + px + sh.off[0] * (Ws - W / z) ; cy = Hs / 2 + py + sh.off[1] * (Hs - H / z)
    mx = cx + (XX - W / 2) / z; my = cy + (YY - H / 2) / z
    d = cv2.remap(sh.depth, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    dolly = 1 + .05 * (d - .5) * (z - 1) * 10                     # القريب يكبر أسرع
    mx = cx + (XX - W / 2) / (z * dolly) - d * par * 34 * (1 if sh.cam != "rise" else 0)
    my = cy + (YY - H / 2) / (z * dolly) - d * par * 26 * (1 if sh.cam == "rise" else .35)
    out = cv2.remap(sh.img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return out, (z, cx, cy)

def to_skia(arr): return skia.Image.fromarray(np.ascontiguousarray(arr), colorType=skia.kBGRA_8888_ColorType)

def shot_at(i, ms):
    for sh in SH[i]:
        if ms < sh.t1: return sh
    return SH[i][-1]

def draw_shot(c, sh, ms, alpha=1.):
    if sh.img is None: c.drawPaint(paint(EMER, alpha)); return
    u = (ms - sh.t0) / max(1, sh.t1 - sh.t0)
    arr, cam = warp(sh, cl(u))
    p = skia.Paint(); p.setAlphaf(alpha); c.drawImage(to_skia(arr), 0, 0, skia.SamplingOptions(), p)
    effect(c, sh, ms, cam, alpha)

def draw_scene(c, i, ms, alpha=1.):
    """الجملة i عند الزمن ms: اللقطة الحالية، ومزج قصير (300ms) مع اللقطة السابقة داخل الجملة."""
    ms = max(bounds[i], min(bounds[i + 1] - 1, ms))
    sh = shot_at(i, ms); draw_shot(c, sh, ms, alpha)
    k_ = SH[i].index(sh)
    if k_ > 0 and ms - sh.t0 < 260:
        prev = SH[i][k_ - 1]; k = (ms - sh.t0) / 260.
        c.saveLayerAlpha(None, int(255 * (1 - ease(k)) * alpha)); draw_shot(c, prev, ms); c.restore()


# ═════════ مؤثرات مرسومة بالكود تقوّي المعنى ═════════
_r = np.random.default_rng(3); _y, _x = np.mgrid[0:H // 2, 0:W // 2].astype(np.float32)
FOG = sum(_r.random() * np.sin(2 * math.pi * k * _x / (W // 2) + _r.random() * 6.28) * np.sin(math.pi * (k % 3 + 1) * _y / (H // 2) + _r.random() * 6.28)
          for k in range(1, 6))                         # دوري أفقيًا: بلا خط عند التكرار
FOG = (FOG - FOG.min()) / (FOG.max() - FOG.min()) * np.clip(np.sin(np.linspace(0, math.pi, H // 2, dtype=np.float32)), 0, 1)[:, None] ** 1.5
FOGI = to_skia(cv2.merge([np.full_like(FOG, 235), np.full_like(FOG, 240), np.full_like(FOG, 245), np.clip(FOG * 255, 0, 255)]).astype(np.uint8))
def effect(c, sh, ms, cam, a=1.):
    fx = sh.fx; t = ms / 1000.; rnd = random.Random(sh.i * 31 + sh.j)
    if fx == "drops":
        for k in range(46):
            x0 = rnd.random() * W; sp = 700 + rnd.random() * 700; L = 26 + rnd.random() * 46; ph = rnd.random()
            y = ((t * sp + ph * H * 1.3) % (H * 1.3)) - H * .15; x = x0 + math.sin(t + k) * 4
            pa = paint(0xFFE8F4FF, (.35 + .35 * rnd.random()) * a, Style=skia.Paint.kStroke_Style, StrokeWidth=2.6 + rnd.random() * 1.8)
            c.drawLine(x, y, x - 3, y - L, pa); c.drawCircle(x, y, 2.6, paint(0xFFFFFFFF, .5 * a))
    elif fx == "flame" and sh.img is not None:
        z, cx, cy = cam; hx = (sh.hot[0] - cx) * z + W / 2; hy = (sh.hot[1] - cy) * z + H / 2
        fl = .75 + .25 * math.sin(t * 13) * math.sin(t * 7.3 + 1) + .08 * math.sin(t * 31)
        c.drawCircle(hx, hy, 260 * fl, blurp(0xFFFFB347, 120, .35 * a)); c.drawCircle(hx, hy, 90 * fl, blurp(0xFFFFE6A0, 40, .55 * a))
        f = skia.Path(); h_ = 70 * fl; w_ = 24
        f.moveTo(hx, hy - h_); f.cubicTo(hx + w_, hy - h_ * .45, hx + w_ * .9, hy, hx, hy + 8)
        f.cubicTo(hx - w_ * .9, hy, hx - w_, hy - h_ * .45, hx, hy - h_)
        c.drawPath(f, blurp(0xFFFFF2C0, 6, .85 * a))
    elif fx == "rays":
        c.save(); c.translate(W * (.5 + .2 * sh.dir), -120); c.rotate(math.sin(t * .4) * 4)
        for k in range(7):
            ang = -30 + k * 10 + rnd.random() * 4; c.save(); c.rotate(ang)
            sh_ = skia.GradientShader.MakeLinear([(0, 0), (0, H * 1.2)], [0x66FFE7A8, 0x00FFE7A8])
            pa = skia.Paint(Shader=sh_, AntiAlias=True); pa.setAlphaf((.35 + .25 * math.sin(t * 1.3 + k)) * a)
            pa.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 18)); c.drawRect(skia.Rect(-28, 0, 28, H * 1.2), pa); c.restore()
        c.restore()
    elif fx == "mist":
        for k, (spd, al) in enumerate(((22, .32), (-14, .22))):
            x = (t * spd) % W; p = skia.Paint(); p.setAlphaf(al * a)
            for dx in (-W, 0, W):
                c.drawImageRect(FOGI, skia.Rect(x + dx, H * (.35 + .2 * k), x + dx + W, H * (.95 + .2 * k)), skia.SamplingOptions(skia.FilterMode.kLinear), p)
    elif fx == "stars":
        for k in range(90):
            x = rnd.random() * W; y = rnd.random() * H * .55; tw = .5 + .5 * math.sin(t * (1 + rnd.random() * 3) + k)
            c.drawCircle(x, y, 1.2 + 2 * rnd.random(), paint(0xFFFFF6DC, tw * .8 * a))
    elif fx == "embers":
        for k in range(55):
            x0 = rnd.random() * W; sp = 90 + rnd.random() * 160; ph = rnd.random()
            y = H - ((t * sp + ph * H) % H); x = x0 + math.sin(t * 1.7 + k) * 24
            c.drawCircle(x, y, 3.2, blurp(0xFFFF9A3C, 3, (.4 + .5 * rnd.random()) * a))
    elif fx == "ripples":
        cx, cy = W / 2, H * .66
        for k in range(4):
            r = ((t * 120 + k * 140) % 560)
            c.drawOval(skia.Rect(cx - r, cy - r * .28, cx + r, cy + r * .28),
                       paint(0xFFFFF2D0, (1 - r / 560) * .45 * a, Style=skia.Paint.kStroke_Style, StrokeWidth=2.5))


# طبقة أمامية: غبار ذهبي يتحرك بسرعات مختلفة (عمق)
PART = [(random.Random(k).random() * W, random.Random(k + 99).random() * H, .4 + random.Random(k + 7).random() * 1.6,
         random.Random(k + 3).random()) for k in range(70)]
def particles(c, ms):
    kind = STY.get("particles", "gold_dust")
    for x0, y0, d, ph in PART:
        y = (y0 - ms * .018 * d) % (H + 40) - 20; x = x0 + math.sin(ms / 1400 * d + ph * 6) * 18 * d
        a = (.25 + .35 * math.sin(ms / 700 + ph * 9) ** 2) * (.6 if kind == "light_motes" else 1)
        r = (1.4 if kind == "sparks" else 2.2) * d
        c.drawCircle(x, y, r * 2.4, blurp(GOLD_L, r * 1.6, a * .5)); c.drawCircle(x, y, r * .7, paint(GOLD_L, a))

VIGN = skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, H * .46), 1250, [0x00000000, 0x00000000, 0xB0000000], [0, .5, 1]))
SHADE = skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, H * .45), (0, H)], [0x00000000, 0x99021C16, 0xE6021C16], [0, .45, 1]))

def frame_arch(c):
    if STY.get("frame") != "arch": return
    path = skia.Path(); m = 46
    path.moveTo(m, H - m); path.lineTo(m, 520); path.cubicTo(m, 230, W / 2 - 120, 120, W / 2, 70)
    path.cubicTo(W / 2 + 120, 120, W - m, 230, W - m, 520); path.lineTo(W - m, H - m); path.close()
    c.drawPath(path, paint(GOLD, .85, Style=skia.Paint.kStroke_Style, StrokeWidth=4))


def transition(c, i, k, ms):
    """k: 0..1 عبر الحد بين الجملة i والجملة i+1"""
    kind = STY["transition"]
    if kind == "dot_iris":
        cx, cy = W / 2, H * .44
        if k < .5:   # النقطة تولد وتكبر فوق المشهد الحالي
            draw_scene(c, i, ms)
            r = lerp(6, 46, ease(k * 2))
            c.drawCircle(cx, cy, r * 3, blurp(GOLD_L, r, .55)); c.drawCircle(cx, cy, r, paint(GOLD))
        else:        # تفتح كعدسة على المشهد التالي
            draw_scene(c, i, ms)
            r = lerp(46, math.hypot(W, H), ease((k - .5) * 2) ** 1.4)
            c.save(); p = skia.Path(); p.addCircle(cx, cy, r); c.clipPath(p, doAntiAlias=True)
            draw_scene(c, i + 1, ms); c.restore()
            c.drawCircle(cx, cy, r, paint(GOLD, 1 - ease((k - .5) * 2), Style=skia.Paint.kStroke_Style, StrokeWidth=10))
    elif kind == "page_slide":
        e = inout(k); draw_scene(c, i, ms)
        c.save(); c.translate(-W * (1 - e), 0)
        c.drawRect(skia.Rect(W - 30, 0, W + 30, H), blurp(0xFF000000, 25, .5 * (1 - e)))
        c.clipRect(skia.Rect(0, 0, W, H)); draw_scene(c, i + 1, ms); c.restore()
    else:            # light_sweep
        draw_scene(c, i if k < .5 else i + 1, ms)
        x = lerp(-W * .6, W * 1.6, inout(k)); a = 1 - abs(k - .5) * 2
        sh = skia.GradientShader.MakeLinear([(x - 380, 0), (x + 380, H * .3)], [0x00FFFFFF, 0xFFFFF3D0, 0x00FFFFFF])
        p = skia.Paint(Shader=sh); p.setAlphaf(.85 * a); c.drawPaint(p)
        c.drawPaint(paint(0xFFFFF6E0, .55 * max(0, 1 - abs(k - .5) * 6)))


# ═════════ الكتابة كلمة بكلمة ═════════
CAP = STY["caption"]; FACE = FONTS.get(CAP["font"], FONTS["amiri"])
def chunks(words, n):
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= n or w["w"].endswith((".", "؟", "!", "،", ":")) and len(cur) >= max(2, n - 2): out.append(cur); cur = []
    if cur:
        if out and len(cur) <= 1 and len(out[-1]) < n + 1: out[-1] += cur
        else: out.append(cur)
    return out
CH = [chunks(s["words"], CAP["maxWords"]) for s in S]

def caption(c, i, ms):
    s = S[i]; groups = CH[i]
    g = next((gr for gr in groups if ms < gr[-1]["e"] + 160), groups[-1])
    if ms < g[0]["t"] - 260: return
    size = CAP["size"]; y = H * CAP["y"]; mode = CAP["mode"]
    blobs = [FACE.blob(CLEAN(w["w"]), size) for w in g]; sp = size * .32
    tot = sum(b[1] for b in blobs) + sp * (len(g) - 1)
    k = min(1., (W - 120) / max(1, tot)); tot *= k
    appear = ease((ms - g[0]["t"] + 260) / 260)
    leave = 1 - ease((ms - g[-1]["e"] - 60) / 160) if g is groups[-1] or ms > g[-1]["e"] else 1
    a0 = appear * leave
    if CAP.get("box"):
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(W / 2 - tot / 2 - 40, y - size * 1.05, W / 2 + tot / 2 + 40, y + size * .55), 36, 36),
                    paint(0xFF021C16, .55 * a0))
    c.drawOval(skia.Rect(W / 2 - tot / 2 - 120, y - size * 1.2, W / 2 + tot / 2 + 120, y + size * .7), blurp(0xFF000000, 60, .55 * a0))
    x = W / 2 + tot / 2                     # من اليمين لليسار
    for w, (blob, wd) in zip(g, blobs):
        wd *= k; cur = w["t"] <= ms < max(w["e"], w["t"] + 220); said = ms >= w["t"]
        if mode == "line_reveal" and not said: x -= wd + sp * k; continue
        col = GOLD_L if cur else (WHITE if said else CREAM)
        a = a0 * (1 if said else (.5 if mode == "karaoke" else .0 if mode == "word_pop" else .5))
        pop = 1 + (.16 if mode == "word_pop" else .06) * (1 - ease((ms - w["t"]) / 220)) * (1 if said else 0)
        lift = (1 - ease((ms - w["t"]) / 200)) * 16 if said else 0
        c.save(); c.translate(x - wd / 2, y - lift); c.scale(k * pop, k * pop); c.translate(-wd / k / 2, 0)
        c.drawTextBlob(blob, 3, 4, blurp(0xFF000000, 7, a * .75))
        if cur: c.drawTextBlob(blob, 0, 0, blurp(GOLD, 14, a * .7))
        c.drawTextBlob(blob, 0, 0, paint(col, a)); c.restore()
        x -= wd + sp * k


def digits(t):
    """أرقام عربية بلا أصفار في أولها، ومقلوبة داخل السطر لأن التشكيل هنا بلا اتجاه مختلط."""
    t = t.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    t = re.sub(r"(?<!\d)0+(\d)", r"\1", t)
    t = t.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    return re.sub(r"[٠-٩]+", lambda m: m.group()[::-1], t)
def strip(c, a=1.):
    y = H - 118
    c.drawRect(skia.Rect(W / 2 - 150, y - 26, W / 2 + 150, y - 23), paint(GOLD, .8 * a))
    b, wd = PLEX6.blob(digits(re.sub(r"[.·:;]", "", st["lesson"])).strip()[:44], 34); c.drawTextBlob(b, W / 2 - wd / 2, y + 16, paint(CREAM, .92 * a))
    b, wd = PLEX6.blob(st["sheikh"][:40], 28); c.drawTextBlob(b, W / 2 - wd / 2, y + 58, paint(GOLD_L, .85 * a))


def intro(c, ms):
    """أول 300ms: النقطة الذهبية تولد ثم تفتح على المشهد الأول (هوية دُعاة)."""
    k = ms / 300.
    c.drawPaint(paint(0xFF021C16))
    r = lerp(2, 40, ease(k)); cx, cy = W / 2, H * .44
    c.drawCircle(cx, cy, r * 3, blurp(GOLD_L, r, .6)); c.drawCircle(cx, cy, r, paint(GOLD))


def outro(c, ms):
    k = (ms - (END - OUTRO)) / OUTRO
    draw_scene(c, N - 1, ms); c.drawPaint(paint(0xFF021C16, .82 * ease(k * 1.6)))
    cx, cy = W / 2, H * .42; r = lerp(10, 54, ease(k * 2))
    c.drawCircle(cx, cy, r * 3, blurp(GOLD_L, r, .55 * ease(k * 2))); c.drawCircle(cx, cy, r, paint(GOLD, ease(k * 2)))
    b, wd = FONTS["amiri"].blob("دُعاة إلى الخير", 96); c.drawTextBlob(b, W / 2 - wd / 2, cy + 190, paint(CREAM, ease(k * 2 - .3)))
    strip(c, ease(k * 2 - .5))


def frame(c, ms):
    if ms < 300: intro(c, ms); return
    if ms >= END - OUTRO: outro(c, ms); return
    i = max(0, min(N - 1, next((j for j in range(N) if ms < bounds[j + 1]), N - 1)))
    lo, hi = bounds[i], bounds[i + 1]
    # انتقال حول الحد التالي
    if i < N - 1 and ms > hi - TR / 2:
        transition(c, i, (ms - (hi - TR / 2)) / TR, ms)
    elif i > 0 and ms < lo + TR / 2:
        transition(c, i - 1, (ms - (lo - TR / 2)) / TR, ms)
    else:
        if i == 0 and ms < 300 + 420:            # العدسة تفتح على المشهد الأول
            k = (ms - 300) / 420; draw_scene(c, 0, ms)
            c.drawPaint(paint(0xFF021C16, 1 - ease(k)))
        else:
            draw_scene(c, i, ms)
    frame_arch(c)
    c.drawPaint(SHADE); c.drawPaint(VIGN); particles(c, ms)
    j = i
    if j < N and S[j]["startMs"] - 300 <= ms <= S[j]["endMs"] + 250: caption(c, j, ms)
    strip(c, .9)


surf = skia.Surface(W, H)
def render_at(ms):
    c = surf.getCanvas(); c.clear(0xFF000000); frame(c, ms); return surf.makeImageSnapshot()

if STILLS:
    n = 0
    for i in range(N):
        for sh in [x for x in SH[i] if x.zoom == 1.0]:
            mid = (max(sh.t0, S[i]["startMs"]) + min(sh.t1, S[i]["endMs"])) / 2
            render_at(mid).save(os.path.join(OUT, f"still_{i}_{sh.j}.jpg"), skia.kJPEG, 90); n += 1
    print("صور المعاينة:", n); sys.exit(0)


# ═════════ الصوت: الشيخ + مؤثرات خفيفة ═════════
SR = 48000
with wave.open(st["voice"]) as w: voice = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
n = int(END * SR / 1000) + SR; mix = np.zeros(n, np.float32); mix[:len(voice)] += voice[:n]
rng = np.random.default_rng(7)
def noise(sec): return rng.standard_normal(int(sec * SR)).astype(np.float32)
def lp(x, k):
    return np.convolve(x, np.ones(k) / k, "same")
def whoosh(sec=.7):
    x = lp(noise(sec), 24) * np.sin(np.linspace(0, math.pi, int(sec * SR))) ** 2; return x / (np.abs(x).max() + 1e-6)
def chime(f=880, sec=1.6):
    t = np.arange(int(sec * SR)) / SR; return (np.sin(2 * math.pi * f * t) + .4 * np.sin(2 * math.pi * f * 2.01 * t)) * np.exp(-t * 3)
def bed(kind, sec):
    x = noise(sec)
    if kind == "wind": x = lp(x, 60) * (.6 + .4 * np.sin(np.arange(len(x)) / SR * .7))
    elif kind == "water": x = lp(x, 8) * (.5 + .5 * np.abs(np.sin(np.arange(len(x)) / SR * 5.3)))
    elif kind == "rain": x = lp(x, 3)
    elif kind == "fire": x = lp(x, 30) * (rng.random(len(x)) > .9993).astype(np.float32).cumsum() % 2
    elif kind == "heartbeat":
        t = np.arange(len(x)) / SR; x = np.sin(2 * math.pi * 55 * t) * (np.exp(-((t % 1.1) / .06) ** 2) + .7 * np.exp(-(((t - .25) % 1.1) / .06) ** 2))
    else: return np.zeros(len(x), np.float32)
    x = x.astype(np.float32); return x / (np.abs(x).max() + 1e-6)
def put(x, ms, gain):
    a = int(ms * SR / 1000); b = min(n, a + len(x))
    if b > a: sfx[a:b] += x[:b - a] * gain
sfx = np.zeros(n, np.float32)
NOSFX = os.environ.get("DOAT_NO_SFX") == "1"
put(chime(660, 2.0), 120, 0 if NOSFX else .10)
for i in range(N):
    s = S[i]; kind = s.get("sfx", "none")
    if kind in ("wind", "water", "rain", "fire", "heartbeat"):
        d = (bounds[i + 1] - bounds[i]) / 1000; x = bed(kind, d)
        f = int(.4 * SR); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f); put(x, bounds[i], .05)
    if i < N - 1: put(whoosh(), bounds[i + 1] - 350, .09)
    if kind == "chime": put(chime(990), s["startMs"] - 200, .06)
put(chime(523, 2.2), END - OUTRO + 150, .09)
# تنخفض المؤثرات حين يتكلم الشيخ
env = np.convolve(np.abs(mix), np.ones(2400) / 2400, "same")
duck = 1 - .75 * np.clip(env / (np.percentile(env[env > 0], 70) if (env > 0).any() else 1), 0, 1)
mix = mix + (0 if NOSFX else 1) * sfx * duck
mix = np.clip(mix / max(1., np.abs(mix).max() / .95), -1, 1)
aud = os.path.join(work, "mix.wav")
with wave.open(aud, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix[:int(END * SR / 1000)] * 32767).astype(np.int16).tobytes())


# ═════════ الصورة ═════════
video = os.path.join(OUT, "video.mp4")
kbps = int(min(2400, (V["maxMB"] * 8 * 1024 * .92 / (END / 1000)) - 128))
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-i", aud, "-c:v", "libx264", "-preset", "medium", "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.4)}k",
                       "-bufsize", f"{kbps * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
                       "-movflags", "+faststart", video], stdin=subprocess.PIPE)
frames = int(END / 1000 * FPS)
for f in range(frames):
    ms = f * 1000 / FPS
    img = render_at(ms); ff.stdin.write(img.tobytes())
ff.stdin.close(); ff.wait()
if ff.returncode: sys.exit("FFmpeg فشل")
hook = S[0]; cms = hook["words"][min(len(hook["words"]) - 1, 3)]["t"] + 80
render_at(cms).save(os.path.join(OUT, "cover.jpg"), skia.kJPEG, 88)
lay = {"frames": frames, "kbps": kbps, "style": st["style"]}
json.dump(lay, open(os.path.join(OUT, "layout.json"), "w"))
print("التركيب:", round(os.path.getsize(video) / 1048576, 1), "ميغا،", round(END / 1000, 1), "ث،", frames, "صورة")

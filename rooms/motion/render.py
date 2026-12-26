"""غرفة التركيب (طريق الموشن): يقرأ storyboard.json (معاني حركة مربوطة بكلمات الشيخ) ويرسم فضاءً ثلاثي الأبعاد بكاميرا تغوص وتبتعد،
أنوارًا وخيوطًا وشرارات، والكتابة كلمة بكلمة مع قراءة الشيخ والكلمة المفتاح تضوي. صوت الشيخ وحده. كل شيء مرسوم بالكود.
python3 rooms/motion/render.py work out [--stills] [--clip a b]"""
import json, math, os, random, re, subprocess, sys, wave
import numpy as np, skia, uharfbuzz as hb
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from meanings import MEANINGS, ALIASES, ROLES, STATIONS, STATION_OF
import stations as STN
FIG_TAG = "main"
QA = None          # فحص التخطيط: كل عنصر يسجل إطاره (رأس، شجرة، محطة) في اللقطات الثابتة
BRAND = json.load(open(os.path.join(os.path.dirname(HERE), "config.json"))).get("brand", {})

W, H = 1080, 1920; FPS = 30; SH = 1300                    # الصورة فوق صندوق الكتابة
work, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
STILLS = "--stills" in sys.argv; NOCAP = "--nocap" in sys.argv; CLIP = sys.argv[sys.argv.index("--clip") + 1: sys.argv.index("--clip") + 3] if "--clip" in sys.argv else None
st = json.load(open(os.path.join(work, "story.json"))); SB = json.load(open(os.path.join(work, "storyboard.json")))
WORDS = [w for s in st["sentences"] for w in s["words"]]; VOICE_END = st["durationMs"] / 1000.
QIYAM_HANDS = ((BRAND.get("sheikhs") or {}).get(st.get("sheikh", ""), {}) or {}).get("qiyam_hands") or BRAND.get("qiyam_hands")   # folded | sides | None (القيام لا يظهر)
HOLD, OUTRO = 1.3, 1.6
VOICE_END = min(VOICE_END, WORDS[-1]["e"] / 1000. + .35)          # الصمت يتحسب من آخر كلمة، ماشي من آخر الملف
END = VOICE_END + HOLD + OUTRO - .4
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
def at_word(ph, start=0):
    q = [norm(x) for x in str(ph).split() if norm(x)][:5]
    best, k0 = 0, 0
    for k in range(start, len(NW)):
        s_ = sum(sim(a, b) for a, b in zip(q, NW[k:k + len(q)])) / max(1, len(q))
        if s_ > best: best, k0 = s_, k
    return k0
BEATS = []; _k = -1
for b in SB["beats"]:
    b = dict(b)
    if isinstance(b.get("word"), int): _k = b["word"]                     # مكان محفوظ من كاتب السيناريو
    elif b.get("at"): _k = at_word(b["at"], _k + 1)
    b["t"] = wt(_k) if b.get("at") or isinstance(b.get("word"), int) else 0.
    for k_ in ("subject", "target"):
        if b.get(k_) in ALIASES: b[k_] = ALIASES[b[k_]]
    BEATS.append(b)
CAST = SB.get("cast") or {"a": "adult", "b": "child"}
DISTRACT = SB.get("distraction", "phones")
BEATS.sort(key=lambda b: b["t"])
ST_POS = {}                    # كل محطة في مكان آخر من الفضاء: الكاميرا تسافر لها
for b in BEATS:
    nm = STATION_OF.get(b["meaning"])
    if nm and nm not in ST_POS: j = len(ST_POS); ST_POS[nm] = np.array([2600. * (j + 1), (-80. if j % 2 else 80.), 0.])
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
# ثلاثة ألوان فقط مع الأسود والأبيض: الذهبي (القلب)، الكريمي (الوالد)، البارد (الملهيات). أخضر الهوية في الضباب.
F = 1000.; CY = SH * .56
rnd = random.Random(7)
_XR = 4000 + max([p_[0] for p_ in ST_POS.values()] + [0])
STARS = [(rnd.uniform(-4000, _XR), rnd.uniform(-4000, 4000), rnd.uniform(800, 6000), rnd.random()) for _ in range(int(420 * _XR / 4000))]
DUST = [(rnd.uniform(-1600, 1600), rnd.uniform(-1500, 1500), rnd.uniform(-900, 700), rnd.random()) for _ in range(90)]
HP, HC = np.array([-210., -150., 0.]), np.array([170., 40., 0.])          # قلب الوالد وقلب الولد (في الصدر)
SOLO = not (SB.get("cast") or {"b": "child"}).get("b")                          # درس عن شخص واحد وقلبه
STN.QIYAM_HANDS, STN.SOLO = QIYAM_HANDS, SOLO                                  # المحطات تعرف وقفة القيام وهل كاين صغير
if SOLO:
    HP = np.array([-40., -150., 0.]); HC = HP.copy()
    for b in BEATS:
        if b["meaning"] in ("dim", "dive", "ignite", "feed_shell"): b["subject"] = "b"     # قلب الشخص الوحيد
FIG_P, FIG_C = float(ROLES.get(SB.get("cast", {}).get("a", "adult"), 640)), float(ROLES.get(SB.get("cast", {}).get("b", "child"), 400))
if FIG_C >= FIG_P - 40: HC[1] = HP[1] + (FIG_P - FIG_C) * .35                   # إذا كانا بنفس الطول: قلبهما في نفس المستوى تقريبًا
NET = []
for i in range(40):
    x, y, z = rnd.uniform(-2300, 2300), rnd.uniform(-1500, 1700), rnd.uniform(-300, 1600)
    if abs(x) < 650 and abs(y) < 700: x += 1100 * (1 if x >= 0 else -1)
    NET.append((np.array([x, y, z]), rnd.random() < .3, rnd.uniform(.85, 1.1)))
SPARKS = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(.6, 1.4), rnd.uniform(.5, 1.6), rnd.random(), rnd.random()) for _ in range(90)]
GRAINS = [(rnd.uniform(0, 2 * math.pi), rnd.random(), rnd.uniform(.86, 1.0)) for _ in range(260)]
DARKS = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(.8, 1.3), rnd.uniform(.4, 1.)) for _ in range(44)]
WALL = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(.5, 1.)) for _ in range(14)]

def spring(x):          # منحنى نابض: يتجاوز قليلًا ثم يستقر
    x = cl(x); return 1 - math.exp(-6 * x) * math.cos(9 * x) if x < 1 else 1.

def last_of(kinds, t):
    c = [b for b in BEATS if b["meaning"] in kinds and b["t"] <= t]; return c[-1] if c else None

def mode(t):
    """outside: نشوف الشخصين والكون؛ inside: داخل قلب الولد. والانتقال (0..1) يمر عبر وجه الجوهرة."""
    b = last_of(("dive", "pull_out", "guard", "hold") + tuple(STATIONS), t)
    if not b: return "outside", 0., None
    if b["meaning"] == "dive":
        k = cl((t - b["t"]) / 1.3); return ("dive", k, b) if k < 1 else ("inside", 1., b)
    if b["meaning"] in ("pull_out", "guard", "hold") + tuple(STATIONS):
        prev = last_of(("dive",), b["t"] - .01); was_in = prev is not None and (last_of(("pull_out", "guard", "hold") + tuple(STATIONS), b["t"] - .01) or {"t": -1})["t"] < prev["t"]
        k = cl((t - b["t"]) / .9)
        if was_in and k < 1: return "exit", k, b
        return "outside", 1., b
    return "outside", 0., b

SHOT = {"appear": "medium", "connect": "wide", "distract": "close_parent", "thin": "wide", "dim": "close_child", "break_free": "medium",
        "approach": "medium", "pulse": "medium", "guard": "medium", "hold": "wide", "grow": "tree"}
for _m in STATIONS: SHOT[_m] = "st:" + STATION_OF[_m]
SHOTS = []                 # لقطة لكل معنى؛ معنى في البيت بعد محطة يرجّع الكاميرا للبيت (قبل: النهاية كانت تبقى عند المحطة وما تبانش)
for _b in BEATS:
    _k = SHOT.get(_b["meaning"])
    if _k is None and SHOTS and SHOTS[-1][1].startswith("st:"): _k = "medium"
    if _k: SHOTS.append((_b, _k))
def framing(kind, t):
    """حجم اللقطة: عامة، متوسطة (الاثنين يملؤون الصورة)، قريبة على واحد، أو محطة."""
    if kind.startswith("st:"): o = ST_POS[kind[3:]]; return np.array([o[0], o[1] - 30., -980.])
    if kind == "close_parent": return np.array([HP[0] - 60, HP[1] - 120, -640.])
    if kind == "close_child": return np.array([HC[0], HC[1] - 60, -560.])
    if kind == "wide": return np.array([-20., -40., -1150.])
    if kind == "tree": return np.array([-40., -60., -1150.]) if SOLO else np.array([HC[0] - 60., -90., -1180.])    # الزوج والشجرة جنبهم في الصورة
    return np.array([-20., -50., -880.])
def camera(t):
    md, k, b = mode(t)
    sh = [x for x in SHOTS if x[0]["t"] <= t]
    if sh:
        cur = framing(sh[-1][1], t); prev = framing(sh[-2][1], t) if len(sh) > 1 else (cur if sh[0][0]["t"] < .6 else framing("medium", t))   # أول لقطة من أول ثانية: بلا سفر
        if abs(cur[0] - prev[0]) > 1000:      # بين أماكن بعيدة: قطع مع دفعة للأمام (لا سفر في فضاء فارغ)
            pos = cur + np.array([0., 0., 180. * (1 - ss((t - sh[-1][0]["t"]) / .7))])
        else:
            e = spring((t - sh[-1][0]["t"]) / .9); pos = prev + (cur - prev) * e
    else: pos = framing("medium", t)
    if (last_of(("pull_out", "guard", "hold", "dive"), t) or {"t": -1})["t"] > (sh[-1][0]["t"] if sh else -1) and abs(pos[0] - HC[0]) > 1000:
        pos = framing("medium", t)            # الرجوع للبيت من محطة: قطع، ماشي سفر
    cx, cy, cz = pos; cz += 60 * math.sin(t * .2)
    p = last_of(("pull_out",), t); g = last_of(("guard", "hold"), t)
    if md in ("outside", "exit") and p and (not g or g["t"] < p["t"]):
        kk = ss((t - p["t"]) / 2.6); cz += (-3000 - cz) * kk; cy += (40 - cy) * kk; cx += (HC[0] * .4 - cx) * kk
    if md in ("outside", "exit") and g and (not p or g["t"] > p["t"]):
        kk = ss((t - g["t"]) / 3.); cz = -620 - 360 * kk; cy = -10; cx = HC[0] - 120
        if not SOLO and last_of(("grow",), t): cz = -1100 - 120 * kk; cy = -80; cx = HC[0] - 60       # الشجرة نابتة: نوسّعو باش الزوج والشجرة يبانو كاملين
    if md == "dive":
        tgt = HC; e = k ** 1.6
        cx += (tgt[0] - cx) * ss(k * 1.4); cy += (tgt[1] - cy) * ss(k * 1.4); cz += (tgt[2] - 14 - cz) * e
    cx += 14 * math.sin(t * .31); cy += 9 * math.sin(t * .23)
    return cx, cy, cz

def proj(p, cam):
    cx, cy, cz = cam; dz = p[2] - cz
    if dz < 20: return None
    s = F / dz; return W / 2 + (p[0] - cx) * s, CY + (p[1] - cy) * s, s

LIGHT = (-.6, -.8)       # الضوء الرئيسي من فوق يسار
def gem(c, x, y, r, base, a, inner=.5, crust=0., dark_core=0.):
    """جوهرة بأوجه مضاءة: كل وجه لونه حسب اتجاهه للضوء، ضوء داخلي، حافة مضيئة، بريق."""
    if r < .5 or a <= 0: return
    br, bg, bb = (base >> 16) & 255, (base >> 8) & 255, base & 255
    top, rt, bot, lf = (x, y - r * 1.3), (x + r, y), (x, y + r * 1.3), (x - r, y)
    mid = (x - r * .12, y - r * .18)
    facets = [(top, rt, mid), (rt, bot, mid), (bot, lf, mid), (lf, top, mid)]
    c.drawCircle(x, y, r * 2.4, glow(base, .22 * a * (.4 + inner), r * 1.1))
    for (p1, p2, p3) in facets:
        nx_, ny_ = (p1[0] + p2[0] + p3[0]) / 3 - x, (p1[1] + p2[1] + p3[1]) / 3 - y
        d = math.hypot(nx_, ny_) or 1; lam = .55 + .45 * (-(nx_ / d) * LIGHT[0] - (ny_ / d) * LIGHT[1])
        lam *= (1 - .65 * dark_core)
        fc = col(int(min(255, br * lam + 30 * inner)), int(min(255, bg * lam + 22 * inner)), int(min(255, bb * lam + 10 * inner)))
        fp = skia.Path(); fp.moveTo(*p1); fp.lineTo(*p2); fp.lineTo(*p3); fp.close(); c.drawPath(fp, P(fc, a))
    cr = r * .38 * (.6 + inner)                                    # الضوء الداخلي يبان عبر الأوجه، على شكل قلب
    c.drawCircle(mid[0], mid[1], cr, glow(col(255, 244, 210), a * inner * (1 - dark_core) * .7, cr * .8))
    hr = r * .34; hx0, hy0 = x, y + r * .05
    hp_ = skia.Path(); hp_.moveTo(hx0, hy0 + hr * .9)
    hp_.cubicTo(hx0 - hr * 1.6, hy0 - hr * .1, hx0 - hr * .7, hy0 - hr * 1.3, hx0, hy0 - hr * .45)
    hp_.cubicTo(hx0 + hr * .7, hy0 - hr * 1.3, hx0 + hr * 1.6, hy0 - hr * .1, hx0, hy0 + hr * .9)
    c.drawPath(hp_, P(col(255, 236, 190) if dark_core < .5 else col(60, 40, 20), a * (.35 + .55 * inner) * (1 - .5 * dark_core)))
    outline = skia.Path(); outline.moveTo(*top); outline.lineTo(*rt); outline.lineTo(*bot); outline.lineTo(*lf); outline.close()
    c.drawPath(outline, P(col(255, 246, 220), a * .7, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1, r * .05)))   # حافة (rim)
    for (p1, p2) in ((top, mid), (rt, mid), (bot, mid), (lf, mid)):
        c.drawLine(*p1, *p2, P(0xFFFFFFFF, a * .25, Style=skia.Paint.kStroke_Style, StrokeWidth=max(.8, r * .025)))
    c.drawLine(x - r * .45, y - r * .55, x - r * .15, y - r * .95, P(0xFFFFFFFF, a * .8, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1, r * .07), StrokeCap=skia.Paint.kRound_Cap))
    if crust > 0:
        c.drawPath(outline, P(col(190, 140, 70), a * cl(crust), Style=skia.Paint.kStroke_Style, StrokeWidth=r * .35 * crust))

def figure(c, hx, hy, h, color, a, bow=0., lean=0., arm=0., face=1, reach=0., phone=0., kneel=0.):
    """إنسان من نور بلا ملامح، بوقفة: ينحني على الهاتف، يمد يده، يطيح راسه، ينزل على ركبتيه.
    face: 1 = يشوف لليمين، -1 لليسار. جسم شفاف بحافة مضيئة وضوء داخلي حول القلب."""
    if a <= 0 or h < 4: return
    f = face; x0 = hx + f * lean * h * .06; sh_y = hy - h * .17
    hx_, hy_ = x0 + f * (bow * h * .07 + lean * h * .03), hy - h * .305 + bow * h * .05; r = h * .062
    low = h * .6 * (1 - .38 * kneel)                                                        # ينزل على ركبتيه: الثوب يقصر ويتسع
    wide = 1 + .25 * kneel
    body = skia.Path()
    body.moveTo(x0 - h * .035, sh_y - h * .035)
    body.cubicTo(x0 - h * .06, sh_y - h * .02, x0 - h * .13, sh_y - h * .02, x0 - h * .135, sh_y + h * .03)
    body.cubicTo(x0 - h * .13, hy + h * .08, x0 - h * .11, hy + h * .18 * (1 - .3 * kneel), x0 - h * .1 * wide, hy + h * .26 * (1 - .35 * kneel))
    body.cubicTo(x0 - h * .12 * wide, hy + low * .66, x0 - h * .15 * wide, hy + low * .86, x0 - h * .16 * wide, hy + low)
    body.lineTo(x0 + h * .16 * wide, hy + low)
    body.cubicTo(x0 + h * .15 * wide, hy + low * .86, x0 + h * .12 * wide, hy + low * .66, x0 + h * .1 * wide, hy + h * .26 * (1 - .35 * kneel))
    body.cubicTo(x0 + h * .11, hy + h * .18 * (1 - .3 * kneel), x0 + h * .13, hy + h * .08, x0 + h * .135, sh_y + h * .03)
    body.cubicTo(x0 + h * .13, sh_y - h * .02, x0 + h * .06, sh_y - h * .02, x0 + h * .035, sh_y - h * .035); body.close()
    fade = skia.GradientShader.MakeLinear([(0, sh_y), (0, hy + low)], [color, color & 0x00FFFFFF], [.35, 1.])
    q = skia.Paint(AntiAlias=True, Shader=fade); q.setAlphaf(cl(a * .26)); c.drawPath(body, q)
    c.drawCircle(hx, hy, h * .16, glow(color, a * .18, h * .08))
    rim = skia.Paint(AntiAlias=True, Shader=fade, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.2, h * .007)); rim.setAlphaf(cl(a * .9)); c.drawPath(body, rim)
    rg = skia.Paint(AntiAlias=True, Shader=fade, Style=skia.Paint.kStroke_Style, StrokeWidth=max(2, h * .02)); rg.setAlphaf(cl(a * .3)); rg.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, h * .012)); c.drawPath(body, rg)
    def arm_to(sgn, ex, ey):
        sx_, sy_ = x0 + sgn * h * .125, sh_y + h * .04
        ap = skia.Path(); ap.moveTo(sx_, sy_); ap.quadTo((sx_ + ex) / 2 + sgn * h * .03, (sy_ + ey) / 2 + h * .03, ex, ey)
        c.drawPath(ap, P(color, a * .6, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1, h * .014), StrokeCap=skia.Paint.kRound_Cap))
        c.drawCircle(ex, ey, h * .016, P(color, a * .55))
    # الذراع الأمامية (جهة النظر) والخلفية
    front, back = f, -f
    if phone > 0:       # اليدان مضمومتان قدّام الصدر على الهاتف
        px_, py_ = x0 + f * h * .1, hy - h * .07
        arm_to(front, px_ + f * h * .02, py_); arm_to(back, px_ - f * h * .02, py_ + h * .01)
    else:
        if arm <= 0:
            ex = x0 + front * (h * .14 + reach * h * .26); ey = hy + h * .22 * (1 - reach) - reach * h * .02
            arm_to(front, ex, ey)
        arm_to(back, x0 + back * h * .14, hy + h * .22)          # الذراع البعيدة على جنبها (الحضن تُرسم الذراع القريبة وحدها)
    if QA is not None and a > .3: QA.append(("crowd" if FIG_TAG == "crowd" else "head", hx_ - r, hy_ - r, hx_ + r, hy_ + r, h))
    c.drawCircle(hx_, hy_, r, P(color, a * .3)); c.drawCircle(hx_, hy_, r, P(color, a * .9, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.2, h * .007)))
    c.drawCircle(hx_, hy_, r * 1.1, glow(color, a * .25, r * .5))
    return (x0 + f * h * .1, hy - h * .07)

def phone_icon(c, x, y, w_, h_, a, k=0.):
    """هاتف يُعرف: إطار داكن، شاشة مضيئة، مستطيلات تطبيقات ونقطة إشعار حمراء."""
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - w_, y - h_, x + w_, y + h_), w_ * .35, w_ * .35), P(col(20, 24, 30), a))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - w_ * .8, y - h_ * .82, x + w_ * .8, y + h_ * .82), w_ * .2, w_ * .2), P(col(150, 205, 255), a))
    for j in range(3):
        c.drawRect(skia.Rect(x - w_ * .6, y - h_ * .6 + j * h_ * .42, x + w_ * (.6 if j != 1 else .2), y - h_ * .38 + j * h_ * .42), P(col(240, 250, 255), a * .8))
    if k > .5: c.drawCircle(x + w_ * .75, y - h_ * .8, w_ * .32, P(col(230, 70, 60), a))
    c.drawCircle(x, y, w_ * 2.4, glow(COLD, a * .28, w_))

def embrace_arm(c, pp, pc, a):
    """ذراع الوالد من كتفه تلفّ كتفي الولد."""
    hP, hC = FIG_P * pp[2], FIG_C * pc[2]
    s0 = (pp[0] + hP * .12, pp[1] - hP * .14); e0 = (pc[0] + hC * .1, pc[1] - hC * .155)     # من الكتف القريب، يلف ظهر الولد، واليد على كتفه البعيد
    ap = skia.Path(); ap.moveTo(*s0); ap.cubicTo(s0[0] + hP * .08, s0[1] - hP * .03, e0[0] - hC * .05, e0[1] - hC * .06, *e0)
    c.drawPath(ap, P(CREAM, a * .7, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.5, hP * .012), StrokeCap=skia.Paint.kRound_Cap))
    c.drawPath(ap, glow(CREAM, a * .25, hP * .01))
    c.drawCircle(e0[0], e0[1], hP * .016, P(CREAM, a * .7))

TREE = []
def _branches(x, y, ang, L, depth, out):
    if depth == 0: out.append(("leaf", x, y)); return
    x2, y2 = x + math.sin(ang) * L, y - math.cos(ang) * L; out.append(("br", x, y, x2, y2, depth))
    for d in (-.45, .38): _branches(x2, y2, ang + d + .08 * (depth % 2), L * .72, depth - 1, out)
_branches(0., 0., 0., 200., 6, TREE)
_dep = lambda it: (7 - it[5]) if it[0] == "br" else 7
TREE.sort(key=_dep)                     # الجذع أولًا ثم الأغصان ثم الأوراق: ينبت من الأرض للأعلى
def tree(c, cam, base, grow, wither, t, sc=1.):
    """شجرة من نور تنبت من بذرة: تكبر بالتدريج، أوراقها ذهبية، وتذبل إذا أُهملت."""
    if grow <= 0: return
    n = len(TREE)
    for i, it in enumerate(TREE):
        k = cl(grow * 7.5 - (_dep(it) - 1))          # كل طبقة تبدأ لما تكمل اللي قبلها: لا أغصان معلّقة في الهواء
        if k <= 0: continue
        if it[0] == "br":
            _, x1, y1, x2, y2, d = it
            p1, p2 = proj(base + sc * np.array([x1, y1, 0]), cam), proj(base + sc * np.array([x1 + (x2 - x1) * k, y1 + (y2 - y1) * k, 0]), cam)
            if p1 and p2: c.drawLine(p1[0], p1[1], p2[0], p2[1], P(GOLD_L if wither < .5 else col(120, 110, 90), .85 * (1 - .5 * wither), Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.5, d * 3.4 * sc * p1[2]), StrokeCap=skia.Paint.kRound_Cap))
        else:
            _, x, y = it; fall = wither * (200 + 80 * math.sin(i)) * cl(wither * 2 - (i % 5) / 5)
            pr = proj(base + sc * np.array([x, y + fall, 0]), cam)
            if pr: c.drawCircle(pr[0], pr[1], 9 * sc * pr[2] * k, glow(GOLD_L, .9 * (1 - wither * .7), 4 * pr[2])); c.drawCircle(pr[0], pr[1], 5 * sc * pr[2] * k, P(GOLD, 1 - wither * .6))
    pb = proj(base, cam)
    if pb: c.drawCircle(pb[0], pb[1], 30 * pb[2], glow(GOLD_L, .6 * (1 - wither * .5), 14 * pb[2]))
    if QA is not None and grow > .3:
        ps = [proj(base + sc * np.array([x_, y_, 0]), cam) for x_, y_ in ((-190, -760), (190, -760), (0, 0))]
        ps = [q for q in ps if q]
        if ps: QA.append(("tree", min(q[0] for q in ps), min(q[1] for q in ps), max(q[0] for q in ps), max(q[1] for q in ps)))

def outside(c, t, cam, S):
    for (x, y, z, k) in STARS:
        pr = proj((x, y, z), cam)
        if pr and -10 < pr[0] < W + 10 and -10 < pr[1] < SH + 10: c.drawCircle(pr[0], pr[1], max(.5, 2.2 * pr[2]), P(CREAM, (.15 + .4 * k)))
    # ضباب أخضر عميق (هوية دُعاة)
    for k, (fx, fy, fr) in enumerate(((.3, .7, 700), (.75, .35, 600), (.5, .95, 900))):
        c.drawCircle(W * fx + 40 * math.sin(t * .1 + k), SH * fy, fr, glow(col(10, 70, 56), .22, 260))
    # أسر كثيرة عند الابتعاد
    global FIG_TAG
    if S["net"] > 0:
        FIG_TAG = "crowd"
        for pos, lit, sc_ in NET:
            pa, pb = proj(pos + np.array([-90 * sc_, -40, 0]), cam), proj(pos + np.array([90 * sc_, 60, 0]), cam)
            if not pa or not pb: continue
            al = S["net"] * min(1, pa[2] * 2.2)
            figure(c, pa[0], pa[1], FIG_P * sc_ * pa[2], CREAM, al * (.8 if lit else .35))
            figure(c, pb[0], pb[1], FIG_C * sc_ * pb[2], GOLD_L, al * (.8 if lit else .35))
            th = skia.Path(); th.moveTo(pa[0], pa[1]); th.quadTo((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2 + 30 * pa[2], pb[0], pb[1])
            c.drawPath(th, P(GOLD if lit else col(80, 90, 90), al * (.9 if lit else .4), Style=skia.Paint.kStroke_Style, StrokeWidth=max(1, 5 * pa[2]),
                             PathEffect=None if lit else skia.DashPathEffect.Make([10 * pa[2] + 2, 14 * pa[2] + 2], 0)))
            gem(c, pa[0], pa[1], 22 * pa[2] * sc_, CREAM, al, inner=.8 if lit else .2)
            gem(c, pb[0], pb[1], 18 * pb[2] * sc_, GOLD, al, inner=.9 if lit else .15, dark_core=0 if lit else .6)
    FIG_TAG = "main"
    if S["net"] > 0:          # الزوج نتاعنا يبقى مميّز وسط الأسر
        pc0 = proj(HC, cam)
        if pc0: c.drawCircle(pc0[0] - 100 * pc0[2], pc0[1] - 60 * pc0[2], 420 * pc0[2], glow(GOLD_L, .18 * S["net"], 160 * pc0[2]))
    if S["grow"] > 0 or S["seed"] > 0:     # الشجرة جنب الولد ووراه شوية (تُرسم قبلهم، الزوج يبانو كاملين)
        base = np.array([HP[0] + 300, HP[1] + FIG_P * .55, 420.]) if SOLO else np.array([HC[0] + 250, HC[1] + FIG_C * .6, 120.])
        if S["seed"] > 0 and S["grow"] <= 0:
            pb = proj(base, cam)
            if pb: c.drawCircle(pb[0], pb[1], 14 * pb[2] * S["seed"], P(GOLD_L)); c.drawCircle(pb[0], pb[1], 40 * pb[2], glow(GOLD_L, .5 * S["seed"], 16 * pb[2]))
        tree(c, cam, base, S["grow"], S["wither"], t, sc=1. if SOLO else .72)
    # الوالد يتجر على مراحل، ثم يتحرر ويقرب
    drag = S["drag"]; app = S["approach"]
    hp = HP + np.array([-150 * drag, 20 * drag, 160 * drag]) * (1 - app) + np.array([150 + 110 * S["kneel"], 110 + 150 * S["kneel"], 0]) * app   # ينزل على ركبتيه لمستوى ولده ويلصق فيه
    pp, pc = proj(hp, cam), proj(HC, cam)
    fig_a = S["figs"]
    if pc and S.get("mode") == "dive": fig_a *= cl((2.2 - pc[2]) / 1.2)     # الغوص: الجسم يتلاشى والجوهرة تبقى
    if pp and S["parent_a"] > 0: figure(c, pp[0], pp[1], FIG_P * pp[2], CREAM, S["parent_a"] * fig_a * ((.55 + .45 * (1 - S["dim"])) if SOLO else 1), bow=max(S["bow"], .7 * S["dim"] if SOLO else 0), lean=.5 * S["bow"], face=1,
                                        phone=S["distract"] if DISTRACT == "phones" else 0., kneel=S["kneel"], arm=S["embrace"])
    if pc and S["child_a"] > 0 and not SOLO: figure(c, pc[0], pc[1], FIG_C * pc[2], GOLD_L, S["child_a"] * fig_a * (.6 + .4 * (1 - S["dim"])), bow=.7 * S["dim"], face=-1,
                                       reach=S["reach"] * (1 - S["dim"]), lean=.3 * S["reach"] * (1 - S["dim"]))
    if pp and pc and S["embrace"] > 0 and not SOLO and S["parent_a"] > .05: embrace_arm(c, pp, pc, S["embrace"] * fig_a)
    # الخيط: يُرسم كخط فقط (لا تعبئة)، يشدّ ويرتعش ويكاد ينقطع
    if pc and pp and S["thread"] > 0 and not SOLO and S["parent_a"] > .05:
        strain = S["strain"]
        mx, my = (pc[0] + pp[0]) / 2, (pc[1] + pp[1]) / 2 + (60 - 55 * strain) * pc[2]
        vib = strain * 10 * pc[2] * math.sin(t * 38)
        th = skia.Path(); th.moveTo(*pp[:2]); th.quadTo(mx, my + vib, *pc[:2])
        wdt = max(1., (1.5 + 6 * S["thread"]) * (1 - .7 * strain) * pc[2])
        eff = skia.DashPathEffect.Make([60 * pc[2], 6 * pc[2] * strain * (1 + math.sin(t * 17))], 0) if strain > .55 else None
        gp = P(GOLD_L, .3 * S["thread"], Style=skia.Paint.kStroke_Style, StrokeWidth=wdt * 4, PathEffect=eff); gp.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, wdt * 2))
        c.drawPath(th, gp)
        c.drawPath(th, P(GOLD, S["thread"], Style=skia.Paint.kStroke_Style, StrokeWidth=wdt, StrokeCap=skia.Paint.kRound_Cap, PathEffect=eff))
        if S["pulse_t"] >= 0 and S["mode"] == "outside":
            for k in range(3):
                u = (S["pulse_t"] * .7 - k * .33) % 1.
                qx = (1 - u) ** 2 * pp[0] + 2 * (1 - u) * u * mx + u * u * pc[0]; qy = (1 - u) ** 2 * pp[1] + 2 * (1 - u) * u * my + u * u * pc[1]
                c.drawCircle(qx, qy, 18 * pc[2], glow(col(255, 240, 200), .9, 8 * pc[2])); c.drawCircle(qx, qy, 6 * pc[2], P(col(255, 248, 225)))
    # الشرارات (الشاشات) تتكاثر حول رأس الوالد ويديه
    if pp and (S["distract"] > 0 or 0 < S["scatter"] < 1):
        n = int(15 + 75 * S["swarm"])
        for i, (a0, rr, sp, k, zz) in enumerate(SPARKS[:n]):
            ang = a0 + t * sp * 1.6; R = (90 + 130 * rr) * (1 + 7 * S["scatter"] ** 1.4)
            x = hp[0] + math.cos(ang) * R * 1.2; y = hp[1] - 140 + math.sin(ang) * R * .6; z = hp[2] + (zz - .5) * 300
            pr = proj((x, y, z), cam)
            if not pr: continue
            a = (S["distract"] if S["scatter"] == 0 else (1 - S["scatter"])) * (.45 + .55 * k)
            w_, h_ = 11 * pr[2], 19 * pr[2]; tx_, ty_ = -math.sin(ang) * 30 * pr[2], math.cos(ang) * 16 * pr[2]
            c.drawLine(pr[0], pr[1], pr[0] - tx_, pr[1] - ty_, P(COLD, a * .3, Style=skia.Paint.kStroke_Style, StrokeWidth=2.5 * pr[2], StrokeCap=skia.Paint.kRound_Cap))
            if DISTRACT == "coins":
                r_ = w_ * .8; c.drawCircle(pr[0], pr[1], r_ * 1.8, glow(col(240, 200, 90), a * .3, r_))
                c.drawOval(skia.Rect(pr[0] - r_, pr[1] - r_ * .75, pr[0] + r_, pr[1] + r_ * .75), P(col(214, 168, 62), a))          # قطعة نقدية مائلة
                c.drawOval(skia.Rect(pr[0] - r_ * .7, pr[1] - r_ * .5, pr[0] + r_ * .7, pr[1] + r_ * .5), P(col(150, 105, 30), a, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1, r_ * .12)))
                c.drawCircle(pr[0] - r_ * .35, pr[1] - r_ * .3, r_ * .18, P(col(255, 240, 190), a))
            elif DISTRACT == "shadows":
                c.drawCircle(pr[0], pr[1], w_ * 2.2, glow(col(30, 10, 40), a * .8, w_ * 1.2)); c.drawCircle(pr[0], pr[1], w_ * .7, P(col(90, 40, 110), a * .7))
            else: phone_icon(c, pr[0], pr[1], w_, h_, a, k)
        if pp and S["distract"] > 0 and DISTRACT == "phones":      # هاتف بين يديه ورأسه نازل عليه، وضوءه على وجهه
            hP = FIG_P * pp[2]; fx_, fy_ = pp[0] + hP * .13, pp[1] - hP * .09
            c.drawCircle(fx_, fy_ - hP * .12, hP * .14, glow(COLD, .35 * S["distract"], hP * .06))
            phone_icon(c, fx_, fy_, hP * .028, hP * .048, S["distract"], 1.)
    # التحديات: نقاط داكنة تدور، وحلقة نور تحمي الاثنين
    if pc and S["guard"] > 0:
        cxm = (pc[0] + (pp[0] if pp else pc[0])) / 2; cym = pc[1] - 40 * pc[2]
        for (a0, rr, k) in DARKS:
            ang = a0 + t * .7 * k; R = (420 + 150 * rr) * pc[2] * (1 + .12 * math.sin(t * 3 + a0))
            c.drawCircle(cxm + math.cos(ang) * R * 1.1, cym + math.sin(ang) * R, 10 * pc[2], P(col(20, 14, 26), .9 * S["guard"]))
            c.drawCircle(cxm + math.cos(ang) * R * 1.1, cym + math.sin(ang) * R, 14 * pc[2], P(col(120, 90, 160), .25 * S["guard"], Style=skia.Paint.kStroke_Style, StrokeWidth=2))
        c.drawOval(skia.Rect(cxm - 400 * pc[2], cym - 380 * pc[2], cxm + 400 * pc[2], cym + 380 * pc[2]), P(GOLD_L, .5 * S["guard"], Style=skia.Paint.kStroke_Style, StrokeWidth=5 * pc[2]))
    # القلبان (جواهر) في الصدر
    if pp and S["parent_a"] > 0 and not SOLO: gem(c, pp[0], pp[1], 30 * pp[2], CREAM, S["parent_a"], inner=.45 + .4 * (1 - S["distract"]))
    if SOLO: pc = pp                                     # الشخص الوحيد: قلبه هو اللي يخفت ويشتعل
    if pc and (S["child_a"] > 0 or SOLO):
        gem(c, pc[0], pc[1], (30 if SOLO else 24) * pc[2] * (1 + .05 * math.sin(t * 2.4)), GOLD, S["parent_a"] if SOLO else S["child_a"], inner=.85 * (1 - .8 * S["dim"]) + .6 * S["ignite"], dark_core=.6 * S["dim"])
        if S["ignite"] > 0:
            for k in range(10):
                ang = k * math.pi / 5 + t * .25; L = 24 * pc[2] * (2.5 + 5 * S["ignite"])
                c.drawLine(pc[0] + math.cos(ang) * 30 * pc[2], pc[1] + math.sin(ang) * 30 * pc[2], pc[0] + math.cos(ang) * L, pc[1] + math.sin(ang) * L,
                           P(GOLD_L, .45 * S["ignite"], Style=skia.Paint.kStroke_Style, StrokeWidth=3 * pc[2], StrokeCap=skia.Paint.kRound_Cap))
    # المحطات (أماكن أخرى في الفضاء)
    for nm, o in ST_POS.items():
        ms = [b_ for b_ in BEATS if STATION_OF.get(b_["meaning"]) == nm and b_["t"] <= t]
        if not ms: continue
        po = proj(o, cam)
        if not po or not (-1400 < po[0] < W + 1400): continue
        STN.QA = QA if (QA is not None and 0 < po[0] < W) else None          # نفحص المحطة اللي الكاميرا واقفة عندها فقط
        lb = ms[-1]; k_ = cl((t - lb["t"]) / max(STN.MIN_DUR.get(nm, 2.5), min(5., lb["t1"] - lb["t"])))      # مشهد بحركة تكتمل (الفجر) يكمل في وقت جملته
        STN.SUBJ = lb.get("subject")
        if nm == "door": STN.door(c, o, cam, k_, t, closing=lb["meaning"] == "door_close")
        else: STN.DRAW[nm](c, o, cam, k_, t)
    return pc

def inside(c, t, S, a=1.):
    """داخل قلب الولد: جدران أوجه ذهبية، نواة في الوسط، تيار النور يدخل، الحبوب تبني القشرة، والنواة تشعل."""
    c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, CY), 1100, [col(40, 26, 8), col(6, 4, 2)], [0, 1]), Alphaf=a))
    cx_, cy_ = W / 2, CY; R = 600
    if QA is not None: QA.append(("core", cx_ - 120, cy_ - 150, cx_ + 120, cy_ + 150))
    def octa(rad, rot):
        return [(cx_ + math.cos(k * math.pi / 4 + math.pi / 8 + rot) * rad * .82, cy_ + math.sin(k * math.pi / 4 + math.pi / 8 + rot) * rad * 1.05) for k in range(8)]
    for layer, (rad, alpha) in enumerate(((2.2, .10), (1.6, .16), (1.18, .22))):      # جدران نور بعمق: ثلاث طبقات تدور ببطء وتتنفس
        rot = t * .03 * (1 if layer % 2 else -1); r1 = R * rad * (1 + .02 * math.sin(t * .8 + layer)); r0 = r1 * .78
        o1, o0 = octa(r1, rot), octa(r0, rot + .04)
        for k in range(8):
            q1, q2 = o1[k], o1[(k + 1) % 8]; q3, q4 = o0[(k + 1) % 8], o0[k]
            quad = skia.Path(); quad.moveTo(*q1); quad.lineTo(*q2); quad.lineTo(*q3); quad.lineTo(*q4); quad.close()
            lam = .5 + .5 * math.cos(k * math.pi / 4 + rot - 2.2)
            c.drawPath(quad, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([q1, q4], [col(255, 214, 140), col(120, 80, 20)]), Alphaf=a * alpha * (.4 + .6 * lam)))
            c.drawLine(*q4, *q3, P(GOLD_L, a * (alpha + .12) * lam, Style=skia.Paint.kStroke_Style, StrokeWidth=2.5))
    ring = skia.Path()
    for k, q in enumerate(octa(R, 0.)): ring.moveTo(*q) if k == 0 else ring.lineTo(*q)
    ring.close()
    # الحبوب تلتصق بالجدار وتبني قشرة سميكة
    if S["feed"] > 0:
        for (a0, k, rr) in GRAINS:
            u = cl(S["feed"] * 1.5 - k * .5)
            if u <= 0: continue
            ang = a0; tx_, ty_ = cx_ + math.cos(ang) * R * .82 * rr, cy_ + math.sin(ang) * R * 1.05 * rr
            sx_, sy_ = cx_ + math.cos(ang) * 1400, cy_ + math.sin(ang) * 1400
            e = 1 - (1 - u) ** 3; x = sx_ + (tx_ - sx_) * e; y = sy_ + (ty_ - sy_) * e
            c.drawCircle(x, y, 9, P(col(205, 160, 90), a * (.6 + .4 * (u >= 1))))
        c.drawPath(ring, P(col(170, 124, 60), a * .9 * S["feed"], Style=skia.Paint.kStroke_Style, StrokeWidth=60 * S["feed"]))
    # النواة: القلب نفسه
    inner = .3 + .6 * S["lit_in"] - .25 * S["feed"] * (1 - S["ignite"]) + .7 * S["ignite"]
    gem(c, cx_, cy_, 110, GOLD, a, inner=max(.05, inner), dark_core=max(0, .7 * S["feed"] * (1 - S["ignite"]) + .4 * S["dim"] * (1 - S["lit_in"])))
    if S["pulse_t"] >= 0 and S["feed"] == 0:     # تيار نور من الوالد يدخل من الأعلى ويصل للنواة
        for k in range(26):
            u = (S["pulse_t"] * .55 + k / 26) % 1.; x = cx_ - 520 + 520 * u + 30 * math.sin(k * 2.1 + t * 3); y = cy_ - 760 + 760 * u
            c.drawCircle(x, y, 7 + 5 * (k % 3), glow(col(255, 240, 200), a * .8 * (1 - u * .3), 6))
    if S["ignite"] > 0:
        for k in range(16):
            ang = k * math.pi / 8 + t * .2; L = 140 + 900 * S["ignite"]
            c.drawLine(cx_ + math.cos(ang) * 140, cy_ + math.sin(ang) * 140, cx_ + math.cos(ang) * L, cy_ + math.sin(ang) * L,
                       P(GOLD_L, a * .5 * S["ignite"], Style=skia.Paint.kStroke_Style, StrokeWidth=6, StrokeCap=skia.Paint.kRound_Cap))
        c.drawCircle(cx_, cy_, 200 + 400 * S["ignite"], glow(GOLD_L, a * .4 * S["ignite"], 120))

def state(t):
    S = {}
    S["child_a"] = .65 + .35 * ss(prog("appear", t, "b", 1.2)); S["parent_a"] = ss(prog("appear", t, "a", 1.2))
    fa = next((b_ for b_ in BEATS if "a" in (b_.get("subject"), b_.get("target")) and b_["meaning"] not in STATIONS), None)   # الشخص يظهر أول ما يدخل القصة، حتى بلا «appear»
    if fa and t >= fa["t"]: S["parent_a"] = max(S["parent_a"], ss((t - fa["t"]) / 1.2))
    if SOLO: S["parent_a"] = .65 + .35 * S["parent_a"]   # نور الولد يبان من أول إطار
    S["figs"] = 1.
    th_ = since("thin", None, t); dm = since("dim", "b", t); bf = since("break_free", None, t); pu = since("pulse", None, t)
    S["distract"] = ss(prog("distract", t, None, 1.)) * (1 - ss(prog("break_free", t, None, .9)))
    dis = since("distract", None, t)
    S["swarm"] = cl((t - dis["t"]) / 4.) if dis else 0.
    stages = (t - dis["t"]) / max(1., (bf["t"] if bf else t + 1) - dis["t"]) if dis else 0.
    S["drag"] = (sum(spring((stages - s0) * 4) for s0 in (0., .33, .66)) / 3) * (1 - ss(prog("break_free", t, None, 1.)))   # يتجر على 3 مراحل
    S["strain"] = ss(prog("thin", t, None, 2.)) * (1 - ss(prog("break_free", t, None, .8)))
    S["thread"] = ss(prog("connect", t, None, 1.)) * (1 - .55 * S["strain"])
    if bf: S["thread"] = max(S["thread"], .3 + .7 * ss((t - bf["t"]) / 1.2))
    S["scatter"] = prog("break_free", t, None, 1.4); S["bow"] = .8 * S["distract"]
    S["approach"] = spring(prog("approach", t, None, 1.6)) if since("approach", None, t) else 0.
    S["dim"] = ss(prog("dim", t, "b", 1.4)) * (1 - (ss((t - pu["t"]) / 1.4) if (pu and dm and pu["t"] > dm["t"]) else 0))
    S["lit_in"] = ss((t - pu["t"]) / 2.) if pu else 0.
    S["pulse_t"] = (t - pu["t"]) if pu else -1
    S["feed"] = ss(prog("feed_shell", t, None, 3.5)); S["ignite"] = ss(prog("ignite", t, None, 1.6))
    S["guard"] = ss(prog("guard", t, None, 1.6)); S["net"] = ss(prog("pull_out", t, None, 2.)) * (1 - ss(prog("dive", t, None, .45)) if last_of(("dive",), t) and last_of(("dive",), t)["t"] > (last_of(("pull_out",), t) or {"t": -1})["t"] else 1) if last_of(("pull_out",), t) else 0.
    S["embrace"] = ss(prog("hold", t, None, 1.5)) + ss(prog("guard", t, None, 1.5)) * .8; S["embrace"] = 0. if SOLO else cl(S["embrace"])
    if S["ignite"] > 0: S["dim"] = 0.
    S["seed"] = ss(prog("plant", t, None, 1.)) if since("plant", None, t) else 0.
    S["grow"] = ss(prog("grow", t, None, 3.)) if since("grow", None, t) else 0.
    S["wither"] = ss(prog("wither", t, None, 2.)) if since("wither", None, t) else 0.
    S["reach"] = ss(prog("distract", t, None, 1.)) * (1 - ss(prog("thin", t, None, 1.2))) if since("distract", None, t) else 0.   # الولد يمد يده لأبيه
    S["kneel"] = ss(prog("approach", t, None, 1.4)) if since("approach", None, t) else 0.      # الأب ينزل لمستوى ولده
    return S

def diamond_path(x, y, r):
    d = skia.Path(); d.moveTo(x, y - r * 1.3); d.lineTo(x + r, y); d.lineTo(x, y + r * 1.3); d.lineTo(x - r, y); d.close(); return d

def draw_world(c, t):
    global PHRASES
    if "PHRASES" not in globals(): PHRASES = []
    cam = camera(t); S = state(t); md, k, b = mode(t); S["mode"] = md
    c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, CY), 1300, [col(6, 22, 18), col(1, 5, 4)], [0, 1])))
    if md in ("outside",):
        outside(c, t, cam, S)
    elif md == "dive":       # نغوص في قلب الولد: الجوهرة تكبر حتى تملأ الصورة، ومن وجهها يبان الداخل (بلا تلاشي)
        pc = outside(c, t, cam, S)
        if pc and k > .35:
            r = 24 * pc[2]; c.save(); c.clipPath(diamond_path(pc[0], pc[1], r * .9), skia.ClipOp.kIntersect, True)
            inside(c, t, S, 1.); c.restore()
    elif md == "inside":
        t_in = b["t"] + 1.3 if b else t
        z_ = 1 + .18 * ss((t - t_in) / 8.) + sum(.05 * math.exp(-(t - ps) * 3.5) for ps in PHRASES if t >= ps)
        c.save(); c.translate(W / 2, CY); c.rotate(6 * math.sin((t - t_in) * .35)); c.scale(z_, z_); c.translate(-W / 2, -CY)
        inside(c, t, S); c.restore()
    elif md == "exit":       # نخرج من القلب: الداخل ينكمش في وجه الجوهرة والكون يبان حوله
        pc = outside(c, t, cam, S)
        gx, gy = (pc[0], pc[1]) if pc else (W / 2, CY)
        r = 4000 * (1 - ss(k)) ** 2 + 24 * (pc[2] if pc else 1); c.save(); c.clipPath(diamond_path(gx, gy, r), skia.ClipOp.kIntersect, True); inside(c, t, S, 1 - k * .3); c.restore()
    # غبار قريب من الكاميرا (عمق الميدان: مغبّش ويتحرك أسرع)
    for (x, y, z, kk) in DUST:
        pr = proj((x + 30 * math.sin(t * .2 + kk * 9), y, z), cam) if md != "inside" else (W / 2 + x * .5, CY + y * .5 + 30 * math.sin(t * .3 + kk * 7), .9)
        if not pr or not (-60 < pr[0] < W + 60 and -60 < pr[1] < SH + 60): continue
        rr = max(1., 4 * pr[2]); blur = max(0., (pr[2] - .9) * 6)
        c.drawCircle(pr[0], pr[1], rr, glow(GOLD_L if md in ("inside",) else CREAM, .25 * min(1, kk + .3), blur + .6))
    # المنطقة العلوية فارغة لاسم القناة، وتظليل الأطراف
    c.drawRect(skia.Rect(0, 0, W, 230), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, 230)], [0xEE010504, 0x00010504])))
    c.drawRect(skia.Rect(0, 0, W, SH), skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, CY), 1000, [0x00000000, 0x99000000], [.55, 1.])))

# ── الكتابة مع الكلمة المفتاح ──
FD = os.path.join(ROOT, "fonts")
class Face:
    def __init__(self, path):
        blob = hb.Blob.from_file_path(path); face = hb.Face(blob); self.hb = hb.Font(face); self.upem = face.upem; self.tf = skia.Typeface.MakeFromFile(path)
    def has(self, ch): return ch.isspace() or bool(self.hb.get_nominal_glyph(ord(ch)))
    def blob(self, text, size):
        text = "".join(ch if self.has(ch) else " " for ch in (text or " ")) or " "        # حرف ماشي في الخط = فراغ (لا مربعات فارغة)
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
def _key(k):
    i = at_word(k); q = [norm(x) for x in str(k).split() if norm(x)]
    return i if q and sum(sim(a, b) for a, b in zip(q, NW[i:i + len(q)])) / len(q) >= .85 else None
KEYS = {i for i in map(_key, SB.get("keywords", [])) if i is not None}       # تضيء الكلمة فقط إذا وافقت الكلمة المفتاح فعلًا
def groups():
    gs, cur, cw = [], [], 0
    for i, w in enumerate(WORDS):
        if CUT.search(w["w"]): continue
        b = AMIRI.blob(CLEAN(w["w"]), 64)[1] + 20; cur.append((i, w)); cw += b
        if cw > 1600 or (w["w"].endswith((".", "؟", "،")) and cw > 800): gs.append(cur); cur, cw = [], 0
    if cur: gs.append(cur)
    return gs
GROUPS = groups(); BOX = (60, 1420, W - 60, 1700)
PHRASES = [g[0][1]["t"] / 1000. for g in GROUPS]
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

HEAD = PLEX6.blob(BRAND.get("channel", ""), 36); _lt = re.sub(r"\s+", " ", digits(re.sub(r"[^\u0600-\u06FF0-9\s،]", " ", st["lesson"]))).strip()   # ما لا يوجد في الخط (شرطات، أقواس) يُحذف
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
    for txt, fs, yy, colr, face in ((BRAND.get("channel", ""), 110, 900, col(0, 79, 67), AMIRI), (BRAND.get("outro_line", ""), 34, 1010, col(120, 90, 40), PLEX6)):
        b, wd = face.blob(txt, fs); c.drawTextBlob(b, W / 2 - wd / 2, yy, P(colr, k))
    gem(c, W / 2, 700, 46, GOLD, k, inner=.8)

surf = skia.Surface(W, H)
def _bind(): STN.bind(globals())
_bind()
def render_at(t, captions=True):
    c = surf.getCanvas(); c.clear(0xFF000000)
    c.save(); c.clipRect(skia.Rect(0, 0, W, SH)); draw_world(c, min(t, VOICE_END + HOLD)); c.restore()
    chrome(c)
    if captions and not NOCAP: caption(c, t)
    if t > END - OUTRO: outro(c, t)
    return surf.makeImageSnapshot()

if STILLS:
    ts = SB.get("stills") or [b["t"] + .8 for b in BEATS[:: max(1, len(BEATS) // 6)]][:6]
    errs = []
    for n, t in enumerate(ts[:6]):
        render_at(t).save(os.path.join(OUT, f"still_{n}.jpg"), skia.kJPEG, 90)
        QA = []; STN.QA = QA; render_at(t, False).save(os.path.join(OUT, f"key_{n}.jpg"), skia.kJPEG, 88)
        heads = [q for q in QA if q[0] == "head"]
        for hd in heads:          # شخص رئيسي مقطوع على حافة الصورة
            fx = max(0, min(hd[3], W) - max(hd[1], 0)) * max(0, min(hd[4], SH) - max(hd[2], 230)) / max(1, (hd[3] - hd[1]) * (hd[4] - hd[2]))
            if hd[5] > 120 and 0 < fx < .5:
                errs.append(f"still {n} ({t:.1f}s): a person is cut at the frame edge")
                if os.environ.get("QA_DEBUG"): print("cut", [round(x) for x in hd[1:]])
        for q in QA:            # فحص التخطيط: ما يخرج من الصورة وما يغطي رأس شخص
            if q[0] in ("tree", "obj"):
                w_, h_ = max(1, q[3] - q[1]), max(1, q[4] - q[2])
                inside_ = max(0, min(q[3], W) - max(q[1], 0)) * max(0, min(q[4], SH) - max(q[2], 230)) / (w_ * h_)
                if inside_ < .85: errs.append(f"still {n} ({t:.1f}s): {q[0]} goes out of the frame ({round(100 * (1 - inside_))}% outside)")
            if q[0] == "tree":
                for hd in heads:
                    if q[1] < hd[3] and hd[1] < q[3] and q[2] < hd[4] and hd[2] < q[4] - (q[4] - q[2]) * .0:
                        if not (hd[3] < q[1] + (q[3] - q[1]) * .25 or hd[1] > q[3] - (q[3] - q[1]) * .25): errs.append(f"still {n} ({t:.1f}s): the tree covers a person's head")
        QA = None; STN.QA = None
    def _area(q): return max(0, min(q[3], W) - max(q[1], 0)) * max(0, min(q[4], SH) - max(q[2], 230))
    def _seen(Q): return any(q[0] != "crowd" and _area(q) > 300 for q in Q) or sum(1 for q in Q if q[0] == "crowd" and _area(q) > 60) >= 3
    empty = []
    for i_ in range(int((VOICE_END + HOLD) / .5)):       # كل نصف ثانية: لازم يكون في الصورة شخص أو مشهد أو قلب
        t_ = i_ * .5; QA = []; STN.QA = QA
        cv = surf.getCanvas(); cv.save(); cv.clipRect(skia.Rect(0, 0, W, SH)); draw_world(cv, t_); cv.restore()
        if not _seen(QA): empty.append(t_)
        QA = None; STN.QA = None
    if empty: errs.append(f"empty frames (no person, scene or heart) at {', '.join(f'{x:.1f}s' for x in empty[:8])}")
    json.dump({"ok": not errs, "errors": errs}, open(os.path.join(OUT, "layout_qa.json"), "w"), ensure_ascii=False, indent=1)
    print("لقطات ثابتة:", len(ts[:6]), "| فحص التخطيط:", "سليم" if not errs else "; ".join(errs)); sys.exit(0)

SR = 48000
with wave.open(st["voice"]) as w: voice = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
n = int(END * SR) + SR; mix = np.zeros(n, np.float32); mix[:min(n, len(voice))] += voice[:n]
def tone(f, sec, amp, decay=3.):
    tt = np.arange(int(sec * SR)) / SR; return ((np.sin(2 * math.pi * f * tt) + .3 * np.sin(2 * math.pi * f * 2.01 * tt)) * np.exp(-tt * decay) * amp).astype(np.float32)
a = int((END - OUTRO) * SR); x = tone(523, 1.8, .06, 2.); mix[a:a + len(x)] += x[:max(0, n - a)]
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

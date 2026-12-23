"""محطات الموشن: كل محطة مشهد في مكان آخر من الفضاء (طريق يتفرع، ميزان، باب، سراج، جدار، مطر، سلسلة، مرآة، جمع).
الكاميرا تسافر لها، فتتبدل الصورة. كل محطة تُرسم بالإحداثيات حول أصلها O، وحجمها داخل الإطار (العرض ±380، الارتفاع -380..440).
تُربط بالرسام بـ bind(globals()) لتستعمل P و glow و proj و figure و gem والألوان.
كل محطة تسجل إطارها في QA (فحص الخروج من الصورة والتغطية)."""
import math, random

def bind(g): globals().update({k: v for k, v in g.items() if not k.startswith("__")})

R_ = random.Random(11)
DROPS = [(R_.uniform(-420, 420), R_.random(), R_.uniform(.7, 1.3)) for _ in range(80)]
CRACKS = [[(R_.uniform(-380, 380), 0)] for _ in range(9)]
for cr in CRACKS:
    for _ in range(4): cr.append((cr[-1][0] + R_.uniform(-50, 50), cr[-1][1] + R_.uniform(6, 22)))
SPROUTS = [(R_.uniform(-360, 360), R_.uniform(.6, 1.2), R_.random()) for _ in range(16)]
CROWD = [((c_ - 2) * 150 + (r_ % 2) * 40, -120 + r_ * 150, .75 + r_ * .18) for r_ in range(3) for c_ in range(5)]


def _p(O, x, y, cam, z=0.): return proj((O[0] + x, O[1] + y, O[2] + z), cam)


def _box(name, pts):
    if QA is None or not pts: return
    xs = [p[0] for p in pts if p]; ys = [p[1] for p in pts if p]
    if xs: QA.append((name, min(xs), min(ys), max(xs), max(ys)))


def _fig(c, O, cam, x, y, h, color, a, **kw):
    pr = _p(O, x, y, cam)
    if pr: return figure(c, pr[0], pr[1], h * pr[2], color, a, **kw), pr
    return None, None


def _stroke(c, pts, color, a, w):
    pts = [p for p in pts if p]
    if len(pts) < 2: return
    pa = skia.Path(); pa.moveTo(pts[0][0], pts[0][1])
    for p in pts[1:]: pa.lineTo(p[0], p[1])
    c.drawPath(pa, P(color, a, Style=skia.Paint.kStroke_Style, StrokeWidth=w, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join))
    return pa


def _flame(c, x, y, s, a):
    c.drawCircle(x, y, 26 * s, glow(GOLD_L, .7 * a, 14 * s))
    fl = skia.Path(); fl.moveTo(x, y - 26 * s); fl.cubicTo(x + 12 * s, y - 8 * s, x + 10 * s, y + 8 * s, x, y + 10 * s)
    fl.cubicTo(x - 10 * s, y + 8 * s, x - 12 * s, y - 8 * s, x, y - 26 * s); c.drawPath(fl, P(col(255, 236, 180), a))


def path_split(c, O, cam, k, t, a=1.):
    """طريق من نور يتفرع: الشخص يمشي ويختار الطريق المضيء، والآخر يخفت."""
    base = [(_p(O, x, y, cam)) for x, y in ((0, 430), (0, 200), (0, 40))]
    lit = [_p(O, x, y, cam) for x, y in ((0, 40), (110, -120), (240, -300), (300, -380))]
    dark = [_p(O, x, y, cam) for x, y in ((0, 40), (-110, -120), (-240, -300), (-300, -380))]
    s = base[0][2] if base[0] else 1
    for pts, colr, al, w in ((base, GOLD, .7, 34), (lit, GOLD_L, .5 + .5 * k, 30), (dark, col(70, 80, 90), .7 * (1 - .7 * k), 30)):
        pa = _stroke(c, pts, colr, al * a, w * s)
        if pa and colr != col(70, 80, 90): c.drawPath(pa, glow(colr, .35 * al * a, 12 * s))
    for i in range(10):        # ظلال على الطريق المظلم
        q = dark[min(3, 1 + i % 3)]
        if q: c.drawCircle(q[0] + 30 * math.sin(i * 2 + t), q[1] + 20 * math.cos(i * 3 + t), 9 * s, P(DARK, .8 * a * (1 - .6 * k)))
    u = min(1., k * 1.6); v = max(0., k * 1.6 - 1) / .6           # يمشي للمفترق ثم يطلع في الطريق المضيء
    x, y = (0, 400 - 360 * u) if v <= 0 else (110 * min(1, v * 1.4), 40 - 160 * min(1, v * 1.4))
    _fig(c, O, cam, x, y - 120, 300 * (1 - .25 * u - .2 * v), CREAM, a, face=1 if v > 0 else 1)
    _box("obj", base + lit + dark)


def scale(c, O, cam, k, t, a=1.):
    """ميزان: حبات نور تنزل في الكفة اليمنى فتميل."""
    ang = -0.24 * min(1, k * 1.3)
    piv = _p(O, 0, -220, cam); bot = _p(O, 0, 380, cam)
    if not piv or not bot: return
    s = piv[2]
    c.drawLine(piv[0], piv[1], bot[0], bot[1], P(GOLD, a, StrokeWidth=12 * s))
    c.drawRect(skia.Rect(bot[0] - 120 * s, bot[1], bot[0] + 120 * s, bot[1] + 22 * s), P(GOLD, a))
    L = 330 * s; dx, dy = math.cos(ang) * L, -math.sin(ang) * L
    ends = [(piv[0] - dx, piv[1] - dy), (piv[0] + dx, piv[1] + dy)]
    c.drawLine(ends[0][0], ends[0][1], ends[1][0], ends[1][1], P(GOLD_L, a, StrokeWidth=10 * s, StrokeCap=skia.Paint.kRound_Cap))
    c.drawCircle(piv[0], piv[1], 16 * s, P(GOLD_L, a))
    for j, (ex, ey) in enumerate(ends):
        py = ey + 200 * s
        for sx in (-90, 90): c.drawLine(ex, ey, ex + sx * s, py, P(GOLD, .7 * a, StrokeWidth=3 * s))
        pan = skia.Path(); pan.moveTo(ex - 110 * s, py); pan.quadTo(ex, py + 70 * s, ex + 110 * s, py); pan.close()
        c.drawPath(pan, P(GOLD if j else col(90, 85, 80), .9 * a))
        if j:          # حبات نور تملأ الكفة
            n = int(30 * k)
            for i in range(n): c.drawCircle(ex + ((i * 37) % 160 - 80) * s * .9, py + 8 * s - (i // 8) * 10 * s, 7 * s, glow(GOLD_L, .9 * a, 3 * s))
            if k < .9:
                for i in range(4):
                    fy = ((t * 1.4 + i * .25) % 1.)
                    c.drawCircle(ex + (i - 1.5) * 30 * s, py - 380 * s * (1 - fy), 8 * s, glow(GOLD_L, a, 4 * s))
        else:
            for i in range(5): c.drawCircle(ex + (i - 2) * 26 * s, py + 4 * s, 11 * s, P(DARK, .9 * a))
    _box("obj", [_p(O, -440, -300, cam), _p(O, 440, 420, cam)])


def door(c, O, cam, k, t, a=1., closing=False):
    """باب من نور: ينفتح ويفيض منه الضوء على شخص يدخل، أو ينغلق ويضيق ضوءه."""
    op = (1 - k) if closing else k
    tl, br = _p(O, -170, -380, cam), _p(O, 170, 300, cam)
    if not tl or not br: return
    s = tl[2]; x0, y0, x1, y1 = tl[0], tl[1], br[0], br[1]
    if op > .02:
        gap = (x1 - x0) * op
        c.drawRect(skia.Rect(x0, y0, x0 + gap, y1), P(col(255, 236, 190), .9 * a))
        c.drawCircle((x0 + x1) / 2, (y0 + y1) / 2, 420 * s * op, glow(GOLD_L, .5 * a * op, 140 * s))
        for i in range(9):      # أشعة على الأرض
            ang = math.pi / 2 + (i - 4) * .16
            c.drawLine(x0 + gap / 2, y1, x0 + gap / 2 + math.cos(ang) * 600 * s * op, y1 + math.sin(ang) * 260 * s, P(GOLD_L, .25 * a * op, StrokeWidth=14 * s))
    panel_w = (x1 - x0) * (1 - op)
    c.drawRect(skia.Rect(x1 - panel_w, y0, x1, y1), P(col(30, 50, 44), a))
    c.drawRect(skia.Rect(x0 - 16 * s, y0 - 16 * s, x1 + 16 * s, y1), P(GOLD, a, Style=skia.Paint.kStroke_Style, StrokeWidth=12 * s))
    if not closing:
        u = min(1, k * 1.2)
        _fig(c, O, cam, -40 + 40 * u, 330 - 60 * u, 300 - 60 * u, CREAM, a * (1 - .5 * max(0, k - .8) / .2), face=1)
    _box("obj", [tl, br, _p(O, -190, -400, cam), _p(O, 190, 320, cam)])


def lamp(c, O, cam, k, t, a=1.):
    """سراج يمر من شخص لآخر، وقلب الثاني يضوي."""
    ha, pa_ = _fig(c, O, cam, -200, 60, 380, CREAM, a, face=1, reach=min(1, k * 2))
    hb, pb_ = _fig(c, O, cam, 210, 90, 330, GOLD_L, a * (.6 + .4 * min(1, k * 1.5)), face=-1, reach=min(1, max(0, k - .3) * 2))
    if not pa_ or not pb_: return
    s = pa_[2]
    u = min(1, max(0, (k - .15) / .55))
    x = pa_[0] + 120 * s + (pb_[0] - pa_[0] - 230 * s) * u; y = pa_[1] - 40 * s - math.sin(u * math.pi) * 120 * s
    _flame(c, x, y, s * 1.4, a)
    for j, (pr, lit) in enumerate(((pa_, 1.), (pb_, min(1, max(0, (k - .65) / .3))))):
        gem(c, pr[0], pr[1], 22 * pr[2], GOLD, a, inner=.3 + .6 * lit)
        if j and lit > 0: c.drawCircle(pr[0], pr[1], 160 * pr[2] * lit, glow(GOLD_L, .35 * a * lit, 60 * pr[2]))
    _box("obj", [_p(O, -330, -120, cam), _p(O, 330, 330, cam)])


def wall(c, O, cam, k, t, a=1.):
    """جدار ذهبي يرتفع طوبة طوبة ويحمي شخصًا صغيرًا من نقاط مظلمة."""
    _fig(c, O, cam, 0, 400 - 300 * .6, 300, CREAM, a, face=1)       # واقف على الأرض وراء الجدار
    cols, rows, bw, bh = 7, 6, 100, 48
    n = cols * rows; shown = k * n * 1.05
    for i in range(n):
        r, cc = divmod(i, cols)
        kk = max(0., min(1., shown - i))
        if kk <= 0: break
        x = -cols * bw / 2 + cc * bw + (bw / 2 if r % 2 else 0); y = 400 - (r + 1) * bh
        if x + bw > cols * bw / 2 + 10: continue
        drop = (1 - kk) ** 2 * 260
        p1, p2 = _p(O, x + 3, y - drop + 3, cam, -120), _p(O, x + bw - 3, y + bh - drop - 3, cam, -120)
        if p1 and p2:
            c.drawRect(skia.Rect(p1[0], p1[1], p2[0], p2[1]), P(GOLD, a * kk))
            c.drawRect(skia.Rect(p1[0], p1[1], p2[0], p2[1]), P(GOLD_L, a * kk * .8, Style=skia.Paint.kStroke_Style, StrokeWidth=2))
    top = 400 - min(rows, shown / cols) * bh
    for i in range(14):        # نقاط مظلمة ترتد عن الجدار
        ph = (t * .6 + i * .37) % 1.
        x = -420 + 120 * ph if i % 2 else 420 - 120 * ph; y = 380 - (i * 47) % 300
        hit = y > top
        pr = _p(O, x if not hit else x * (1 - .2 * ph), y, cam, -200)
        if pr: c.drawCircle(pr[0], pr[1], 12 * pr[2], P(DARK, .9 * a))
    _box("obj", [_p(O, -360, 100, cam, -120), _p(O, 360, 410, cam, -120)])


def rain(c, O, cam, k, t, a=1.):
    """مطر على أرض يابسة متشققة: الشقوق تلتئم وتطلع براعم من نور."""
    g1, g2 = _p(O, -460, 300, cam), _p(O, 460, 440, cam)
    if not g1 or not g2: return
    s = g1[2]
    dry = col(90, 70, 45); wet = col(20, 80, 60)
    m = min(1, k * 1.3)
    rc = tuple(int(dry >> sh & 255) * (1 - m) + int(wet >> sh & 255) * m for sh in (16, 8, 0))
    c.drawRect(skia.Rect(g1[0], g1[1], g2[0], g2[1]), P(col(int(rc[0]), int(rc[1]), int(rc[2])), a))
    for cr in CRACKS:
        _stroke(c, [_p(O, x, 310 + y, cam) for x, y in cr], col(40, 28, 18), a * (1 - m), 4 * s)
    if k < .97:
        for x, ph, sp in DROPS:
            y = -380 + ((t * sp * 1.2 + ph) % 1.) * 680
            p1, p2 = _p(O, x, y, cam), _p(O, x - 6, y + 34, cam)
            if p1 and p2: c.drawLine(p1[0], p1[1], p2[0], p2[1], P(col(190, 220, 255), .7 * a * min(1, k * 4), StrokeWidth=2.5 * s))
    for x, hgt, ph in SPROUTS:        # براعم
        g = max(0., min(1., (k - .35 - ph * .3) / .4))
        if g <= 0: continue
        b0, b1 = _p(O, x, 305, cam), _p(O, x + 10, 305 - 90 * hgt * g, cam)
        if b0 and b1:
            c.drawLine(b0[0], b0[1], b1[0], b1[1], P(col(150, 220, 130), a, StrokeWidth=4 * s))
            for sx in (-1, 1): c.drawCircle(b1[0] + sx * 10 * s, b1[1] + 6 * s, 9 * s * g, glow(GOLD_L, a, 3 * s))
    _box("obj", [g1, g2])


def chain_break(c, O, cam, k, t, a=1.):
    """سلسلة تلف الشخص: حلقاتها تتكسر وتطيح، ويستقيم ويضوي."""
    br = max(0., (k - .35) / .4)
    _, pr = _fig(c, O, cam, 0, 20, 420, CREAM, a, bow=.6 * (1 - min(1, br)), face=1)
    if not pr: return
    gem(c, pr[0], pr[1], 26 * pr[2], GOLD, a, inner=.15 + .8 * min(1, br), dark_core=.6 * (1 - min(1, br)))
    for row, yy in enumerate((0, 140)):
        for i in range(13):
            x = -330 + i * 55; fall = max(0., br * 1.6 - (abs(i - 6) / 6) * .6) ** 2 * 500
            q = _p(O, x + (i - 6) * 20 * min(1, br), yy + fall, cam, -60)
            if not q: continue
            ang = (i % 2) * 90 + fall * .3
            c.save(); c.translate(q[0], q[1]); c.rotate(ang)
            c.drawOval(skia.Rect(-20 * q[2], -11 * q[2], 20 * q[2], 11 * q[2]), P(col(150, 150, 160), a * max(0, 1 - fall / 600), Style=skia.Paint.kStroke_Style, StrokeWidth=6 * q[2]))
            c.restore()
    for sx in (-1, 1):
        po = _p(O, sx * 380, 60, cam, -60)
        if po: c.drawRect(skia.Rect(po[0] - 10, po[1] - 200 * po[2], po[0] + 10, po[1] + 260 * po[2]), P(col(60, 60, 70), a * (1 - min(1, br))))
    if br > 0: c.drawCircle(pr[0], pr[1], 260 * pr[2] * min(1, br), glow(GOLD_L, .3 * a, 80 * pr[2]))
    _box("obj", [_p(O, -400, -200, cam, -60), _p(O, 400, 330, cam, -60)])


def mirror(c, O, cam, k, t, a=1.):
    """مرآة: الشخص يقابلها، وصورته تبيّن قلبه (خافت ثم يضوي)."""
    lit = min(1, max(0, (k - .3) / .5))
    _, pr = _fig(c, O, cam, -170, 60, 380, CREAM, a, face=1)
    m1, m2 = _p(O, 40, -300, cam), _p(O, 360, 360, cam)
    if not m1 or not m2 or not pr: return
    rect = skia.Rect(m1[0], m1[1], m2[0], m2[1])
    c.drawOval(rect, P(col(12, 40, 36), a)); c.save(); c.clipPath(skia.Path().addOval(rect), skia.ClipOp.kIntersect, True)
    rp = _p(O, 230, 60, cam)
    if rp:
        figure(c, rp[0], rp[1], 340 * rp[2], col(200, 220, 230), a * .7, face=-1)
        gem(c, rp[0], rp[1], 22 * rp[2], GOLD, a, inner=.1 + .85 * lit, dark_core=.7 * (1 - lit))
    c.restore()
    c.drawOval(rect, P(GOLD, a, Style=skia.Paint.kStroke_Style, StrokeWidth=10 * m1[2]))
    c.drawOval(rect, glow(GOLD_L, .3 * a, 10 * m1[2]))
    gem(c, pr[0], pr[1], 22 * pr[2], GOLD, a, inner=.1 + .85 * lit, dark_core=.7 * (1 - lit))
    _box("obj", [m1, m2, _p(O, -300, -130, cam)])


def crowd_spread(c, O, cam, k, t, a=1.):
    """جمع من أشخاص خافتين: واحد يضوي، والنور ينتقل من شخص لشخص."""
    center = CROWD[7]
    d_max = max(math.hypot(x - center[0], y - center[1]) for x, y, _ in CROWD)
    pts = []
    for x, y, sc_ in sorted(CROWD, key=lambda q: q[1]):
        d = math.hypot(x - center[0], y - center[1]) / d_max
        lit = max(0., min(1., (k * 1.25 - d) / .2))
        _, pr = _fig(c, O, cam, x, y, 230 * sc_, CREAM if lit > .5 else col(120, 140, 135), a * (.45 + .55 * lit), face=1 if x < 0 else -1)
        if pr:
            gem(c, pr[0], pr[1], 14 * pr[2] * sc_, GOLD, a, inner=.1 + .8 * lit, dark_core=.6 * (1 - lit))
            if 0 < lit < 1: c.drawCircle(pr[0], pr[1], 90 * pr[2], glow(GOLD_L, .5 * a * (1 - lit), 30 * pr[2]))
            pts.append(pr)
    _box("obj", [_p(O, -380, -260, cam), _p(O, 380, 420, cam)])


DRAW = {"path_split": path_split, "scale": scale, "door": door, "lamp": lamp, "wall": wall, "rain": rain,
        "chain_break": chain_break, "mirror": mirror, "crowd_spread": crowd_spread}


# ══════════ أشياء يومية: ناس عاديين من اليوم بوقفات (جلوس، ركوع، سجود، دعاء، نوم) وأشياء تُعرف (صحن، كتاب، سجادة، ساعة، نافذة، باب) ══════════
# الوقفات: مفاصل بوحدات من طول الشخص h، الأصل عند القدمين على الأرض، y للأعلى سالب. منظر جانبي للصلاة، أمامي للباقي.
J = ("head", "neck", "sh", "el", "ha", "hip", "kn", "ft")
POSES = {
    "stand": {"head": (0, -.9), "neck": (0, -.8), "sh": (.0, -.77), "el": (.03, -.6), "ha": (.03, -.44), "hip": (0, -.47), "kn": (.01, -.24), "ft": (0, 0)},
    "qiyam": {"head": (0, -.9), "neck": (0, -.8), "sh": (.0, -.77), "el": (.07, -.64), "ha": (.06, -.6), "hip": (0, -.47), "kn": (.01, -.24), "ft": (0, 0)},
    "ruku":  {"head": (.42, -.5), "neck": (.33, -.5), "sh": (.3, -.5), "el": (.2, -.38), "ha": (.08, -.27), "hip": (0, -.48), "kn": (.02, -.24), "ft": (0, 0)},
    "sujud": {"head": (.37, -.05), "neck": (.3, -.1), "sh": (.26, -.13), "el": (.24, -.05), "ha": (.31, -.01), "hip": (-.05, -.27), "kn": (.02, -.02), "ft": (-.2, 0)},
    "julus": {"head": (-.01, -.62), "neck": (-.01, -.53), "sh": (-.01, -.5), "el": (.07, -.33), "ha": (.17, -.13), "hip": (-.05, -.2), "kn": (.18, -.04), "ft": (-.17, 0)},
    "dua":   {"head": (0, -.9), "neck": (0, -.8), "sh": (.0, -.77), "el": (.12, -.68), "ha": (.15, -.82), "hip": (0, -.47), "kn": (.01, -.24), "ft": (0, 0)},
    "sit":   {"head": (0, -.57), "neck": (0, -.47), "sh": (0, -.44), "el": (.07, -.29), "ha": (.17, -.2), "hip": (0, -.12), "kn": (.24, -.05), "ft": (.04, -.01)},
    "read":  {"head": (.04, -.56), "neck": (.01, -.47), "sh": (0, -.44), "el": (.11, -.31), "ha": (.21, -.33), "hip": (0, -.12), "kn": (.24, -.05), "ft": (.04, -.01)},
    "lie":   {"head": (-.42, -.1), "neck": (-.33, -.1), "sh": (-.3, -.1), "el": (-.15, -.08), "ha": (-.02, -.08), "hip": (0, -.1), "kn": (.22, -.1), "ft": (.44, -.08)},
    "phone": {"head": (.08, -.52), "neck": (.03, -.45), "sh": (.01, -.43), "el": (.1, -.29), "ha": (.17, -.36), "hip": (0, -.12), "kn": (.24, -.05), "ft": (.04, -.01)},
}
PRAYER = ["qiyam", "ruku", "qiyam", "sujud", "julus", "sujud", "qiyam"]


def pose_at(seq, u):
    """تنقّل ناعم بين وقفات متتالية (u من 0 إلى 1 على كامل السلسلة)."""
    u = max(0., min(.9999, u)) * (len(seq) - 1); i = int(u); f = u - i; f = f * f * (3 - 2 * f)
    a, b = POSES[seq[i]], POSES[seq[min(i + 1, len(seq) - 1)]]
    return {j: (a[j][0] + (b[j][0] - a[j][0]) * f, a[j][1] + (b[j][1] - a[j][1]) * f) for j in J}


def body(c, O, cam, x, y, h, pose, color, a, face=1, z=0.):
    """شخص من نور بوقفة: أطراف سميكة شفافة بحافة مضيئة، ورأس دائري، وقلب جوهرة. بلا ملامح."""
    def P_(j): q = pose[j]; return _p(O, x + face * q[0] * h, y + q[1] * h, cam, z)
    pts = {j: P_(j) for j in J}
    if any(v is None for v in pts.values()): return None
    s = pts["hip"][2]; w = h * s
    def seg(chain, wid):
        pa = skia.Path(); pa.moveTo(pts[chain[0]][0], pts[chain[0]][1])
        for j in chain[1:]: pa.lineTo(pts[j][0], pts[j][1])
        out = skia.Path(); skia.Paint(Style=skia.Paint.kStroke_Style, StrokeWidth=w * wid, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join).getFillPath(pa, out)
        return out
    back = dict(pts); back["el"] = (pts["el"][0] - face * w * .03, pts["el"][1] + w * .01); back["ha"] = (pts["ha"][0] - face * w * .03, pts["ha"][1] + w * .01)
    pts_b = back
    fat = seg(("neck", "hip"), .13)                                         # جذع أعرض، أطراف أرق
    for ch, wid in ((("hip", "kn", "ft"), .075), (("sh", "el", "ha"), .055)):
        fat = skia.Op(fat, seg(ch, wid), skia.PathOp.kUnion_PathOp) or fat
    pts_save = pts; pts = pts_b; arm2 = seg(("sh", "el", "ha"), .05); pts = pts_save
    c.drawPath(arm2, P(color, a * .14)); c.drawPath(arm2, P(color, a * .45, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1, w * .004)))
    c.drawPath(fat, P(color, a * .26))
    c.drawPath(fat, P(color, a * .9, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.2, w * .006)))
    c.drawPath(fat, glow(color, a * .25, w * .012))
    hx, hy = pts["head"][0], pts["head"][1]; r = w * .062
    c.drawCircle(hx, hy, r, P(color, a * .3)); c.drawCircle(hx, hy, r, P(color, a * .9, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.2, w * .007)))
    if QA is not None and a > .3: QA.append(("head", hx - r, hy - r, hx + r, hy + r, w))
    hp = ((pts["sh"][0] * 2 + pts["hip"][0]) / 3, (pts["sh"][1] * 2 + pts["hip"][1]) / 3)
    gem(c, hp[0], hp[1], w * .035, GOLD, a, inner=.6)
    return pts


def _ground(c, O, cam, a, y=0):
    g1, g2 = _p(O, -480, y, cam), _p(O, 480, y + 6, cam)
    if g1 and g2: c.drawLine(g1[0], g1[1], g2[0], g1[1], P(GOLD, .25 * a, StrokeWidth=2))


def meal(c, O, cam, k, t, a=1.):
    """سفرة: صحن طعام وكأسين بين شخصين جالسين، يمدون أيديهم للأكل."""
    cl1, cl2 = _p(O, -260, 250, cam), _p(O, 260, 330, cam)
    if not cl1 or not cl2: return
    s = cl1[2]
    c.drawOval(skia.Rect(cl1[0], cl1[1], cl2[0], cl2[1]), P(col(120, 90, 50), .55 * a))
    pl = _p(O, 0, 285, cam); c.drawOval(skia.Rect(pl[0] - 90 * s, pl[1] - 26 * s, pl[0] + 90 * s, pl[1] + 26 * s), P(CREAM, a))
    food = skia.Path(); food.moveTo(pl[0] - 62 * s, pl[1]); food.quadTo(pl[0], pl[1] - 70 * s, pl[0] + 62 * s, pl[1]); food.close()
    c.drawPath(food, P(col(214, 160, 80), a))
    for sx in (-170, 170):        # كأسان
        cp = _p(O, sx, 270, cam); c.drawRect(skia.Rect(cp[0] - 16 * s, cp[1] - 50 * s, cp[0] + 16 * s, cp[1]), P(col(190, 225, 240), .8 * a))
    reach = min(1, k * 1.5)
    for sx, face in ((-330, 1), (330, -1)):
        po = dict(POSES["sit"]); po["ha"] = (.16 + .2 * reach, -.27 + .12 * reach); po["el"] = (.1 + .08 * reach, -.32 + .05 * reach)
        body(c, O, cam, sx, 300, 380, po, CREAM, a, face=face)
    _box("obj", [cl1, cl2, _p(O, -420, 50, cam), _p(O, 420, 330, cam)])


def circle(c, O, cam, k, t, a=1.):
    """حلقة: ناس جالسين في دائرة، ونور في وسطها يكبر ويصل لقلوبهم (مجلس علم، ذكر، اجتماع)."""
    n = 7; pts = []
    for i in range(n):
        ang = math.pi / 2 + i * 2 * math.pi / n; x, z = math.cos(ang) * 300, math.sin(ang) * 300
        pts.append((z, x, ang))
    for z, x, ang in sorted(pts, key=lambda q: -q[0]):           # البعيد أولًا
        body(c, O, cam, x, 330, 300, POSES["sit"], CREAM, a * (.7 + .3 * min(1, k * 2)), face=-1 if x > 0 else 1, z=z)
    ctr = _p(O, 0, 300, cam)
    if ctr:
        s = ctr[2]; c.drawCircle(ctr[0], ctr[1] - 40 * s, (40 + 160 * k) * s, glow(GOLD_L, .55 * a, (30 + 60 * k) * s))
        c.drawCircle(ctr[0], ctr[1] - 40 * s, 18 * s, P(col(255, 240, 200), a))
    _box("obj", [_p(O, -380, 0, cam), _p(O, 380, 360, cam)])


def read(c, O, cam, k, t, a=1.):
    """شخص جالس يقرأ كتابًا مفتوحًا (صفحات بلا كتابة)، ونور يصعد من الكتاب لقلبه."""
    pts = body(c, O, cam, -40, 330, 520, POSES["read"], CREAM, a)
    if not pts: return
    hx, hy = pts["ha"][0], pts["ha"][1]; s = pts["hip"][2]
    bk = skia.Path(); bk.moveTo(hx - 70 * s, hy - 10 * s); bk.lineTo(hx, hy + 6 * s); bk.lineTo(hx + 70 * s, hy - 10 * s); bk.lineTo(hx + 70 * s, hy - 60 * s); bk.lineTo(hx, hy - 44 * s); bk.lineTo(hx - 70 * s, hy - 60 * s); bk.close()
    c.drawPath(bk, P(col(250, 244, 225), a)); c.drawPath(bk, P(GOLD, a, Style=skia.Paint.kStroke_Style, StrokeWidth=3 * s))
    for i in range(4):
        for sx in (-1, 1): c.drawLine(hx + sx * 12 * s, hy - 46 * s + i * 9 * s, hx + sx * 58 * s, hy - 50 * s + i * 9 * s, P(GOLD, .35 * a, StrokeWidth=2 * s))
    for i in range(int(10 * k)):      # نور من الكتاب للقلب
        u = ((t * .8 + i * .1) % 1.)
        gx = hx + (pts["sh"][0] - hx) * u; gy = hy - 50 * s + (pts["sh"][1] + 80 * s - hy) * u
        c.drawCircle(gx, gy, 6 * s, glow(GOLD_L, a * (1 - u), 3 * s))
    _box("obj", [_p(O, -260, -60, cam), _p(O, 260, 340, cam)])


def dua(c, O, cam, k, t, a=1.):
    """شخص يرفع يديه بالدعاء، ونور ينزل من فوق لقلبه."""
    po = pose_at(["stand", "dua"], min(1, k * 2.2))
    pts = body(c, O, cam, 0, 380, 640, po, CREAM, a)
    if not pts: return
    s = pts["hip"][2]; top = _p(O, 0, -440, cam)
    if top and k > .3:
        g = min(1, (k - .3) / .5)
        c.drawLine(top[0], top[1], pts["sh"][0], pts["sh"][1] + 60 * s, glow(GOLD_L, .5 * a * g, 30 * s))
    _ground(c, O, cam, a, 382)
    _box("obj", [_p(O, -200, -300, cam), _p(O, 200, 385, cam)])


def mat(c, O, cam, x, y, a, w=200):
    p1, p2, p3, p4 = _p(O, x - w * .55, y, cam, -40), _p(O, x + w * .95, y, cam, -40), _p(O, x + w * .95, y + 10, cam, 40), _p(O, x - w * .55, y + 10, cam, 40)
    if not all((p1, p2, p3, p4)): return
    pa = skia.Path(); pa.moveTo(*p1[:2]); pa.lineTo(*p2[:2]); pa.lineTo(*p3[:2]); pa.lineTo(*p4[:2]); pa.close()
    c.drawPath(pa, P(col(130, 40, 45), .9 * a)); c.drawPath(pa, P(GOLD, .8 * a, Style=skia.Paint.kStroke_Style, StrokeWidth=3))


def pray(c, O, cam, k, t, a=1.):
    """سجادة صلاة وشخص يصلي: قيام، ركوع، سجود، جلوس (منظر جانبي)."""
    mat(c, O, cam, 0, 380, a, 300)
    body(c, O, cam, -60, 380, 560, pose_at(PRAYER, (k * 1.15) % 1. if k < 1 else .999), CREAM, a)
    _box("obj", [_p(O, -260, -140, cam), _p(O, 300, 400, cam)])


def phone_scene(c, O, cam, k, t, a=1.):
    """شخص جالس رأسه في الهاتف، ضوء بارد على وجهه، والإشعارات تتكاثر."""
    pts = body(c, O, cam, -60, 330, 520, POSES["phone"], CREAM, a)
    if not pts: return
    s = pts["hip"][2]; hx, hy = pts["ha"][0], pts["ha"][1]
    phone_icon(c, hx + 10 * s, hy - 20 * s, 18 * s, 30 * s, a, k)
    c.drawCircle(pts["head"][0], pts["head"][1], 70 * s, glow(COLD, .35 * a, 30 * s))
    for i in range(int(8 * k)):
        ang = i * .8 + t * .5; c.drawCircle(hx + math.cos(ang) * (120 + 15 * i) * s, hy - 60 * s + math.sin(ang) * (80 + 10 * i) * s, 8 * s, P(col(230, 70, 60), .8 * a))
    _box("obj", [_p(O, -280, -60, cam), _p(O, 260, 340, cam)])


def clock(c, O, cam, k, t, a=1.):
    """ساعة كبيرة عقاربها تدور بسرعة: الوقت يمرّ."""
    ce = _p(O, 0, -80, cam)
    if not ce: return
    s = ce[2]; R = 230 * s
    c.drawCircle(ce[0], ce[1], R, P(col(20, 50, 44), a)); c.drawCircle(ce[0], ce[1], R, P(GOLD, a, Style=skia.Paint.kStroke_Style, StrokeWidth=10 * s))
    for i in range(12):
        an = i * math.pi / 6; c.drawLine(ce[0] + math.cos(an) * R * .82, ce[1] + math.sin(an) * R * .82, ce[0] + math.cos(an) * R * .93, ce[1] + math.sin(an) * R * .93, P(GOLD_L, a, StrokeWidth=5 * s))
    mn = -math.pi / 2 + k * 12 * math.pi + t * .3; hr = -math.pi / 2 + k * math.pi
    c.drawLine(ce[0], ce[1], ce[0] + math.cos(mn) * R * .78, ce[1] + math.sin(mn) * R * .78, P(CREAM, a, StrokeWidth=7 * s, StrokeCap=skia.Paint.kRound_Cap))
    c.drawLine(ce[0], ce[1], ce[0] + math.cos(hr) * R * .5, ce[1] + math.sin(hr) * R * .5, P(CREAM, a, StrokeWidth=11 * s, StrokeCap=skia.Paint.kRound_Cap))
    c.drawCircle(ce[0], ce[1], 12 * s, P(GOLD_L, a))
    body(c, O, cam, -300, 420, 320, POSES["stand"], CREAM, a * .8)
    _box("obj", [_p(O, -340, -320, cam), _p(O, 240, 420, cam)])


def dawn(c, O, cam, k, t, a=1.):
    """غرفة قبل الفجر: النافذة تضوي شوي بشوي، والشخص ينوض من فراشه ويقوم."""
    w1, w2 = _p(O, 60, -330, cam), _p(O, 330, -60, cam)
    if not w1 or not w2: return
    s = w1[2]; lt = min(1, k * 1.4)
    sky = skia.GradientShader.MakeLinear([(0, w1[1]), (0, w2[1])], [col(int(20 + 200 * lt), int(30 + 140 * lt), int(70 + 40 * lt)), col(int(10 + 240 * lt), int(20 + 190 * lt), int(50 + 60 * lt))])
    c.drawRect(skia.Rect(w1[0], w1[1], w2[0], w2[1]), skia.Paint(Shader=sky, Alphaf=a))
    c.drawRect(skia.Rect(w1[0], w1[1], w2[0], w2[1]), P(GOLD, a, Style=skia.Paint.kStroke_Style, StrokeWidth=8 * s))
    c.drawLine((w1[0] + w2[0]) / 2, w1[1], (w1[0] + w2[0]) / 2, w2[1], P(GOLD, a, StrokeWidth=5 * s))
    if lt > .3: c.drawCircle((w1[0] + w2[0]) / 2, w2[1] - 20 * s, 60 * s * lt, glow(col(255, 220, 150), .6 * a * lt, 30 * s))
    b1, b2 = _p(O, -420, 250, cam), _p(O, 40, 330, cam)
    if b1 and b2: c.drawRect(skia.Rect(b1[0], b1[1], b2[0], b2[1]), P(col(60, 70, 90), .9 * a)); c.drawRect(skia.Rect(b1[0], b1[1] - 30 * s, b1[0] + 90 * s, b1[1]), P(col(200, 200, 215), .8 * a))
    u = max(0., min(1., (k - .25) / .6))
    po = pose_at(["lie", "sit", "stand"], u)
    body(c, O, cam, -190 + 120 * u, 250 + 130 * u * u if u < .5 else 380, 460, po, CREAM, a, face=1)
    _box("obj", [_p(O, -430, -340, cam), _p(O, 340, 390, cam)])


def doorway(c, O, cam, k, t, a=1.):
    """باب الدار: بيت بسقف، الباب ينفتح وضوء دافئ يطلع، والشخص يرجع لداره."""
    r1, r2 = _p(O, -300, -360, cam), _p(O, 300, 380, cam)
    if not r1 or not r2: return
    s = r1[2]
    roof = skia.Path(); top = _p(O, 0, -360, cam); l = _p(O, -330, -150, cam); r = _p(O, 330, -150, cam)
    roof.moveTo(*top[:2]); roof.lineTo(*l[:2]); roof.lineTo(*r[:2]); roof.close(); c.drawPath(roof, P(col(140, 70, 50), a))
    wl, wr = _p(O, -280, -150, cam), _p(O, 280, 380, cam); c.drawRect(skia.Rect(wl[0], wl[1], wr[0], wr[1]), P(col(214, 196, 160), a))
    d1, d2 = _p(O, -70, 120, cam), _p(O, 70, 380, cam); op = min(1, k * 1.6)
    c.drawRect(skia.Rect(d1[0], d1[1], d2[0], d2[1]), P(col(255, 220, 150), a))
    c.drawRect(skia.Rect(d1[0] + (d2[0] - d1[0]) * op, d1[1], d2[0], d2[1]), P(col(90, 50, 30), a))
    if op > 0: c.drawCircle((d1[0] + d2[0]) / 2, d2[1], 200 * s * op, glow(col(255, 210, 140), .35 * a, 60 * s))
    for wx in (-190, 190):
        q1, q2 = _p(O, wx - 50, -60, cam), _p(O, wx + 50, 30, cam); c.drawRect(skia.Rect(q1[0], q1[1], q2[0], q2[1]), P(col(255, 220, 150), .85 * a))
    u = min(1, k * 1.3)
    body(c, O, cam, 260 - 240 * u, 390, 300, POSES["stand"], CREAM, a * (1 - .6 * max(0, k - .85) / .15), face=-1)
    _box("obj", [r1, r2])


def imitate(c, O, cam, k, t, a=1.):
    """كبير وصغير جنب بعض على سجاجيد: الكبير يصلي والصغير يتبعه ويقلّده بعد لحظة (القدوة)."""
    mat(c, O, cam, -230, 390, a, 230); mat(c, O, cam, 140, 390, a, 170)
    u = (k * 1.1) % 1. if k < 1 else .999
    body(c, O, cam, -260, 390, 520, pose_at(PRAYER, u), CREAM, a)
    body(c, O, cam, 120, 390, 340, pose_at(PRAYER, max(0., u - .025)), GOLD_L, a)
    _box("obj", [_p(O, -400, -100, cam), _p(O, 330, 400, cam)])


DRAW.update({"meal": meal, "circle": circle, "read": read, "dua": dua, "pray": pray, "phone_scene": phone_scene,
             "clock": clock, "dawn": dawn, "doorway": doorway, "imitate": imitate})

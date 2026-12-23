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

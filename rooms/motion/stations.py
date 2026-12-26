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
    """طريق من نور يتفرع: الشخص يمشي ويختار الطريق المضيء، والطريق المظلم يخفت (كل شيء خطوط ضوء)."""
    y0 = 440
    _pool(c, O, cam, 0, y0, a, 420)
    def road(pts_, w0, w1, colr, al):
        L = [_p(O, x - w0 + (w0 - w1) * i / (len(pts_) - 1), y, cam) for i, (x, y) in enumerate(pts_)]
        R = [_p(O, x + w0 - (w0 - w1) * i / (len(pts_) - 1), y, cam) for i, (x, y) in enumerate(pts_)]
        if not all(L) or not all(R): return
        lit(c, _poly([q[:2] for q in L] + [q[:2] for q in R[::-1]]), colr, al, L[0][2], fill=.3, rim=.85, gl=.4, width=1.6)
    road([(0, y0), (0, 200), (0, 60)], 60, 50, GOLD, a)
    road([(0, 60), (150, -130), (290, -330)], 50, 26, GOLD_L, a * (.5 + .5 * k))
    road([(0, 60), (-150, -130), (-290, -330)], 50, 26, col(90, 110, 105), a * .6 * (1 - .7 * k))
    for i in range(9):          # ظلال على الطريق المظلم
        q = _p(O, -150 - 15 * i + 25 * math.sin(i * 2 + t), -130 - 22 * i + 18 * math.cos(i * 3 + t), cam)
        if q: c.drawCircle(q[0], q[1], 10 * q[2], glow(col(30, 26, 40), .7 * a * (1 - .6 * k), 5 * q[2]))
    u = min(1., k * 1.6); v = max(0., k * 1.6 - 1) / .6           # يمشي للمفترق ثم يطلع في الطريق المضيء
    x, y = (0, 420 - 380 * u) if v <= 0 else (150 * min(1, v * 1.4), 40 - 170 * min(1, v * 1.4))
    _fig(c, O, cam, x, y - 160, 380 * (1 - .25 * u - .2 * v), CREAM, a, face=1)
    _motes(c, O, cam, t, a, 14)
    _box("obj", [_p(O, -340, -340, cam), _p(O, 340, y0, cam)])


def scale(c, O, cam, k, t, a=1.):
    """ميزان من نور: حبات نور تنزل في الكفة اليمنى فتميل، والكفة الأخرى فيها ظلال خفيفة."""
    ang = -0.24 * min(1, k * 1.3)
    piv = _p(O, 0, -260, cam); bot = _p(O, 0, 430, cam)
    if not piv or not bot: return
    s = piv[2]
    _pool(c, O, cam, 0, 430, a, 380)
    lline(c, [piv, bot], GOLD, a, s, 3, .45)
    lit(c, _poly([(bot[0] - 130 * s, bot[1]), (bot[0] + 130 * s, bot[1]), (bot[0] + 90 * s, bot[1] - 26 * s), (bot[0] - 90 * s, bot[1] - 26 * s)]), GOLD, a, s, fill=.3, rim=.9, gl=.35)
    L = 360 * s; dx, dy = math.cos(ang) * L, -math.sin(ang) * L
    ends = [(piv[0] - dx, piv[1] - dy), (piv[0] + dx, piv[1] + dy)]
    lline(c, ends, GOLD_L, a, s, 3.5, .45)
    gem(c, piv[0], piv[1], 18 * s, GOLD, a, inner=.6)
    for j, (ex, ey) in enumerate(ends):
        py = ey + 230 * s
        for sx in (-110, 110): lline(c, [(ex, ey), (ex + sx * s, py)], GOLD_L, .6 * a, s, 1.2, .2)
        pan = skia.Path(); pan.moveTo(ex - 130 * s, py); pan.quadTo(ex, py + 80 * s, ex + 130 * s, py); pan.close()
        lit(c, pan, GOLD if j else col(120, 130, 125), a, s, fill=.35, rim=.9, gl=.35, width=1.6)
        if j:          # حبات نور تملأ الكفة
            for i in range(int(30 * k)): c.drawCircle(ex + ((i * 37) % 180 - 90) * s * .9, py + 10 * s - (i // 8) * 11 * s, 7 * s, glow(GOLD_L, .9 * a, 3 * s))
            if k < .9:
                for i in range(4):
                    fy = ((t * 1.4 + i * .25) % 1.)
                    c.drawCircle(ex + (i - 1.5) * 32 * s, py - 420 * s * (1 - fy), 8 * s, glow(GOLD_L, a, 4 * s))
        else:
            for i in range(5): c.drawCircle(ex + (i - 2) * 28 * s, py + 8 * s, 10 * s, glow(col(40, 36, 50), .8 * a, 4 * s))
    _motes(c, O, cam, t, a, 14)
    _box("obj", [_p(O, -480, -300, cam), _p(O, 480, 430, cam)])


def _arch(O, cam, x0, x1, yb, yt, ya):
    l_ = _p(O, x0, yb, cam); lt_ = _p(O, x0, yt, cam); rt_ = _p(O, x1, yt, cam); r_ = _p(O, x1, yb, cam); ap = _p(O, (x0 + x1) / 2, ya, cam)
    pa = skia.Path(); pa.moveTo(*l_[:2]); pa.lineTo(*lt_[:2]); pa.quadTo(lt_[0], ap[1], ap[0], ap[1]); pa.quadTo(rt_[0], ap[1], *rt_[:2]); pa.lineTo(*r_[:2]); pa.close(); return pa


def door(c, O, cam, k, t, a=1., closing=False):
    """باب من نور: ينفتح ويفيض منه الضوء على شخص يدخل، أو ينغلق ويضيق ضوءه."""
    op = ss((1 - k) if closing else k); y = 440
    tl = _p(O, -200, -380, cam)
    if not tl: return
    s = tl[2]
    if op > .02:
        inner = _arch(O, cam, -180, 180, y, -200, -360)
        q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(0, tl[1]), (0, tl[1] + 820 * s)], [col(255, 236, 190), col(240, 196, 120)])); q.setAlphaf(cl(.6 * a * op)); c.drawPath(inner, q)
        fl = [_p(O, -180, y, cam), _p(O, 180, y, cam), _p(O, 440, y, cam, -380), _p(O, -440, y, cam, -380)]
        if all(fl):
            q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([fl[0][:2], fl[3][:2]], [col(255, 225, 160), col(255, 225, 160) & 0x00FFFFFF]))
            q.setAlphaf(cl(.35 * a * op)); q.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 14 * s)); c.drawPath(_poly([p[:2] for p in fl]), q)
        ce = _p(O, 0, 0, cam); c.drawCircle(ce[0], ce[1], 440 * s * op, glow(GOLD_L, .25 * a * op, 140 * s))
    dw = 360 * (1 - op)
    if dw > 4: lit(c, _arch(O, cam, -180, -180 + dw, y, -200, -360), GOLD, a, s, fill=.35, rim=.85, gl=.25, width=1.5)
    lit(c, _arch(O, cam, -215, 215, y, -205, -400), GOLD, a, s, fill=0, rim=.95, gl=.45, width=3.)
    if not closing:
        u = ss(min(1, k * 1.2))
        _fig(c, O, cam, 0, 330 - 60 * u, 420 - 110 * u, CREAM, a * (1 - .6 * max(0, k - .85) / .15), face=1)
    _motes(c, O, cam, t, a * (.4 + .6 * op), 16, (-300, -350, 300, 420), colr=col(255, 225, 160))
    _box("obj", [_p(O, -230, -410, cam), _p(O, 230, 445, cam)])


POSES_GIVE = {"head": (.02, -.905), "neck": (.01, -.825), "sh": (0, -.785), "el": (.13, -.68), "ha": (.29, -.63), "hip": (0, -.48), "kn": (.01, -.25), "ft": (0, 0)}


def lamp(c, O, cam, k, t, a=1.):
    """سراج: الكبير يمد شعلة في يده، يحطها في يد الثاني، وقلب الثاني يضوي (تعليم، نصيحة، نقل العلم)."""
    y = 440; h1, h2 = 660, 560
    _pool(c, O, cam, 0, y, a, 420)
    give = mixp(POSES["stand"], POSES_GIVE, ss(min(1., k * 2.5)))
    take = mixp(POSES["stand"], POSES_GIVE, ss(min(1., max(0., k - .15) * 2.5)))
    p1 = person(c, O, cam, wpose(give, -190, y, h1, 1), h1, CREAM, a, face=1)
    lt2 = ss(min(1., max(0., (k - .6) / .3)))
    p2 = person(c, O, cam, wpose(take, 190, y, h2, -1), h2, GOLD_L, a, face=-1, heart=.3 + .7 * lt2)
    if not p1 or not p2: return
    u = ss(min(1., max(0., (k - .35) / .25)))          # الشعلة في يد الكبير، ثم تنتقل ليد الصغير
    fx = p1["ha"][0] + (p2["ha"][0] - p1["ha"][0]) * u; fy = p1["ha"][1] + (p2["ha"][1] - p1["ha"][1]) * u
    s = p1["hip"][2]
    _flame(c, fx, fy - 24 * s, s * 1.3, a)
    if lt2 > 0:
        hp = (p2["sh"][0] + (p2["hip"][0] - p2["sh"][0]) * .32, p2["sh"][1] + (p2["hip"][1] - p2["sh"][1]) * .32)
        c.drawCircle(hp[0], hp[1], 170 * s * lt2, glow(GOLD_L, .35 * a * lt2, 60 * s))
    _motes(c, O, cam, t, a, 14)
    _box("obj", [_p(O, -330, -220, cam), _p(O, 330, y, cam)])


def wall(c, O, cam, k, t, a=1.):
    """جدار من طوب النور يرتفع طوبة طوبة ويحمي شخصًا من نقاط مظلمة (عادات، صبر، حماية)."""
    y = 440
    _pool(c, O, cam, 0, y, a, 420)
    _fig(c, O, cam, 0, y - .6 * 420 - 60, 420, CREAM, a, face=1)
    cols, rows, bw, bh = 6, 5, 120, 56
    n = cols * rows; shown = k * n * 1.05
    for i in range(n):
        r, cc = divmod(i, cols)
        kk = max(0., min(1., shown - i))
        if kk <= 0: break
        x = -cols * bw / 2 + cc * bw + (bw / 2 if r % 2 else 0); yy = y - (r + 1) * bh
        if x + bw > cols * bw / 2 + 10: continue
        drop = (1 - kk) ** 2 * 260
        p1, p2 = _p(O, x + 4, yy - drop + 4, cam, -140), _p(O, x + bw - 4, yy + bh - drop - 4, cam, -140)
        if p1 and p2: lit(c, skia.Path.Rect(skia.Rect(p1[0], p1[1], p2[0], p2[1])), GOLD, a * kk, p1[2], fill=.28, rim=.85, gl=.3, width=1.3)
    top = y - min(rows, shown / cols) * bh
    for i in range(14):        # نقاط مظلمة ترتد عن الجدار
        ph = (t * .6 + i * .37) % 1.
        x = -440 + 130 * ph if i % 2 else 440 - 130 * ph; yy = y - 20 - (i * 47) % 300
        pr = _p(O, x if yy <= top else x * (1 - .2 * ph), yy, cam, -220)
        if pr: c.drawCircle(pr[0], pr[1], 11 * pr[2], glow(col(35, 30, 45), .85 * a, 5 * pr[2]))
    _motes(c, O, cam, t, a, 12)
    _box("obj", [_p(O, -380, 60, cam, -140), _p(O, 380, y, cam, -140)])


def rain(c, O, cam, k, t, a=1.):
    """مطر من نور على أرض يابسة متشققة: الشقوق تلتئم وتطلع براعم من نور."""
    g1, g2 = _p(O, -460, 300, cam), _p(O, 460, 440, cam)
    if not g1 or not g2: return
    s = g1[2]; m = min(1, k * 1.3)
    gnd = _poly([(g1[0], g1[1]), (g2[0], g1[1]), (g2[0], g2[1]), (g1[0], g2[1])])
    lit(c, gnd, col(int(150 - 120 * m), int(120 - 20 * m), int(70 - 10 * m)), a, s, fill=.35, rim=.5, gl=.2, width=1.2)
    for cr in CRACKS: lline(c, [_p(O, x, 310 + y, cam) for x, y in cr], col(30, 24, 20), a * (1 - m), s, 2.5, 0)
    if k < .97:
        for x, ph, sp in DROPS:
            yy = -380 + ((t * sp * 1.2 + ph) % 1.) * 680
            p1, p2 = _p(O, x, yy, cam), _p(O, x - 6, yy + 34, cam)
            if p1 and p2: c.drawLine(p1[0], p1[1], p2[0], p2[1], _gs(CREAM, .6 * a * min(1, k * 4), 2 * s, 0))
    for x, hgt, ph in SPROUTS:        # براعم من نور
        g = max(0., min(1., (k - .35 - ph * .3) / .4))
        if g <= 0: continue
        b0, b1 = _p(O, x, 305, cam), _p(O, x + 10, 305 - 100 * hgt * g, cam)
        if b0 and b1:
            lline(c, [b0, b1], GOLD_L, a, s, 2.2, .4)
            for sx in (-1, 1): c.drawCircle(b1[0] + sx * 11 * s, b1[1] + 6 * s, 9 * s * g, glow(GOLD_L, a, 3 * s))
    _box("obj", [g1, g2])


def chain_break(c, O, cam, k, t, a=1.):
    """سلسلة من حلقات باردة تلف الشخص: تتكسر وتطيح، ويستقيم ويضوي (التحرر من ذنب أو عادة)."""
    br = max(0., (k - .35) / .4)
    _pool(c, O, cam, 0, 440, a, 380)
    _, pr = _fig(c, O, cam, 0, 440 - .6 * 520, 520, CREAM, a, bow=.6 * (1 - min(1, br)), face=1)
    if not pr: return
    gem(c, pr[0], pr[1], 26 * pr[2], GOLD, a, inner=.15 + .8 * min(1, br), dark_core=.6 * (1 - min(1, br)))
    for yy in (70, 200):
        for i in range(13):
            x = -330 + i * 55; fall = max(0., br * 1.6 - (abs(i - 6) / 6) * .6) ** 2 * 500
            q = _p(O, x + (i - 6) * 20 * min(1, br), yy + fall, cam, -60)
            if not q: continue
            c.save(); c.translate(q[0], q[1]); c.rotate((i % 2) * 90 + fall * .3)
            ov = skia.Path.Oval(skia.Rect(-22 * q[2], -12 * q[2], 22 * q[2], 12 * q[2]))
            lit(c, ov, col(170, 185, 195), a * max(0, 1 - fall / 600), q[2], fill=.15, rim=.85, gl=.3, width=2.4)
            c.restore()
    if br > 0: c.drawCircle(pr[0], pr[1], 280 * pr[2] * min(1, br), glow(GOLD_L, .3 * a, 80 * pr[2]))
    _motes(c, O, cam, t, a * min(1, br + .3), 12)
    _box("obj", [_p(O, -400, -150, cam, -60), _p(O, 400, 440, cam, -60)])


def mirror(c, O, cam, k, t, a=1.):
    """مرآة من نور: الشخص يقابلها، وصورته تبيّن قلبه (خافت ثم يضوي)."""
    lit_ = min(1, max(0, (k - .3) / .5))
    _pool(c, O, cam, 0, 440, a, 420)
    _, pr = _fig(c, O, cam, -190, 440 - .6 * 520, 520, CREAM, a, face=1)
    m1, m2 = _p(O, 20, -340, cam), _p(O, 400, 420, cam)
    if not m1 or not m2 or not pr: return
    rect = skia.Rect(m1[0], m1[1], m2[0], m2[1]); ov = skia.Path.Oval(rect)
    q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(0, m1[1]), (0, m2[1])], [col(20, 70, 60), col(6, 30, 26)])); q.setAlphaf(cl(.7 * a)); c.drawPath(ov, q)
    c.save(); c.clipPath(ov, skia.ClipOp.kIntersect, True)
    rp = _p(O, 230, 440 - .6 * 460, cam)
    if rp:
        figure(c, rp[0], rp[1], 460 * rp[2], col(200, 220, 230), a * .7, face=-1)
        gem(c, rp[0], rp[1], 22 * rp[2], GOLD, a, inner=.1 + .85 * lit_, dark_core=.7 * (1 - lit_))
    c.restore()
    lit(c, ov, GOLD, a, m1[2], fill=0, rim=.95, gl=.45, width=3)
    gem(c, pr[0], pr[1], 24 * pr[2], GOLD, a, inner=.1 + .85 * lit_, dark_core=.7 * (1 - lit_))
    _box("obj", [m1, m2, _p(O, -330, -100, cam)])


def crowd_spread(c, O, cam, k, t, a=1.):
    """جمع من أشخاص خافتين: واحد يضوي، والنور ينتقل من شخص لشخص."""
    center = CROWD[7]
    d_max = max(math.hypot(x - center[0], y - center[1]) for x, y, _ in CROWD)
    _pool(c, O, cam, 0, 440, a, 460)
    for x, y, sc_ in sorted(CROWD, key=lambda q: q[1]):
        d = math.hypot(x - center[0], y - center[1]) / d_max
        lt_ = max(0., min(1., (k * 1.25 - d) / .2))
        _, pr = _fig(c, O, cam, x * 1.15, y + 40, 280 * sc_, CREAM if lt_ > .5 else col(120, 140, 135), a * (.45 + .55 * lt_), face=1 if x < 0 else -1)
        if pr:
            gem(c, pr[0], pr[1], 15 * pr[2] * sc_, GOLD, a, inner=.1 + .8 * lt_, dark_core=.6 * (1 - lt_))
            if 0 < lt_ < 1: c.drawCircle(pr[0], pr[1], 100 * pr[2], glow(GOLD_L, .5 * a * (1 - lt_), 30 * pr[2]))
    _motes(c, O, cam, t, a, 14)
    _box("obj", [_p(O, -420, -240, cam), _p(O, 420, 440, cam)])


DRAW = {"path_split": path_split, "scale": scale, "door": door, "lamp": lamp, "wall": wall, "rain": rain,
        "chain_break": chain_break, "mirror": mirror, "crowd_spread": crowd_spread}



# ══════════ أشياء يومية بأسلوب العينة 4 ══════════
# كل شيء من نور: خطوط رقيقة ذهبية أو كريمية، تعبئة شفافة تخفّ، توهج ناعم، وعمق. ألوان الهوية فقط (أخضر، ذهبي، كريمي)؛ الهاتف وحده بارد.
# الناس نفس ناس العينة 4: ثوب طويل بلا ملامح، رأس دائري، قلب جوهرة. الوقفات بمنظر جانبي، بوحدات من طول الشخص h،
# الأصل عند القاعدة على الأرض (y للأعلى سالب)، والوجه لليمين (face=1).
J = ("head", "neck", "sh", "el", "ha", "hip", "kn", "ft")
MIN_DUR = {"tongue": 2.6, "show": 2.6, "tell": 2.2, "dawn": 1.6, "doorway": 1.8, "door": 1.8, "lamp": 2.0, "chain_break": 2.0}      # أقصر وقت يكمل فيه المشهد حركته (الصلاة تبقى بطيئة)
POSES = {
    # قيام: اليدان مضمومتان على الصدر
    "qiyam": {"head": (.01, -.905), "neck": (0, -.825), "sh": (0, -.785), "el": (.07, -.665), "ha": (.1, -.7), "hip": (0, -.48), "kn": (.01, -.25), "ft": (0, 0)},
    # وقوف عادي (والاعتدال من الركوع): اليدان على الجنب
    "stand": {"head": (.01, -.905), "neck": (0, -.825), "sh": (0, -.785), "el": (.02, -.625), "ha": (.03, -.47), "hip": (0, -.48), "kn": (.01, -.25), "ft": (0, 0)},
    # ركوع: الظهر مستوٍ، الرأس على خط الظهر، اليدان على الركبتين، الرجلان مستقيمتان
    "ruku": {"head": (.43, -.5), "neck": (.36, -.5), "sh": (.31, -.5), "el": (.18, -.385), "ha": (.05, -.27), "hip": (-.02, -.49), "kn": (.01, -.25), "ft": (0, 0)},
    # نزول للسجود على الركبتين (انتقال قصير)
    "kneel": {"head": (.06, -.66), "neck": (.05, -.59), "sh": (.05, -.555), "el": (.1, -.42), "ha": (.14, -.3), "hip": (.02, -.28), "kn": (.06, -.035), "ft": (-.2, -.01)},
    # سجود: الجبهة واليدان والركبتان وأطراف القدمين على الأرض، الحوض مرفوع
    "sujud": {"head": (.41, -.064), "neck": (.34, -.1), "sh": (.29, -.135), "el": (.23, -.1), "ha": (.33, -.012), "hip": (-.02, -.3), "kn": (.05, -.035), "ft": (-.21, -.012)},
    # جلوس بين السجدتين وللتشهد: على القدمين، الظهر قائم، اليدان على الفخذين
    "julus": {"head": (-.01, -.6), "neck": (-.02, -.52), "sh": (-.02, -.485), "el": (.06, -.33), "ha": (.17, -.14), "hip": (-.04, -.16), "kn": (.21, -.035), "ft": (-.12, -.012)},
    # دعاء: جالس، اليدان مرفوعتان قدّام الصدر
    "dua": {"head": (0, -.6), "neck": (-.01, -.52), "sh": (-.02, -.485), "el": (.1, -.36), "ha": (.19, -.43), "hip": (-.04, -.16), "kn": (.21, -.035), "ft": (-.12, -.012)},
    # جالس على الأرض
    "sit": {"head": (.01, -.55), "neck": (0, -.47), "sh": (-.01, -.435), "el": (.07, -.29), "ha": (.18, -.2), "hip": (0, -.12), "kn": (.23, -.075), "ft": (.08, -.015)},
    # جالس يقرأ: الرأس مايل للكتاب
    "read": {"head": (.06, -.53), "neck": (.03, -.46), "sh": (0, -.43), "el": (.1, -.3), "ha": (.21, -.31), "hip": (0, -.12), "kn": (.23, -.075), "ft": (.08, -.015)},
    # راقد على ظهره (الأصل فوق الفراش)
    "lie": {"head": (-.42, -.11), "neck": (-.35, -.085), "sh": (-.31, -.08), "el": (-.17, -.1), "ha": (-.04, -.09), "hip": (0, -.07), "kn": (.2, -.12), "ft": (.42, -.06)},
    # قاعد في فراشه، رجليه ممدودتين
    "situp": {"head": (-.02, -.44), "neck": (-.03, -.36), "sh": (-.03, -.325), "el": (.04, -.18), "ha": (.12, -.07), "hip": (0, -.05), "kn": (.22, -.06), "ft": (.44, -.05)},
    # قاعد على طرف الفراش، رجليه على الأرض (الفراش علوه .26)
    "edge": {"head": (-.01, -.685), "neck": (-.02, -.605), "sh": (-.02, -.57), "el": (.06, -.42), "ha": (.17, -.29), "hip": (0, -.27), "kn": (.2, -.27), "ft": (.22, 0)},
}
PRAYER_FULL = ["qiyam", "ruku", "stand", "kneel", "sujud", "julus", "sujud", "julus"]
QIYAM_HANDS = None          # يُربط من الرسام: folded | sides | None


def prayer_seq():
    """ترتيب الصلاة: ركوع، اعتدال، سجود، جلوس، سجود. القيام يظهر فقط إذا حدّد الشيخ وضع اليدين؛ وإلا نبدأ من الركوع."""
    if QIYAM_HANDS == "folded": return [("qiyam" if n == "stand" else n) for n in PRAYER_FULL]      # الاعتدال كذلك باليدين على الصدر
    if QIYAM_HANDS == "sides": return ["stand"] + PRAYER_FULL[1:]
    return PRAYER_FULL[1:]
STEP = {"kneel": .35}          # الانتقال للسجود قصير


def wpose(pose, x, y, h, face=1):
    """وقفة في إحداثيات المحطة: كل مفصل = القاعدة + الوقفة × h."""
    if isinstance(pose, str): pose = POSES[pose]
    return {j: (x + face * pose[j][0] * h, y + pose[j][1] * h) for j in J}


def mixp(A, B, f):
    return {j: (A[j][0] + (B[j][0] - A[j][0]) * f, A[j][1] + (B[j][1] - A[j][1]) * f) for j in J}


def seq_pose(seq, u, hold=.62):
    """سلسلة وقفات: كل وقفة تثبت أغلب وقتها ثم تنتقل بنعومة (حتى تُقرأ كل وقفة)."""
    wts = [STEP.get(n, 1.) for n in seq[:-1]]; tot = sum(wts); u = max(0., min(1., u)) * tot
    for i, w_ in enumerate(wts):
        if u <= w_ or i == len(wts) - 1:
            f = min(1., u / w_); f = 0. if f < hold else ss((f - hold) / (1 - hold))
            return mixp(POSES[seq[i]], POSES[seq[i + 1]], f)
        u -= w_
    return dict(POSES[seq[-1]])


def keys_pose(keys, k):
    """مفاتيح (k، مفاصل جاهزة في المحطة): انتقال ناعم بين كل مفتاح والي بعده."""
    if k <= keys[0][0]: return keys[0][1]
    for (k0, a0), (k1, a1) in zip(keys, keys[1:]):
        if k <= k1: return mixp(a0, a1, ss((k - k0) / max(1e-6, k1 - k0)))
    return keys[-1][1]


def _gs(color, a, w, blur):
    q = P(color, a, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1., w), StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)
    if blur > 0: q.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return q


def lit(c, pa, color, a, s, fill=.18, rim=.85, gl=.35, width=1.6, g0=None, g1=None):
    """أي شيء من نور (نفس أسلوب الأشخاص): تعبئة شفافة تخفّ، حافة رقيقة مضيئة، وتوهج ناعم حولها."""
    if a <= 0: return
    b = pa.getBounds(); p0 = g0 or (b.centerX(), b.top()); p1 = g1 or (b.centerX(), b.bottom())
    if fill > 0:
        q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([p0, p1], [color, color & 0x00FFFFFF], [.25, 1.])); q.setAlphaf(cl(a * fill)); c.drawPath(pa, q)
    if gl > 0: c.drawPath(pa, _gs(color, a * gl, width * s * 4, width * s * 3))
    if rim > 0: c.drawPath(pa, _gs(color, a * rim, max(1.2, width * s), 0))


def lline(c, pts, color, a, s, w=1.6, gl=.4):
    """خط من نور رقيق مع توهجه."""
    pts = [p for p in pts if p]
    if len(pts) < 2: return
    pa = skia.Path(); pa.moveTo(pts[0][0], pts[0][1])
    for p in pts[1:]: pa.lineTo(p[0], p[1])
    if gl > 0: c.drawPath(pa, _gs(color, a * gl, w * s * 4, w * s * 3))
    c.drawPath(pa, _gs(color, a, max(1., w * s), 0))


def _poly(pts):
    pa = skia.Path(); pa.moveTo(pts[0][0], pts[0][1])
    for p in pts[1:]: pa.lineTo(p[0], p[1])
    pa.close(); return pa


def _hull(pts):
    pts = sorted(set((round(p[0], 2), round(p[1], 2)) for p in pts))
    if len(pts) < 3: return pts
    def cr(o, a_, b_): return (a_[0] - o[0]) * (b_[1] - o[1]) - (a_[1] - o[1]) * (b_[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def _blob(circles, extra=()):
    """غلاف ناعم حول دوائر (مفصل ونصف قطره): يعطي شكل الثوب."""
    pts = list(extra)
    for (x, y, r) in circles:
        for i in range(16): an = i * math.pi / 8; pts.append((x + math.cos(an) * r, y + math.sin(an) * r))
    return _poly(_hull(pts))


def _arm(pts, keys, w):
    pa = skia.Path(); pa.moveTo(*pts[keys[0]][:2])
    for k_ in keys[1:]: pa.lineTo(*pts[k_][:2])
    out = skia.Path(); skia.Paint(Style=skia.Paint.kStroke_Style, StrokeWidth=w, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join).getFillPath(pa, out)
    return out


def person(c, O, cam, jw, h, color, a, face=1, z=0., heart=1.):
    """شخص العينة 4 بأي وقفة: ثوب طويل يتسع للأسفل (يغطي الرجلين وهو قاعد أو ساجد)، تعبئة شفافة تخفّ، حافة مضيئة،
    توهج، رأس دائري بلا ملامح، وقلب جوهرة. jw = مفاصل في إحداثيات المحطة."""
    if a <= 0: return None
    pts = {j: _p(O, jw[j][0], jw[j][1], cam, z) for j in J}
    if any(v is None for v in pts.values()): return None
    s = pts["hip"][2]; w = h * s
    standing = (jw["ft"][1] - jw["hip"][1]) > .3 * h and abs(jw["ft"][0] - jw["hip"][0]) < .12 * h
    torso = _blob([(pts["neck"][0], pts["neck"][1], .05 * w), (pts["sh"][0], pts["sh"][1], .078 * w), (pts["hip"][0], pts["hip"][1], .088 * w)])
    hem = []
    if standing:          # ثوب واقف: يتسع حتى الكعبين
        fx, fy = pts["ft"][0], pts["ft"][1]; hem = [(fx - face * .115 * w, fy), (fx + face * .125 * w, fy), (fx - face * .1 * w, fy - .05 * w), (fx + face * .11 * w, fy - .05 * w)]
    lower = _blob([(pts["hip"][0], pts["hip"][1], .09 * w), (pts["kn"][0], pts["kn"][1], .072 * w), (pts["ft"][0], pts["ft"][1], .045 * w)], hem)
    bod = skia.Op(torso, lower, skia.PathOp.kUnion_PathOp) or torso
    g0, g1 = pts["head"][:2], pts["ft"][:2]
    fade = skia.GradientShader.MakeLinear([g0, g1], [color, color & 0x00FFFFFF], [.3, 1.15])
    far = dict(pts); far["el"] = (pts["el"][0] - face * .035 * w, pts["el"][1] + .012 * w); far["ha"] = (pts["ha"][0] - face * .03 * w, pts["ha"][1] + .01 * w)
    arm2 = _arm(far, ("sh", "el", "ha"), .05 * w)                                  # الذراع البعيدة وراء الجسم
    c.drawPath(arm2, P(color, a * .12)); c.drawPath(arm2, _gs(color, a * .4, max(1, .005 * w), 0))
    q = skia.Paint(AntiAlias=True, Shader=fade); q.setAlphaf(cl(a * .3)); c.drawPath(bod, q)
    c.drawPath(bod, _gs(color, a * .3, .02 * w, .012 * w))                          # توهج الحافة
    rim = skia.Paint(AntiAlias=True, Shader=fade, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1.2, .007 * w)); rim.setAlphaf(cl(a * .95)); c.drawPath(bod, rim)
    if heart > 0:
        hp = (pts["sh"][0] + (pts["hip"][0] - pts["sh"][0]) * .32 + face * .02 * w, pts["sh"][1] + (pts["hip"][1] - pts["sh"][1]) * .32)
        gem(c, hp[0], hp[1], .036 * w, GOLD, a, inner=.3 + .6 * heart)
    arm1 = _arm(pts, ("sh", "el", "ha"), .052 * w)                                 # الذراع القريبة (كمّ الثوب) فوق الجسم
    c.drawPath(arm1, P(color, a * .22)); c.drawPath(arm1, _gs(color, a * .85, max(1.1, .006 * w), 0)); c.drawPath(arm1, _gs(color, a * .2, .015 * w, .01 * w))
    c.drawCircle(pts["ha"][0], pts["ha"][1], .022 * w, P(color, a * .6))
    hx, hy = pts["head"][0], pts["head"][1]; r = .062 * w
    c.drawCircle(hx, hy, r * 1.1, glow(color, a * .25, r * .5))
    c.drawCircle(hx, hy, r, P(color, a * .3)); c.drawCircle(hx, hy, r, _gs(color, a * .95, max(1.2, .007 * w), 0))
    if QA is not None and a > .3: QA.append(("head", hx - r, hy - r, hx + r, hy + r, w))
    return pts


def body(c, O, cam, x, y, h, pose, color, a, face=1, z=0.):
    return person(c, O, cam, wpose(pose, x, y, h, face), h, color, a, face=face, z=z)


def _pool(c, O, cam, x, y, a, w=420, z=0., colr=None):
    """بقعة ضوء ناعمة على الأرض تحت المشهد (عمق، والناس واقفين على نور)."""
    l, r_ = _p(O, x - w, y, cam, z), _p(O, x + w, y, cam, z)
    if not l or not r_: return
    s = l[2]; cx_, cy_ = (l[0] + r_[0]) / 2, l[1]; rx = (r_[0] - l[0]) / 2
    c.drawOval(skia.Rect(cx_ - rx, cy_ - rx * .12, cx_ + rx, cy_ + rx * .12), glow(colr or GOLD, .16 * a, 40 * s))
    c.drawOval(skia.Rect(cx_ - rx * .8, cy_ - rx * .07, cx_ + rx * .8, cy_ + rx * .07), _gs(GOLD_L, .12 * a, 1.2 * s, 0))


def _motes(c, O, cam, t, a, n=24, box=(-420, -400, 420, 420), z=0., colr=None, up=40., seed=3):
    """ذرات نور طافية في المشهد (نفس غبار العينة 4)."""
    rr = random.Random(seed)
    for i in range(n):
        x = rr.uniform(box[0], box[2]); y0 = rr.uniform(box[1], box[3]); ph = rr.random()
        y = box[1] + ((y0 - box[1] - up * t * (.5 + ph)) % (box[3] - box[1]))
        q = _p(O, x + 14 * math.sin(t * .4 + i), y, cam, z + rr.uniform(-200, 200))
        if q: c.drawCircle(q[0], q[1], max(1., 3.2 * q[2]), glow(colr or GOLD_L, a * (.25 + .35 * ph), 1.5 * q[2]))


def _beam(c, O, cam, top, base, wtop, wbase, a, z=0., colr=None):
    """عمود ضوء ينزل من فوق (شفاف، يخفّ للأسفل)."""
    p = [_p(O, top[0] - wtop, top[1], cam, z), _p(O, top[0] + wtop, top[1], cam, z), _p(O, base[0] + wbase, base[1], cam, z), _p(O, base[0] - wbase, base[1], cam, z)]
    if not all(p): return
    pa = _poly([q[:2] for q in p]); colr = colr or GOLD_L
    q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([p[0][:2], p[3][:2]], [colr & 0x00FFFFFF, colr, colr & 0x00FFFFFF], [0., .55, 1.]))
    q.setAlphaf(cl(.22 * a)); q.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 18 * p[0][2])); c.drawPath(pa, q)


def mat(c, O, cam, x0, x1, y, a, z0=-75, z1=75):
    """سجادة صلاة من نور على الأرض: إطار ذهبي رقيق، إطار داخلي، محراب عند جهة الرأس، وأهداب في الطرفين."""
    q = [_p(O, x0, y, cam, z0), _p(O, x1, y, cam, z0), _p(O, x1, y, cam, z1), _p(O, x0, y, cam, z1)]
    if not all(q): return
    s = q[0][2]
    lit(c, _poly([p[:2] for p in q]), GOLD, a, s, fill=.3, rim=.9, gl=.35, width=1.8)
    L = x1 - x0; ins = [_p(O, x0 + L * .05, y, cam, z0 * .72), _p(O, x1 - L * .05, y, cam, z0 * .72), _p(O, x1 - L * .05, y, cam, z1 * .72), _p(O, x0 + L * .05, y, cam, z1 * .72)]
    lline(c, ins + ins[:1], GOLD_L, .5 * a, s, 1.1, 0)
    arch = [_p(O, x1 - L * .2, y, cam, z * .6) for z in (-60, -45, -25)] + [_p(O, x1 - L * .07, y, cam, 0)] + [_p(O, x1 - L * .2, y, cam, z * .6) for z in (25, 45, 60)]
    lline(c, arch, GOLD_L, .75 * a, s, 1.4, .3)
    for xe, d in ((x0, -1), (x1, 1)):
        for zz in range(int(z0 * .9), int(z1 * .9) + 1, 18):
            e0, e1 = _p(O, xe, y, cam, zz), _p(O, xe + d * 16, y, cam, zz)
            if e0 and e1: c.drawLine(e0[0], e0[1], e1[0], e1[1], _gs(GOLD_L, .45 * a, 1. * s, 0))


SUBJ = None          # من يقوم بالمعنى (a الكبير، b الصغير)، يضعه الرسام قبل كل محطة


def pray(c, O, cam, k, t, a=1.):
    """صلاة على سجادة (منظر جانبي): قيام واليدان على الصدر، ركوع بظهر مستوٍ، اعتدال، سجود على الأعضاء السبعة، جلوس.
    subject b: الصغير يصلي وحدو. subject a مع صغير في الأشخاص: الصغير يصلي جنبه ويقلّده (ما يختفيش)."""
    solo_cast = globals().get("SOLO", True)
    if SUBJ == "b" and not solo_cast:          # الولد وحدو: صار يدير من روحو
        h = 620; x = -180; y = 430
        _pool(c, O, cam, 0, y, a, 440)
        _beam(c, O, cam, (40, -470), (40, y), 120, 300, a * .9)
        mat(c, O, cam, x - 110, x + 430, y, a)
        _motes(c, O, cam, t, a, 22)
        person(c, O, cam, wpose(seq_pose(prayer_seq(), min(1., k / .92)), x, y, h), h, GOLD_L, a)
        _box("obj", [_p(O, -300, -200, cam), _p(O, 260, 440, cam)]); return
    if not solo_cast:          # الكبير يصلي والصغير جنبه يقلّده
        return imitate(c, O, cam, k, t, a, lag=.05)
    h = 760; x = -210; y = 430
    _pool(c, O, cam, 0, y, a, 460)
    _beam(c, O, cam, (40, -470), (40, y), 120, 300, a * .8)
    mat(c, O, cam, x - 120, x + 520, y, a)
    _motes(c, O, cam, t, a, 22)
    person(c, O, cam, wpose(seq_pose(prayer_seq(), min(1., k / .92)), x, y, h), h, CREAM, a)
    _box("obj", [_p(O, -340, -230, cam), _p(O, 320, 440, cam)])


def tell(c, O, cam, k, t, a=1.):
    """الكبير يهدر للصغير: أقواس كلام تخرج منه وتطفى قبل ما توصل، والصغير يبقى كيما هو، قلبه خافت (الكلام بلا عمل)."""
    y = 440; ha, hc = 680, 470
    _pool(c, O, cam, 0, y, a, 420)
    g = .5 + .5 * math.sin(t * 5.)                         # يده تتحرك وهو يهدر
    po = dict(POSES["stand"]); po["el"] = (.1, -.66 + .02 * g); po["ha"] = (.22, -.7 + .08 * g)
    pa = person(c, O, cam, wpose(po, -230, y, ha, 1), ha, CREAM, a, face=1)
    pc_ = person(c, O, cam, wpose("stand", 200, y, hc, -1), hc, GOLD_L, a * .85, face=-1, heart=.15)
    if not pa or not pc_: return
    s = pa["hip"][2]; hx, hy = pa["head"][0] + 50 * s, pa["head"][1]
    tx = pc_["head"][0]
    for i in range(5):                                     # أقواس الكلام: تخرج وتخفّ وتطيح قبل الصغير
        u = ((t * .55 + i / 5.) % 1.); x = hx + (tx - hx) * .8 * u; r = (30 + 90 * u) * s
        arc = skia.Path(); arc.addArc(skia.Rect(x - r * .5, hy - r + 40 * s * u * u, x + r * .5, hy + r + 40 * s * u * u), -50, 100)
        c.drawPath(arc, _gs(CREAM, a * .8 * (1 - u) ** 1.5, 2.2 * s, 0)); c.drawPath(arc, _gs(CREAM, a * .25 * (1 - u), 8 * s, 6 * s))
    _motes(c, O, cam, t, a * .5, 10)
    _box("obj", [_p(O, -380, -260, cam), _p(O, 330, y, cam)])


def imitate(c, O, cam, k, t, a=1., lag=.08):
    """القدوة: الكبير يصلي قدّام، والصغير جنبه ووراه شوية يتبعه دايمًا بعد لحظة، وفي الأخير الزوج في نفس الوقفة."""
    y = 430; xa, ha = -20, 700; xc, hc, zc = -390, 440, 170
    _pool(c, O, cam, -60, y, a, 480)
    _beam(c, O, cam, (0, -470), (-40, y), 140, 360, a * .7)
    mat(c, O, cam, xc - 80, xc + 300, y, a * .85, zc - 55, zc + 55)
    mat(c, O, cam, xa - 110, xa + 470, y, a)
    _motes(c, O, cam, t, a, 18)
    ua = min(1., k / .86); uc = min(1., max(0., (k - lag) / .86))          # الصغير يبدأ بعد الكبير ويوصل لنفس الوقفة
    person(c, O, cam, wpose(seq_pose(prayer_seq(), uc), xc, y, hc), hc, GOLD_L, a, z=zc)
    person(c, O, cam, wpose(seq_pose(prayer_seq(), ua), xa, y, ha), ha, CREAM, a)
    _box("obj", [_p(O, -470, -180, cam, zc), _p(O, 320, 440, cam)])


def dawn(c, O, cam, k, t, a=1.):
    """غرفة قبل الفجر (من قريب): النافذة تضوي شوي بشوي وضوءها يمتد في الغرفة حتى الفراش؛ الشخص راقد، يقعد، يقعد على طرف الفراش، ثم يقوم."""
    lt = ss(min(1., k / .85)); y = 430; zb = 0.
    w = [_p(O, 110, -400, cam, 160), _p(O, 410, -400, cam, 160), _p(O, 410, -60, cam, 160), _p(O, 110, -60, cam, 160)]
    if not all(w): return
    s = w[0][2]
    sky = skia.GradientShader.MakeLinear([w[0][:2], w[3][:2]], [col(int(8 + 60 * lt), int(40 + 110 * lt), int(40 + 70 * lt)), col(int(20 + 230 * lt), int(50 + 170 * lt), int(40 + 90 * lt))])
    sp = skia.Paint(AntiAlias=True, Shader=sky); sp.setAlphaf(cl(a * (.5 + .4 * lt))); c.drawPath(_poly([p[:2] for p in w]), sp)
    if lt > .05: c.drawCircle((w[2][0] + w[3][0]) / 2, w[2][1] - 20 * s, 120 * s * lt, glow(col(255, 222, 160), .55 * a * lt, 60 * s))
    lit(c, _poly([p[:2] for p in w]), CREAM, a, s, fill=0, rim=.85, gl=.4, width=2.)
    mid = [_p(O, 260, -400, cam, 160), _p(O, 260, -60, cam, 160)]; lline(c, mid, CREAM, .7 * a, s, 1.5, .2)
    cr = [_p(O, 110, -230, cam, 160), _p(O, 410, -230, cam, 160)]; lline(c, cr, CREAM, .5 * a, s, 1.2, 0)
    reach = -380 * lt                                                          # ضوء النافذة يمتد على الأرض نحو الفراش
    fl = [w[3], w[2], _p(O, 330, y, cam, -40), _p(O, 120 + reach, y, cam, -40)]
    if all(fl):
        q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([w[3][:2], fl[3][:2]], [col(255, 225, 165), col(255, 225, 165) & 0x00FFFFFF], [0., 1.]))
        q.setAlphaf(cl(.3 * a * lt)); q.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 16 * s)); c.drawPath(_poly([p[:2] for p in fl]), q)
    _pool(c, O, cam, -40, y, a * (.5 + .5 * lt), 460)
    bt = 270                                                                   # الفراش: إطار من نور، مخدة عند اليسار
    top = [_p(O, -340, bt, cam, zb - 90), _p(O, 235, bt, cam, zb - 90), _p(O, 235, bt, cam, zb + 90), _p(O, -340, bt, cam, zb + 90)]
    side = [_p(O, -340, bt, cam, zb - 90), _p(O, 235, bt, cam, zb - 90), _p(O, 235, y - 20, cam, zb - 90), _p(O, -340, y - 20, cam, zb - 90)]
    if all(top) and all(side):
        lit(c, _poly([p[:2] for p in side]), GOLD, a * .8, s, fill=.22, rim=.7, gl=.2, width=1.5)
        lit(c, _poly([p[:2] for p in top]), CREAM, a * .8, s, fill=.12, rim=.6, gl=.2, width=1.2)
        for xl in (-330, 225):
            l0, l1 = _p(O, xl, y - 20, cam, zb - 90), _p(O, xl, y, cam, zb - 90); lline(c, [l0, l1], GOLD, .7 * a, s, 2, 0)
        pw = _p(O, -275, bt - 22, cam, zb)
        if pw: lit(c, skia.Path.Oval(skia.Rect(pw[0] - 62 * s, pw[1] - 24 * s, pw[0] + 62 * s, pw[1] + 24 * s)), CREAM, a, s, fill=.3, rim=.8, gl=.3, width=1.4)
    h = 620
    keys = [(0., wpose("lie", -45, bt, h)), (.2, wpose("lie", -45, bt, h)), (.36, wpose("situp", -45, bt, h)),
            (.54, wpose("edge", 200, y, h)), (.62, wpose("edge", 200, y, h)), (.8, wpose("stand", 320, y, h))]
    hb = [_p(O, -340, bt - 150, cam, zb - 90), _p(O, -320, bt - 150, cam, zb - 90), _p(O, -320, y - 20, cam, zb - 90), _p(O, -340, y - 20, cam, zb - 90)]
    if all(hb): lit(c, _poly([p[:2] for p in hb]), GOLD, a * .8, s, fill=.3, rim=.8, gl=.25, width=1.4)      # رأس الفراش
    _motes(c, O, cam, t, a * (.3 + .7 * lt), 16, (-300, -300, 420, 400))
    jw = keys_pose(keys, k)
    person(c, O, cam, jw, h, CREAM, a, heart=.3 + .7 * lt)
    off = ss(min(1., max(0., (k - .36) / .14)))           # الغطاء: فوق رجليه وهو راقد، ثم يتنحّى كي يقعد على الطرف
    x0b = -45 - 30 + 60 * off; x1b = -45 + .46 * h + 10 - 40 * off; th = .1 * h * (1 - .6 * off)
    bl = skia.Path(); q0, q1, q2, q3 = _p(O, x0b, bt + 2, cam, zb - 60), _p(O, x1b, bt + 2, cam, zb - 60), _p(O, x1b - 20, bt - th, cam, zb - 60), _p(O, x0b + 10, bt - th * 1.1, cam, zb - 60)
    if all((q0, q1, q2, q3)):
        bl.moveTo(*q0[:2]); bl.lineTo(*q1[:2]); bl.quadTo(q1[0] + 6 * s, (q1[1] + q2[1]) / 2, *q2[:2]); bl.quadTo((q2[0] + q3[0]) / 2, q3[1] - 14 * s, *q3[:2]); bl.close()
        lit(c, bl, GOLD_L, a, s, fill=.42, rim=.85, gl=.3, width=1.4)
    _box("obj", [_p(O, -350, -410, cam, 160), _p(O, 420, 440, cam)])


def doorway(c, O, cam, k, t, a=1.):
    """باب الدار من قريب (بلا رسم بيت): إطار بقوس من نور، الباب ينفتح والضوء الدافئ يفيض على الأرض، وأهل الدار في الضوء، والشخص يرجع ويدخل."""
    op = ss(min(1., k * 1.7)); y = 440
    fr = [_p(O, -210, y, cam), _p(O, -210, -200, cam), _p(O, 210, -200, cam), _p(O, 210, y, cam)]
    apex = _p(O, 0, -390, cam)
    if not all(fr) or not apex: return
    s = fr[0][2]
    def door_path(x0_, x1_, yb, yt, ya):
        pa = skia.Path(); l_ = _p(O, x0_, yb, cam); lt_ = _p(O, x0_, yt, cam); rt_ = _p(O, x1_, yt, cam); r_ = _p(O, x1_, yb, cam); ap = _p(O, (x0_ + x1_) / 2, ya, cam)
        pa.moveTo(*l_[:2]); pa.lineTo(*lt_[:2]); pa.quadTo(lt_[0], ap[1], ap[0], ap[1]); pa.quadTo(rt_[0], ap[1], *rt_[:2]); pa.lineTo(*r_[:2]); pa.close(); return pa
    inner = door_path(-180, 180, y, -190, -360)
    if op > .01:          # الضوء الدافئ في الداخل وأهل الدار
        q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([fr[1][:2], fr[0][:2]], [col(255, 232, 175), col(240, 190, 110)])); q.setAlphaf(cl(a * .55 * op)); c.drawPath(inner, q)
        c.save(); c.clipPath(inner, skia.ClipOp.kIntersect, True)
        _fig(c, O, cam, -60, 250, 300, CREAM, a * .55 * op, face=1)
        _fig(c, O, cam, 60, 300, 210, GOLD_L, a * .6 * op, face=-1)
        c.restore()
        fl = [_p(O, -180, y, cam), _p(O, 180, y, cam), _p(O, 420, y, cam, -380), _p(O, -420, y, cam, -380)]
        if all(fl):
            q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([fl[0][:2], fl[3][:2]], [col(255, 225, 160), col(255, 225, 160) & 0x00FFFFFF]))
            q.setAlphaf(cl(.35 * a * op)); q.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 14 * s)); c.drawPath(_poly([p[:2] for p in fl]), q)
        c.drawCircle(fr[1][0] + (fr[2][0] - fr[1][0]) / 2, (fr[1][1] + fr[0][1]) / 2, 420 * s * op, glow(GOLD_L, .25 * a * op, 140 * s))
    # درفة الباب: تدور للداخل (تضيق)
    dw = 360 * (1 - op)
    if dw > 4:
        leaf = door_path(-180, -180 + dw, y, -190, -360)
        lit(c, leaf, GOLD, a, s, fill=.35, rim=.85, gl=.25, width=1.5)
        kb = _p(O, -180 + dw * .85, 120, cam)
        if kb: c.drawCircle(kb[0], kb[1], 7 * s, glow(GOLD_L, a, 3 * s))
    lit(c, door_path(-215, 215, y, -195, -400), GOLD, a, s, fill=0, rim=.95, gl=.45, width=3.)          # الإطار
    lit(c, door_path(-180, 180, y, -190, -360), GOLD_L, a, s, fill=0, rim=.6, gl=0, width=1.2)
    _motes(c, O, cam, t, a * (.4 + .6 * op), 18, (-300, -350, 300, 420), colr=col(255, 225, 160))
    u = ss(min(1., k * 1.2))          # الشخص يقرب من الباب ويدخل في الضوء
    _fig(c, O, cam, 40 - 20 * u, 330 - 60 * u, 420 - 120 * u, CREAM, a * (1 - .7 * max(0., k - .85) / .15), face=1)
    _box("obj", [_p(O, -230, -410, cam), _p(O, 230, 445, cam)])


def meal(c, O, cam, k, t, a=1.):
    """سفرة على الأرض: صحن طعام وكأسان بين شخصين جالسين (واحد قريب وواحد مقابله أبعد)، يمدّون أيديهم للأكل."""
    y = 440
    cl1, cl2 = _p(O, -330, y, cam, -150), _p(O, 330, y, cam, 170)
    if not cl1 or not cl2: return
    reach = ss(min(1., k * 1.6))
    def sitter(x, z, h, face, colr):
        po = dict(POSES["sit"]); po["ha"] = (.18 + .16 * reach, -.22 + .1 * reach); po["el"] = (.09 + .08 * reach, -.3 + .04 * reach)
        return person(c, O, cam, wpose(po, x, y, h, face), h, colr, a, face=face, z=z)
    sitter(250, 190, 560, -1, GOLD_L)                                             # المقابل (أبعد)
    rim_ = [_p(O, 220 * math.cos(i * math.pi / 18), y, cam, 20 + 150 * math.sin(i * math.pi / 18)) for i in range(36)]
    if all(rim_):
        s = rim_[0][2]; lit(c, _poly([p[:2] for p in rim_]), GOLD, a, s, fill=.22, rim=.7, gl=.3, width=1.3)
    pl = _p(O, 0, y - 6, cam, 20)
    if pl:
        s = pl[2]; ov = skia.Path.Oval(skia.Rect(pl[0] - 105 * s, pl[1] - 28 * s, pl[0] + 105 * s, pl[1] + 28 * s))
        lit(c, ov, CREAM, a, s, fill=.35, rim=.9, gl=.35, width=1.6)
        food = skia.Path(); food.moveTo(pl[0] - 70 * s, pl[1]); food.cubicTo(pl[0] - 50 * s, pl[1] - 80 * s, pl[0] + 50 * s, pl[1] - 80 * s, pl[0] + 70 * s, pl[1]); food.close()
        lit(c, food, GOLD_L, a, s, fill=.45, rim=.8, gl=.4, width=1.3)
        for i in range(3):            # بخار
            st = skia.Path(); x0_ = pl[0] + (i - 1) * 30 * s; ph = t * .9 + i
            st.moveTo(x0_, pl[1] - 70 * s)
            for j_ in range(1, 7): st.lineTo(x0_ + 10 * s * math.sin(ph * 2 + j_), pl[1] - 70 * s - j_ * 26 * s)
            c.drawPath(st, _gs(CREAM, .35 * a * (.6 + .4 * math.sin(ph)), 2 * s, 1.5 * s))
    for cx_, cz in ((-150, -40), (160, 70)):          # كأسان من زجاج
        cp = _p(O, cx_, y - 4, cam, cz)
        if cp:
            s = cp[2]; cup = _poly([(cp[0] - 20 * s, cp[1] - 62 * s), (cp[0] + 20 * s, cp[1] - 62 * s), (cp[0] + 15 * s, cp[1]), (cp[0] - 15 * s, cp[1])])
            lit(c, cup, CREAM, a, s, fill=.18, rim=.9, gl=.3, width=1.3)
            c.drawRect(skia.Rect(cp[0] - 16 * s, cp[1] - 34 * s, cp[0] + 15 * s, cp[1] - 3 * s), P(GOLD_L, .3 * a))
    sitter(-280, -170, 640, 1, CREAM)                                            # القريب
    _motes(c, O, cam, t, a, 14, (-380, -200, 380, 400))
    _box("obj", [_p(O, -400, 40, cam, -170), _p(O, 360, y, cam, 190)])


def circle(c, O, cam, k, t, a=1.):
    """حلقة: ناس جالسين في دائرة على الأرض حول نور يكبر في وسطها، وخيوط نور تصل قلوبهم (مجلس علم، ذكر، اجتماع)."""
    y = 400; R = 330; g = ss(min(1., k * 1.4))
    ring = [_p(O, 1.25 * R * math.cos(i * math.pi / 24), y, cam, 85 + 220 * math.sin(i * math.pi / 24)) for i in range(48)]
    if not all(ring): return
    s0 = ring[0][2]
    lline(c, ring + ring[:1], GOLD, .5 * a, s0, 1.3, .3)
    ctr = _p(O, 0, y, cam, 85)
    hearts = []
    for x, z, h in ((-250, 230, 430), (250, 230, 430), (-330, -60, 540), (330, -60, 540)):     # البعيدين ثم القريبين، كل واحد يشوف للوسط
        face = -1 if x > 0 else 1
        pts = person(c, O, cam, wpose("sit", x - face * 60, y, h, face), h, CREAM, a, face=face, z=z, heart=.3 + .7 * g)
        if pts: hearts.append((pts["sh"][0] + (pts["hip"][0] - pts["sh"][0]) * .32, pts["sh"][1] + (pts["hip"][1] - pts["sh"][1]) * .32, pts["hip"][2]))
    if ctr:
        s = ctr[2]; cy_ = ctr[1] - 90 * s
        _beam(c, O, cam, (0, -460), (0, y), 60, 140 + 80 * g, a * (.4 + .6 * g))
        c.drawCircle(ctr[0], cy_, (60 + 180 * g) * s, glow(GOLD_L, .45 * a, (30 + 70 * g) * s))
        gem(c, ctr[0], cy_, 30 * s, GOLD, a, inner=.5 + .5 * g)
        if g > .3:
            for hx, hy, hs in hearts:
                lline(c, [(ctr[0], cy_), ((ctr[0] + hx) / 2, min(cy_, hy) - 40 * s), (hx, hy)], GOLD_L, .5 * a * (g - .3) / .7, hs, 1.2, .35)
    _motes(c, O, cam, t, a, 20, (-400, -350, 400, 400))
    _box("obj", [_p(O, -420, 100, cam, -60), _p(O, 420, y, cam, -60)])


def read(c, O, cam, k, t, a=1.):
    """شخص جالس يقرأ كتابًا مفتوحًا (صفحات بلا كتابة)، ونور ينزل على الكتاب ويطلع منه لقلبه."""
    y = 470; h = 960
    _pool(c, O, cam, 0, y, a, 420)
    _beam(c, O, cam, (110, -470), (110, 160), 70, 160, a * .7)
    pts = person(c, O, cam, wpose("read", -120, y, h), h, CREAM, a, heart=.4 + .6 * ss(k))
    if not pts: return
    hx, hy = pts["ha"][0], pts["ha"][1]; s = pts["hip"][2]
    lp = skia.Path(); lp.moveTo(hx, hy + 8 * s); lp.cubicTo(hx - 40 * s, hy - 4 * s, hx - 80 * s, hy - 10 * s, hx - 110 * s, hy - 4 * s); lp.lineTo(hx - 104 * s, hy - 74 * s)
    lp.cubicTo(hx - 75 * s, hy - 82 * s, hx - 35 * s, hy - 74 * s, hx, hy - 60 * s); lp.close()
    rp = skia.Path(); rp.moveTo(hx, hy + 8 * s); rp.cubicTo(hx + 40 * s, hy - 4 * s, hx + 80 * s, hy - 10 * s, hx + 110 * s, hy - 4 * s); rp.lineTo(hx + 104 * s, hy - 74 * s)
    rp.cubicTo(hx + 75 * s, hy - 82 * s, hx + 35 * s, hy - 74 * s, hx, hy - 60 * s); rp.close()
    for pg in (lp, rp): lit(c, pg, CREAM, a, s, fill=.4, rim=.9, gl=.35, width=1.4)
    for i in range(4):            # سطور بلا كتابة
        for sd in (-1, 1): lline(c, [(hx + sd * 18 * s, hy - 50 * s + i * 12 * s), (hx + sd * 88 * s, hy - 58 * s + i * 12 * s)], GOLD, .35 * a, s, 1., 0)
    c.drawCircle(hx, hy - 40 * s, 90 * s, glow(GOLD_L, .3 * a, 40 * s))
    hp = (pts["sh"][0] + (pts["hip"][0] - pts["sh"][0]) * .32, pts["sh"][1] + (pts["hip"][1] - pts["sh"][1]) * .32)
    for i in range(int(12 * min(1, k * 1.5))):      # نور من الكتاب للقلب
        u = ((t * .7 + i / 12.) % 1.)
        gx = hx + (hp[0] - hx) * u; gy = hy - 60 * s + (hp[1] - hy + 60 * s) * u - math.sin(u * math.pi) * 70 * s
        c.drawCircle(gx, gy, 5 * s, glow(GOLD_L, a * (1 - u * .6), 2.5 * s))
    _motes(c, O, cam, t, a, 16)
    _box("obj", [_p(O, -260, -140, cam), _p(O, 240, y, cam)])


def dua(c, O, cam, k, t, a=1.):
    """شخص جالس يرفع يديه بالدعاء، ونور ينزل من فوق ليديه وقلبه."""
    y = 460; h = 1000; g = ss(min(1., max(0., k - .25) / .5))
    _pool(c, O, cam, 0, y, a, 420)
    po = mixp(POSES["julus"], POSES["dua"], ss(min(1., k * 2.5)))
    _beam(c, O, cam, (90, -480), (90, 0), 50 + 40 * g, 130 + 60 * g, a * (.3 + .7 * g))
    pts = person(c, O, cam, wpose(po, -110, y, h), h, CREAM, a, heart=.3 + .7 * g)
    if pts:               # كفّان مفتوحتان للسماء
        s = pts["hip"][2]; hx, hy = pts["ha"][0], pts["ha"][1]
        for dx in (-26, 30):
            cup = skia.Path(); cup.moveTo(hx + dx * s - 44 * s, hy - 30 * s); cup.quadTo(hx + dx * s, hy + 34 * s, hx + dx * s + 44 * s, hy - 30 * s)
            c.drawPath(cup, P(CREAM, .25 * a)); c.drawPath(cup, _gs(CREAM, .95 * a, 3. * s, 0)); c.drawPath(cup, _gs(GOLD_L, .4 * a, 10 * s, 7 * s))
    if pts and g > 0:
        s = pts["hip"][2]; hx, hy = pts["ha"][0], pts["ha"][1]
        c.drawCircle(hx, hy - 20 * s, 80 * s * g, glow(GOLD_L, .45 * a * g, 30 * s))
        for i in range(10):
            u = ((t * .5 + i / 10.) % 1.); q = _p(O, 60 + 60 * math.sin(i * 2.1), -440 + 520 * u, cam)
            if q: c.drawCircle(q[0], q[1], 4 * s, glow(GOLD_L, a * g * (1 - u), 2 * s))
    _motes(c, O, cam, t, a, 14)
    _box("obj", [_p(O, -260, -200, cam), _p(O, 240, y, cam)])


def phone_scene(c, O, cam, k, t, a=1.):
    """شخص (نفس شخص العينة 4) منحني على هاتفه، ضوء بارد على وجهه، وإشعارات وشاشات صغيرة تدور حوله وتكثر."""
    y = 450; h = 760
    _pool(c, O, cam, 0, y, a, 380, colr=COLD)
    hand = _fig(c, O, cam, -20, y - .6 * h, h, CREAM, a, bow=.6, phone=1., face=1)
    pr = hand[1] if hand else None
    if not hand or not hand[0]: return
    hx, hy = hand[0]; s = pr[2]
    phone_icon(c, hx, hy - 10 * s, 20 * s, 34 * s, a, k)
    c.drawCircle(hx, hy - 120 * s, 150 * s, glow(COLD, .3 * a, 60 * s))
    n = 3 + int(9 * k)
    for i in range(n):          # شاشات صغيرة باردة تدور
        ang = i * 2.4 + t * (.5 + .1 * (i % 3)); rr = (220 + 30 * (i % 4)) * s
        x, yy = hx + math.cos(ang) * rr, hy - 120 * s + math.sin(ang) * rr * .8
        sc = skia.Path.RRect(skia.RRect.MakeRectXY(skia.Rect(x - 16 * s, yy - 26 * s, x + 16 * s, yy + 26 * s), 6 * s, 6 * s))
        lit(c, sc, COLD, .8 * a, s, fill=.3, rim=.8, gl=.35, width=1.2)
        c.drawCircle(x + 12 * s, yy - 22 * s, 4 * s, P(col(200, 235, 255), a))
    _box("obj", [_p(O, -260, -330, cam), _p(O, 260, y, cam)])


def clock(c, O, cam, k, t, a=1.):
    """ساعة كبيرة من نور عقاربها تدور بسرعة وتترك أثرًا: الوقت يمرّ."""
    ce = _p(O, 0, -40, cam)
    if not ce: return
    s = ce[2]; R = 330 * s
    c.drawCircle(ce[0], ce[1], R * 1.15, glow(GOLD, .18 * a, 80 * s))
    face_ = skia.Path.Circle(ce[0], ce[1], R)
    lit(c, face_, GREEN_D | 0xFF000000, a, s, fill=.0, rim=0, gl=0)
    q = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeRadial((ce[0], ce[1]), R, [col(20, 80, 64), col(6, 30, 24)])); q.setAlphaf(cl(.55 * a)); c.drawPath(face_, q)
    lit(c, face_, GOLD, a, s, fill=0, rim=.95, gl=.45, width=3)
    lit(c, skia.Path.Circle(ce[0], ce[1], R * .9), GOLD_L, a, s, fill=0, rim=.45, gl=0, width=1.2)
    for i in range(60):
        an = i * math.pi / 30; big = i % 5 == 0
        r0 = R * (.8 if big else .85)
        c.drawLine(ce[0] + math.cos(an) * r0, ce[1] + math.sin(an) * r0, ce[0] + math.cos(an) * R * .88, ce[1] + math.sin(an) * R * .88, _gs(GOLD_L, a * (.9 if big else .4), (3.5 if big else 1.4) * s, 0))
    mn = -math.pi / 2 + k * 10 * math.pi + t * .2; hr = -math.pi / 2 + k * math.pi * .9
    trail = skia.Path(); trail.addArc(skia.Rect(ce[0] - R * .7, ce[1] - R * .7, ce[0] + R * .7, ce[1] + R * .7), math.degrees(mn) - 70, 70)
    c.drawPath(trail, _gs(GOLD_L, .35 * a, 16 * s, 10 * s))
    for an, L, wd in ((mn, .74, 5), (hr, .5, 9)):
        c.drawLine(ce[0], ce[1], ce[0] + math.cos(an) * R * L, ce[1] + math.sin(an) * R * L, _gs(CREAM, .4 * a, wd * 3 * s, wd * 2 * s))
        c.drawLine(ce[0], ce[1], ce[0] + math.cos(an) * R * L, ce[1] + math.sin(an) * R * L, _gs(CREAM, a, wd * s, 0))
    gem(c, ce[0], ce[1], 22 * s, GOLD, a, inner=.7)
    _motes(c, O, cam, t, a, 18, colr=GOLD_L)
    _box("obj", [(ce[0] - R, ce[1] - R), (ce[0] + R, ce[1] + R)])



def tongue(c, O, cam, k, t, a=1.):
    """حفظ اللسان: ناس جالسين في الدار؛ واحد يبدا يهدر على غايب فتطلع منه نقاط مظلمة، الأب يرد بالخير فيخرج نور من قلبه
    والنقاط تذوب، والصغير يتفرج وقلبه يضوي (عفة اللسان، لا غيبة، الكلام الطيب)."""
    y = 430
    _pool(c, O, cam, 0, y, a, 460)
    talk = ss(min(1., k / .3)); ans = ss(cl((k - .38) / .3)); clean = ss(cl((k - .48) / .35))
    hg = 560                                                   # الضيف (يسار)
    pg = person(c, O, cam, wpose("sit", -300, y, hg, 1), hg, CREAM, a * .85, face=1, heart=.25)
    po = dict(POSES["sit"]); lift = ans                        # الأب يرفع يدو بلطف وهو يرد
    po["el"] = (.08 + .04 * lift, -.31 - .08 * lift); po["ha"] = (.2 + .06 * lift, -.25 - .22 * lift)
    hp = 680; pa = person(c, O, cam, wpose(po, 90, y, hp, -1), hp, CREAM, a, face=-1, heart=.4 + .6 * ans)
    hc = 460; pc_ = person(c, O, cam, wpose("sit", 330, y, hc, -1), hc, GOLD_L, a * .9, face=-1, z=40, heart=.2 + .8 * clean)
    if not (pg and pa and pc_): return
    gs_ = pg["head"][2]; gx, gy = pg["head"][0] + .05 * hg * gs_, pg["head"][1] + .02 * hg * gs_      # من فمّ اللي يهدر
    for i in range(26):                                        # النقاط المظلمة: تطلع من الضيف وتتكاثر فوق المجلس، ثم تذوب في النور
        u = ((t * .3 + i / 26.) % 1.) * talk
        if u <= 0: continue
        ang = -1.95 + 1.5 * ((i * .618) % 1.)                      # تخرج من الفم وتتفرق كسحابة فوق المجلس، ماشي خيط
        x = gx + math.cos(ang) * 360 * u * gs_ + 40 * math.sin(i * 2.3 + t) * gs_ * u + 160 * u * gs_; yy = gy + math.sin(ang) * 300 * u * gs_
        al = a * min(1., u * 5) * (1 - clean) * (1 - .4 * u)
        if al > .02:
            r = (9 + 9 * u) * gs_
            c.drawCircle(x, yy, r * 2.1, glow(col(150, 60, 110), .45 * al, r * 1.1))       # توهج بنفسجي أحمر باهت: يبان على الأخضر في الهاتف
            c.drawCircle(x, yy, r, P(col(30, 18, 34), al))
            c.drawCircle(x, yy, r, P(col(205, 150, 205), .85 * al, Style=skia.Paint.kStroke_Style, StrokeWidth=max(1., 1.6 * gs_)))
    hx = pa["sh"][0] + (pa["hip"][0] - pa["sh"][0]) * .32; hy = pa["sh"][1] + (pa["hip"][1] - pa["sh"][1]) * .32; s = pa["hip"][2]
    if ans > 0:                                                # النور من قلب الأب يتسع ويغطي النقاط
        c.drawCircle(hx, hy, (60 + 420 * clean) * s, glow(GOLD_L, .32 * a * ans, (30 + 130 * clean) * s))
        for i in range(3):
            r = ((t * .5 + i / 3.) % 1.) * 420 * s * ans
            ring = skia.Path(); ring.addCircle(hx, hy, r)
            c.drawPath(ring, _gs(GOLD_L, a * .5 * (1 - r / (420 * s + 1e-6)) * ans, 2 * s, 3 * s))
    _motes(c, O, cam, t, a * .6, 14)
    _box("obj", [_p(O, -440, -200, cam), _p(O, 420, y, cam)])


def show(c, O, cam, k, t, a=1.):
    """القدوة بالفعل: الكبير يسقي نبتة والصغير قدّامو يتفرج؛ من بعد الصغير يسقي نبتتو بنفس الحركة، والنبتتين يكبروا
    (اعمل قدامي، التعليم بالفعل ماشي بالكلام)."""
    y = 440
    _pool(c, O, cam, 0, y, a, 460)
    ua = ss(cl(k / .3)); wa = cl((k - .12) / .3)               # الكبير ينحني ويسقي
    uc = ss(cl((k - .5) / .25)); wc = cl((k - .6) / .3)        # الصغير يعاود نفس الحركة
    def pour(x, h, face, u, color, z=0.):
        po = dict(mixp(POSES["stand"], POSES_GIVE, u))
        po["sh"] = (po["sh"][0] + .04 * u, po["sh"][1] + .03 * u); po["head"] = (po["head"][0] + .07 * u, po["head"][1] + .06 * u)
        po["el"] = (.12 * u + .02 * (1 - u), -.63 + .02 * u); po["ha"] = (.27 * u + .03 * (1 - u), -.5 - .02 * u)
        return person(c, O, cam, wpose(po, x, y, h, face), h, color, a, face=face, z=z)
    def plant(x, g, z=0.):
        b = _p(O, x, y, cam, z); tp = _p(O, x, y - (40 + 170 * g), cam, z)
        if not (b and tp): return
        s = b[2]; c.drawLine(b[0], b[1], tp[0], tp[1], _gs(GOLD, a, 3 * s, 0))
        for side in (-1, 1):
            for j in range(int(1 + 3 * g)):
                yy = b[1] + (tp[1] - b[1]) * (.35 + .2 * j); lf = skia.Path(); lf.moveTo(b[0], yy)
                lf.quadTo(b[0] + side * 34 * s, yy - 20 * s, b[0] + side * 46 * s * (.6 + .4 * g), yy - 6 * s)
                c.drawPath(lf, _gs(GOLD_L, a * .9, 2.4 * s, 2 * s))
        c.drawCircle(b[0], b[1], 30 * s, glow(GOLD_L, .35 * a * (.4 + g), 14 * s))
    def can(pp, face, w):                                      # إبريق صغير في اليد، والماء ينزل منه
        if not pp: return
        s = pp["ha"][2]; hx, hy = pp["ha"][0], pp["ha"][1]
        body = skia.Path(); body.addRoundRect(skia.Rect(hx - 22 * s, hy - 4 * s, hx + 22 * s, hy + 30 * s), 8 * s, 8 * s)
        lit(c, body, CREAM, a, s, fill=.25, rim=.9, gl=.3, width=1.4)
        sx, sy = hx + face * 22 * s, hy + 6 * s; ex, ey = hx + face * 52 * s, hy - 8 * s
        c.drawLine(sx, sy, ex, ey, _gs(CREAM, a * .9, 3 * s, 1 * s))
        if 0 < w < 1:
            for i in range(8):
                u = ((t * 1.8 + i / 8.) % 1.)
                c.drawCircle(ex + face * 4 * s, ey + u * 140 * s, 5 * s, glow(col(170, 225, 235), .9 * a * (1 - u * .7), 3 * s))
    plant(-75, .25 + .75 * wa); plant(175, .2 + .8 * wc, 20)
    pa = pour(-300, 640, 1, ua, CREAM)
    pc_ = pour(330, 430, -1, uc, GOLD_L, 20)                  # الصغير قدّام الكبير يشوف فيه، من بعد يسقي نبتتو
    can(pa, 1, wa); can(pc_, -1, wc)
    _motes(c, O, cam, t, a * .6, 14)
    _box("obj", [_p(O, -440, -200, cam), _p(O, 420, y, cam, 20)])

DRAW.update({"tongue": tongue, "show": show, "tell": tell, "meal": meal, "circle": circle, "read": read, "dua": dua, "pray": pray, "phone_scene": phone_scene,
             "clock": clock, "dawn": dawn, "doorway": doorway, "imitate": imitate})

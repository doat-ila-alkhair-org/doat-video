"""هيكل الشخصيات بمفاصل (رأس، جذع، يدان بمرفق، رجلان بركبة) بأسلوب «دُعاة إلى الخير» المسطح، بلا ملامح وجه.
المشاعر تظهر بالوقفة: ميل الجذع، الرأس، اليدين. كل الزوايا بالراديان: 0 = الطرف نازل، الموجب = إلى الأمام (جهة النظر).
الشخصية تُرسم بالكود فقط؛ لا صور من أحد. ممنوع استعمالها لتصوير النبي ﷺ أو الصحابة: القصص لناس عاديين من اليوم."""
import math
import skia

def col(r, g, b, a=255): return (a << 24) | (r << 16) | (g << 8) | b
SKIN = col(214, 170, 128); SKIN_D = col(186, 140, 100)
WHITE = col(244, 240, 230); WHITE_D = col(214, 208, 196)
BEARD = col(58, 42, 32); BEARD_W = col(236, 232, 224)
DRESS = col(78, 104, 92); KHIMAR = col(52, 74, 66); KHIMAR_D = col(40, 58, 52)
GOLD = col(215, 170, 80); GOLD_L = col(243, 213, 138); CREAM = col(248, 244, 233)
SHOE = col(70, 50, 36)

# أدوار: الألوان والأحجام (h = الطول بالبكسل عند المقياس 1)
ROLES = {
    "man":    {"h": 1.00, "robe": WHITE, "robe_d": WHITE_D, "beard": BEARD, "cap": WHITE, "stoop": 0.0},
    "elder":  {"h": 0.96, "robe": col(226, 220, 204), "robe_d": col(196, 188, 170), "beard": col(205, 200, 190), "cap": col(236, 226, 196), "stoop": 0.16},
    "young":  {"h": 0.98, "robe": col(118, 148, 170), "robe_d": col(92, 120, 142), "beard": None, "cap": None, "stoop": 0.0},
    "mother": {"h": 0.90, "robe": DRESS, "robe_d": col(62, 86, 76), "khimar": KHIMAR, "stoop": 0.0},
    "grandmother": {"h": 0.86, "robe": col(96, 92, 84), "robe_d": col(78, 74, 68), "khimar": col(70, 66, 60), "stoop": 0.18},
    "child":  {"h": 0.60, "robe": col(214, 170, 80), "robe_d": col(186, 142, 60), "beard": None, "cap": WHITE, "stoop": 0.0},
    "neighbor": {"h": 0.97, "robe": col(150, 120, 90), "robe_d": col(124, 98, 72), "beard": BEARD, "cap": col(190, 60, 50), "stoop": 0.0},
}

# أطوال بالنسبة للطول الكلي
L_THIGH, L_SHIN, L_UARM, L_FARM = .25, .24, .19, .19
REST_SH, REST_EL = .07, .16      # الذراع ترتاح مايلة قليلًا للأمام: لا تظهر اليد ملصوقة بالخصر
TORSO, NECK, HEAD_R = .30, .045, .085

def pose(**kw):
    p = dict(sh_f=0., el_f=0., sh_b=0., el_b=0., hp_f=0., kn_f=0., hp_b=0., kn_b=0., lean=0., head=0., lift=0., sit=0.)
    p.update(kw); return p

def lerp_pose(a, b, t):
    return {k: a.get(k, 0.) + (b.get(k, 0.) - a.get(k, 0.)) * t for k in set(a) | set(b)}


class Character:
    def __init__(self, cid, role, x, scale=1.0, facing=1):
        self.id, self.role, self.x, self.scale, self.facing = cid, role, x, scale, facing
        self.R = ROLES[role]; self.p = pose(); self.hold = {}      # hold: {"f"|"b": prop}
        self.y = 0.; self.hands = {}; self.head_xy = (0, 0); self.visible = True; self.heart = 0.; self.glow = 0.

    # ── الحركة الأمامية (FK) ──
    def solve(self, ground_y):
        p = self.p; s = 420 * self.scale * self.R["h"]; f = self.facing
        def at(x, y, ang, L): return (x + f * math.sin(ang) * L * s, y + math.cos(ang) * L * s)
        def leg(hp, kn, hx, hy):
            k = at(hx, hy, hp, L_THIGH); a = at(k[0], k[1], hp - kn, L_SHIN); return k, a
        # الورك: الأرض ناقص الساق الأطول (حتى تلمس القدم الأرض)
        drop = max(math.cos(p["hp_f"]) * L_THIGH + math.cos(p["hp_f"] - p["kn_f"]) * L_SHIN,
                   math.cos(p["hp_b"]) * L_THIGH + math.cos(p["hp_b"] - p["kn_b"]) * L_SHIN)
        hx = self.x; hy = ground_y - drop * s - p["lift"] * s - p["sit"] * 0.0
        lean = p["lean"] + self.R.get("stoop", 0.)
        nx, ny = hx + f * math.sin(lean) * TORSO * s, hy - math.cos(lean) * TORSO * s     # الكتف/العنق
        head_a = lean * .6 + p["head"]
        hcx, hcy = nx + f * math.sin(head_a) * (NECK + HEAD_R) * s, ny - math.cos(head_a) * (NECK + HEAD_R) * s
        def arm(sh, el):
            ang = sh + REST_SH + lean * .3; el = el + REST_EL * max(0., 1 - abs(sh) * 2)
            e = at(nx, ny + .02 * s, ang, L_UARM); h = at(e[0], e[1], ang + el, L_FARM); return e, h
        kf, af = leg(p["hp_f"], p["kn_f"], hx + f * .015 * s, hy); kb, ab = leg(p["hp_b"], p["kn_b"], hx - f * .015 * s, hy)
        ef, hf = arm(p["sh_f"], p["el_f"]); eb, hb_ = arm(p["sh_b"], p["el_b"])
        self.j = dict(s=s, hip=(hx, hy), neck=(nx, ny), head=(hcx, hcy, head_a), lean=lean,
                      kf=kf, af=af, kb=kb, ab=ab, ef=ef, hf=hf, eb=eb, hb=hb_)
        self.hands = {"f": hf, "b": hb_}; self.head_xy = (hcx, hcy)
        return self.j

    def draw(self, c, ground_y, alpha=1.):
        if not self.visible: return
        j = self.solve(ground_y); s = j["s"]; R = self.R; f = self.facing
        def P(color, a=1., **kw):
            q = skia.Paint(AntiAlias=True, Color=color, **kw); q.setAlphaf(alpha * a); return q
        def limb(a, b, w, color):
            c.drawLine(a[0], a[1], b[0], b[1], P(color, Style=skia.Paint.kStroke_Style, StrokeWidth=w, StrokeCap=skia.Paint.kRound_Cap))
        fem = "khimar" in R
        # ظل
        c.drawOval(skia.Rect(j["hip"][0] - .16 * s, ground_y - .02 * s, j["hip"][0] + .16 * s, ground_y + .025 * s), P(0xFF000000, .22))
        # الرجل والذراع الخلفيتان
        limb(j["hip"], j["kb"], .075 * s, R["robe_d"]); limb(j["kb"], j["ab"], .06 * s, R["robe_d"])
        c.drawOval(skia.Rect(j["ab"][0] - .03 * s, j["ab"][1] - .018 * s, j["ab"][0] + .05 * s * f, j["ab"][1] + .012 * s).makeSorted(), P(SHOE))
        limb(j["neck"], j["eb"], .062 * s, R["robe_d"]); limb(j["eb"], j["hb"], .055 * s, R["robe_d"])
        c.drawCircle(j["hb"][0], j["hb"][1], .03 * s, P(SKIN_D))
        self._prop(c, "b", alpha)
        # الرجل الأمامية
        limb(j["hip"], j["kf"], .08 * s, R["robe"]); limb(j["kf"], j["af"], .065 * s, R["robe"])
        c.drawOval(skia.Rect(j["af"][0] - .03 * s, j["af"][1] - .018 * s, j["af"][0] + .05 * s * f, j["af"][1] + .012 * s).makeSorted(), P(SHOE))
        # الجذع: ثوب من الكتفين إلى الركبتين (يتبع الرجلين)
        nx, ny = j["neck"]; hx, hy = j["hip"]; lean = j["lean"]
        w_sh, w_hip = .08 * s, (.14 if fem else .125) * s
        px, py = math.cos(lean), math.sin(lean) * f          # عمودي على الجذع
        mid = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        hem = .96 if fem else .86                                # ثوب طويل إلى الكعبين (قصّة A) وليس رجلين رقيقتين
        kf2 = mid(j["kf"], j["af"], hem); kb2 = mid(j["kb"], j["ab"], hem)
        seat = self.p.get("hp_f", 0) > 1.2
        body = skia.Path()
        body.moveTo(nx - px * w_sh, ny - py * w_sh); body.lineTo(nx + px * w_sh, ny + py * w_sh)
        body.lineTo(hx + px * w_hip, hy + py * w_hip)
        front_x = max(kf2[0], kb2[0]) if f > 0 else min(kf2[0], kb2[0]); back_x = min(kf2[0], kb2[0]) if f > 0 else max(kf2[0], kb2[0])
        hem_y = max(kf2[1], kb2[1])
        flare = (.03 if seat else .085) * s
        if seat:   # جالس: الثوب يغطي الفخذين والركبتين حتى الأرض
            kx = max(j["kf"][0], j["kb"][0]) if f > 0 else min(j["kf"][0], j["kb"][0])
            body.lineTo(kx + f * .06 * s, min(j["kf"][1], j["kb"][1]) - .02 * s); body.lineTo(kx + f * .07 * s, ground_y - .005 * s)
            body.lineTo(hx - f * .1 * s, ground_y - .005 * s)
        else:
            body.lineTo(front_x + f * flare, hem_y); body.lineTo(back_x - f * flare, hem_y)
        body.lineTo(hx - px * w_hip, hy - py * w_hip); body.close()
        bp = P(R["robe"]); bp.setPathEffect(skia.CornerPathEffect.Make(.05 * s)); c.drawPath(body, bp)
        c.drawCircle(nx, ny + .03 * s, .085 * s, P(R["robe"]))          # كتفان مدوّران
        # الرأس
        hcx, hcy, ha = j["head"]; r = HEAD_R * s
        if fem:   # خمار ساتر يغطي الرأس والكتفين، والوجه بلا ملامح
            k = skia.Path(); k.addOval(skia.Rect(hcx - r * 1.35, hcy - r * 1.3, hcx + r * 1.35, hcy + r * 1.5))
            k.addOval(skia.Rect(nx - .14 * s, ny - .03 * s, nx + .14 * s, ny + .17 * s))
            c.drawPath(k, P(R["khimar"]))
            c.drawOval(skia.Rect(hcx - r * .62 + f * r * .2, hcy - r * .72, hcx + r * .62 + f * r * .2, hcy + r * .7), P(SKIN))
        else:
            c.drawCircle(hcx, hcy, r, P(SKIN))
            if R.get("beard"):   # لحية في النصف السفلي، مائلة قليلًا لجهة النظر
                c.save(); c.rotate(math.degrees(ha) * f * .6, hcx, hcy)
                c.drawArc(skia.Rect(hcx - r * .9 + f * r * .15, hcy - r * .05, hcx + r * .9 + f * r * .15, hcy + r * 1.3), 0, 180, True, P(R["beard"]))
                c.restore()
            if R.get("cap"):
                c.save(); c.rotate(math.degrees(ha) * f, hcx, hcy)
                c.drawArc(skia.Rect(hcx - r * 1.02, hcy - r * 1.15, hcx + r * 1.02, hcy + r * .55), 180, 180, True, P(R["cap"])); c.restore()
            else:   # شعر قصير
                c.save(); c.rotate(math.degrees(ha) * f, hcx, hcy)
                c.drawArc(skia.Rect(hcx - r, hcy - r * 1.05, hcx + r, hcy + r * .3), 180, 180, True, P(BEARD)); c.restore()
        if self.heart > 0 and False:   # (يُرسم في المسرح فوق الجميع): «إصلاح القلب» (رمز فقط)
            cx_, cy_ = nx + f * .02 * s, ny + .1 * s; r_ = .05 * s * (.6 + .4 * self.heart)
            c.drawCircle(cx_, cy_, r_ * 3.2, P(GOLD_L, .35 * self.heart, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, r_)))
            hp_ = skia.Path(); hp_.moveTo(cx_, cy_ + r_ * .9)
            hp_.cubicTo(cx_ - r_ * 1.6, cy_ - r_ * .1, cx_ - r_ * .7, cy_ - r_ * 1.3, cx_, cy_ - r_ * .45)
            hp_.cubicTo(cx_ + r_ * .7, cy_ - r_ * 1.3, cx_ + r_ * 1.6, cy_ - r_ * .1, cx_, cy_ + r_ * .9)
            c.drawPath(hp_, P(GOLD, self.heart))
        if self.glow > 0:    # ضوء الشاشة على الوجه
            c.drawCircle(hcx + f * r * .6, hcy, r * 1.4, P(col(160, 215, 255), .22 * self.glow, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, r * .6)))
        # الذراع الأمامية فوق الجسم
        limb(j["neck"], j["ef"], .068 * s, R["robe"]); limb(j["ef"], j["hf"], .06 * s, R["robe"])
        c.drawCircle(j["hf"][0], j["hf"][1], .032 * s, P(SKIN))
        self._prop(c, "f", alpha)

    def _prop(self, c, side, alpha):
        p = self.hold.get(side)
        if p: p.draw(c, self.hands[side][0], self.hands[side][1], self.j["s"], alpha)


# ═════════ أدوات تُحمل ═════════
class Prop:
    def __init__(self, kind): self.kind = kind; self.tilt = 0.; self.level = 1.
    def draw(self, c, x, y, s, alpha=1.):
        def P(color, a=1., **kw):
            q = skia.Paint(AntiAlias=True, Color=color, **kw); q.setAlphaf(alpha * a); return q
        k = self.kind; u = .085 * s
        if k == "gift":
            c.drawRect(skia.Rect(x - u, y - u * 1.6, x + u, y + u * .2), P(col(190, 60, 50)))
            c.drawRect(skia.Rect(x - u * .18, y - u * 1.6, x + u * .18, y + u * .2), P(GOLD))
        elif k == "meal":         # صحن كسكسي وخبزة: طعام يُعرف من أول نظرة
            c.drawOval(skia.Rect(x - u * 1.7, y - u * .5, x + u * 1.7, y + u * .25), P(col(0, 0, 0), .18))
            c.drawArc(skia.Rect(x - u * 1.5, y - u * 1.0, x + u * 1.5, y + u * .35), 0, 180, True, P(CREAM))
            c.drawRect(skia.Rect(x - u * 1.5, y - u * .36, x + u * 1.5, y - u * .3), P(GOLD))
            c.drawArc(skia.Rect(x - u * 1.25, y - u * 1.35, x + u * 1.25, y - u * .05), 180, 180, True, P(col(222, 180, 96)))
            for d in (-.5, 0, .45): c.drawCircle(x + d * u, y - u * .75, u * .16, P(col(190, 90, 50)))
            c.drawOval(skia.Rect(x + u * 1.1, y - u * .55, x + u * 2.3, y + u * .05), P(col(206, 150, 80)))
        elif k == "bread":
            c.drawOval(skia.Rect(x - u * 1.3, y - u * .9, x + u * 1.3, y + u * .3), P(col(206, 150, 80)))
        elif k == "coin":
            c.drawCircle(x, y - u * .3, u * .45, P(GOLD)); c.drawCircle(x, y - u * .3, u * .3, P(GOLD_L))
        elif k == "seed_bag":
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - u * .8, y - u * 1.4, x + u * .8, y + u * .2), u * .4, u * .4), P(col(170, 130, 80)))
        elif k == "can":
            c.save(); c.rotate(math.degrees(self.tilt), x, y)
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - u, y - u * 1.1, x + u * .7, y + u * .3), u * .2, u * .2), P(col(80, 140, 150)))
            c.drawLine(x + u * .7, y - u * .6, x + u * 1.8, y - u * 1.2, P(col(80, 140, 150), Style=skia.Paint.kStroke_Style, StrokeWidth=u * .3))
            c.restore()
        elif k == "basket":
            c.drawArc(skia.Rect(x - u * 1.3, y - u * 1.0, x + u * 1.3, y + u * 1.0), 0, 180, True, P(col(160, 110, 60)))
            for d in (-.6, 0, .6): c.drawCircle(x + d * u, y - u * .1, u * .35, P(col(200, 80, 60)))
        elif k == "book":
            c.drawRect(skia.Rect(x - u * 1.1, y - u * .9, x + u * 1.1, y + u * .1), P(col(30, 90, 70)))
            c.drawRect(skia.Rect(x - u * .05, y - u * .9, x + u * .05, y + u * .1), P(GOLD))
        elif k == "cane":
            c.drawLine(x, y, x + u * .3, y + u * 6.2, P(col(110, 80, 50), Style=skia.Paint.kStroke_Style, StrokeWidth=u * .28, StrokeCap=skia.Paint.kRound_Cap))
        elif k == "phone":        # هاتف يضيء الوجه: الملهي
            c.save(); c.rotate(-25 * (1 if self.tilt >= 0 else -1), x, y)
            c.drawCircle(x, y - u * .4, u * 2.6, P(col(150, 210, 255), .18 + .06 * math.sin(self.level * 9)))
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - u * .5, y - u * 1.1, x + u * .5, y + u * .3), u * .15, u * .15), P(col(30, 30, 36)))
            c.drawRect(skia.Rect(x - u * .4, y - u * 1.0, x + u * .4, y + u * .2), P(col(170, 220, 255)))
            c.restore()
        elif k == "lantern":
            c.drawCircle(x, y + u * .9, u * 2.2, P(GOLD_L, .25)); c.drawRect(skia.Rect(x - u * .5, y + u * .2, x + u * .5, y + u * 1.4), P(GOLD))
            c.drawCircle(x, y + u * .8, u * .3, P(col(255, 240, 190)))

PROPS = ["gift", "meal", "bread", "coin", "seed_bag", "can", "basket", "book", "cane", "lantern", "phone"]


def draw_heart(c, ch, alpha=1.):
    """قلب ذهبي يضيء في صدر الشخص، فوق كل الشخصيات حتى لا يغطيه الحضن."""
    if ch.heart <= 0: return
    j = ch.j; s = j["s"]; nx, ny = j["neck"]; f = ch.facing
    cx_, cy_ = nx + f * .02 * s, ny + .1 * s; r_ = .075 * s * (.6 + .4 * ch.heart)
    q = skia.Paint(AntiAlias=True, Color=GOLD_L); q.setAlphaf(.45 * ch.heart * alpha); q.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, r_ * 1.2))
    c.drawCircle(cx_, cy_, r_ * 3.4, q)
    hp_ = skia.Path(); hp_.moveTo(cx_, cy_ + r_ * .9)
    hp_.cubicTo(cx_ - r_ * 1.6, cy_ - r_ * .1, cx_ - r_ * .7, cy_ - r_ * 1.3, cx_, cy_ - r_ * .45)
    hp_.cubicTo(cx_ + r_ * .7, cy_ - r_ * 1.3, cx_ + r_ * 1.6, cy_ - r_ * .1, cx_, cy_ + r_ * .9)
    q2 = skia.Paint(AntiAlias=True, Color=GOLD); q2.setAlphaf(min(1., ch.heart) * alpha); c.drawPath(hp_, q2)

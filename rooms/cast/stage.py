"""المسرح: الأماكن (دار، حومة، حقل، جامع، سوق) ووقت النهار، والشخصيات تؤدي الأفعال في وقتها، والكاميرا تقرب من الفاعل،
والمعيّن الذهبي (هوية دُعاة) يحوم فوق من يفعل. كل شيء مرسوم بالكود."""
import math, random
import skia
from rig import Character, GOLD, GOLD_L, CREAM, col, pose
from actions import ACTIONS, Beat, STAND, cl, ease, inout

W, H = 1080, 1920
GROUND = 1240
PLACES = ["home", "street", "field", "mosque", "market"]
TIMES = ["day", "evening", "night"]
SAND, SAND_D, DOOR = col(196, 160, 104), col(160, 124, 76), col(92, 60, 36)
PALM, PALM_D, TRUNK = col(24, 92, 62), col(16, 64, 44), col(120, 86, 52)

def P(color, a=1., **kw):
    q = skia.Paint(AntiAlias=True, Color=color, **kw); q.setAlphaf(cl(a)); return q
def blur(color, sigma, a):
    q = P(color, a); q.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma)); return q

SKY = {"day": (col(10, 86, 66), col(6, 60, 46)), "evening": (col(120, 70, 40), col(20, 60, 50)), "night": (col(6, 26, 30), col(4, 40, 34))}


class Scene:
    def __init__(self, spec, cast_spec, t0, t1, seed=0):
        self.place, self.time = spec.get("place", "home"), spec.get("time", "day")
        self.shot = spec.get("shot", "medium"); self.t0, self.t1 = t0, t1
        self.rnd = random.Random(seed); self.door_open = 0.; self.plant = None; self._drops = None
        self.cast = {}
        roles = {c["id"]: c["role"] for c in cast_spec}
        for st in spec.get("setup", []):
            cid = st["actor"]; x = self.xmap(float(st.get("x", .5)))
            ch = Character(cid, roles[cid], x, 1.0, 1 if st.get("facing", "right") == "right" else -1)
            pz = st.get("pose", "stand")
            from actions import SITP
            ch.base = pose(**dict(SITP, lean=.3), head=.3) if pz == "fallen" else pose(**SITP, sh_f=.6, el_f=.7) if pz == "sit" else pose()
            if st.get("prop"):
                from rig import Prop; ch.hold["f"] = Prop(st["prop"])
            ch.x0, ch.f0, ch.hold0 = ch.x, ch.facing, dict(ch.hold)
            self.cast[cid] = ch
        self.beats = []

    def xmap(self, x):
        """الشخصيات في الساحة المفتوحة؛ الدار في أقصى اليمين لا تغطيهم."""
        return 110 + x * ((W * .66 if self.place == "home" else W - 110) - 110)

    def anchor(self, name, x=None):
        if x is not None: return self.xmap(float(x))
        return {"door": W * .86 - 30, "left": W * .18, "right": W * .82, "center": W * .5}.get(name, W * .5)

    def plant_at(self, x, level):
        if self.plant is None: self.plant = [x, 0.]
        self.plant[1] = max(self.plant[1], level)

    def drops(self, x, y, t): self._drops = (x, y, t)

    # ── تقييم الزمن ──
    def update(self, t):
        self._drops = None; self.door_open = 0.; self.plant = None
        for ch in self.cast.values():                 # كل إطار يُحسب من البداية: نفس النتيجة مهما كان ترتيب الإطارات
            ch.p = dict(ch.base); ch._busy = False; ch.x, ch.facing, ch.hold = ch.x0, ch.f0, dict(ch.hold0)
            ch.solve(GROUND)
        # الأفعال بالترتيب؛ ما انتهى يترك أثره (المكان، الأداة)
        for b in sorted(self.beats, key=lambda b: b.t0):
            ch = self.cast.get(b.actor)
            if not ch or t < b.t0: continue
            b.start = {"x": ch.x}
            if b.target in self.cast: self.cast[b.target].solve(GROUND)
            ch.solve(GROUND)
            u = cl((t - b.t0) / max(.2, b.t1 - b.t0))
            ACTIONS[b.action][3](ch, u, self, b, t)
            ch._busy = t <= b.t1
            if t > b.t1:            # بعد الفعل: يبقى في آخر وقفة إن كانت حالة (جلوس، ركوع) وإلا يرجع واقفًا
                if b.action in ("sit", "sit_beside", "fall", "regret", "dua", "weak", "read", "kiss_head", "hug"): pass
                else: ch.p = dict(ch.base) if b.action not in ("help_up",) else pose()
                if b.action == "help_up" and b.target in self.cast: self.cast[b.target].base = pose()
        for ch in self.cast.values():
            ch.p["head"] = ch.p.get("head", 0.) + .015 * math.sin(t * 2.1 + ch.x * .01)

    def focus(self, t):
        act = [b for b in self.beats if b.t0 <= t <= b.t1]
        ids = {b.actor for b in act} | {b.target for b in act if b.target in self.cast}
        chs = [self.cast[i] for i in ids if i in self.cast] or list(self.cast.values())
        if not chs: return W / 2, GROUND - 300
        return sum(c.x for c in chs) / len(chs), GROUND - 260

    # ── الرسم ──
    def background(self, c, t):
        top, bot = SKY.get(self.time, SKY["day"])
        c.drawRect(skia.Rect(-600, -600, W + 600, GROUND + 10), skia.Paint(Color=top))
        c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, GROUND)], [top, bot])))
        # نقش خفيف كالمرجع
        for gx in range(0, W + 120, 120):
            for gy in range(80, GROUND, 120):
                c.drawCircle(gx + (60 if (gy // 120) % 2 else 0), gy, 26, P(0xFFFFFFFF, .025, Style=skia.Paint.kStroke_Style, StrokeWidth=2))
        if self.time == "day":
            c.drawCircle(W * .8, 300, 110, blur(GOLD_L, 60, .35)); c.drawCircle(W * .8, 300, 60, P(GOLD_L, .55))
        elif self.time == "evening":
            c.drawCircle(W * .3, GROUND - 40, 200, blur(col(255, 170, 90), 90, .4)); c.drawCircle(W * .3, GROUND - 40, 80, P(col(255, 190, 110), .6))
        else:
            r = random.Random(5)
            for k in range(70): c.drawCircle(r.random() * W, r.random() * GROUND * .6, 1.5 + r.random() * 2, P(CREAM, (.4 + .5 * math.sin(t * 2 + k)) * .8))
            c.drawCircle(W * .78, 280, 70, P(CREAM, .9)); c.drawCircle(W * .78 + 28, 262, 64, P(SKY["night"][0]))
        c.drawRect(skia.Rect(-600, GROUND, W + 600, H + 400), P(col(10, 58, 44)))
        c.drawOval(skia.Rect(-300, GROUND - 40, W + 300, GROUND + 90), P(col(14, 70, 52)))
        getattr(self, "place_" + self.place, self.place_home)(c, t)

    def lit(self): return self.time == "night" or self.time == "evening"

    def palm(self, c, x, h, t, k=1.):
        sw = math.sin(t * 1.2 + x) * 8
        c.drawLine(x, GROUND + 10, x + sw, GROUND - h, P(TRUNK, Style=skia.Paint.kStroke_Style, StrokeWidth=16 * k, StrokeCap=skia.Paint.kRound_Cap))
        for j in range(6):
            a = math.radians(-160 + j * 28 + sw * .6); L = (120 + 30 * (j % 2)) * k
            p = skia.Path(); p.moveTo(x + sw, GROUND - h); p.quadTo(x + sw + L * .5 * math.cos(a), GROUND - h - 30, x + sw + L * math.cos(a), GROUND - h + L * math.sin(a) * .6 + 40)
            c.drawPath(p, P(PALM if j % 2 else PALM_D, Style=skia.Paint.kStroke_Style, StrokeWidth=14 * k, StrokeCap=skia.Paint.kRound_Cap))

    def house(self, c, x, w=330, h=390):
        y = GROUND
        c.drawRect(skia.Rect(x - w / 2, y - h, x + w / 2, y), P(SAND)); c.drawRect(skia.Rect(x - w / 2 - 12, y - h - 18, x + w / 2 + 12, y - h), P(SAND_D))
        dw, dh = 110, 250
        c.drawRect(skia.Rect(x - dw / 2, y - dh, x + dw / 2, y), P(col(40, 26, 16)))
        if self.lit() or self.door_open > 0: c.drawRect(skia.Rect(x - dw / 2, y - dh, x + dw / 2, y), P(GOLD_L, .5 * max(self.door_open, .4 if self.lit() else 0)))
        k = 1 - self.door_open * .85                  # الباب ينفتح (يضيق كأنه يدور)
        c.drawRect(skia.Rect(x - dw / 2, y - dh, x - dw / 2 + dw * k, y), P(DOOR))
        c.drawArc(skia.Rect(x - dw / 2, y - dh - dw / 2, x + dw / 2, y - dh + dw / 2), 180, 180, True, P(DOOR))
        c.drawRect(skia.Rect(x + w / 2 - 80, y - h + 50, x + w / 2 - 30, y - h + 100), P(GOLD_L if self.lit() else col(60, 40, 24), .9))

    def place_home(self, c, t):
        self.palm(c, 60, 330, t); self.house(c, W * .88, 300, 360)

    def place_street(self, c, t):
        for k, (x, w, h, tone) in enumerate(((120, 260, 520, 0), (380, 230, 420, 1), (620, 280, 600, 0), (900, 260, 460, 1))):
            colr = SAND if tone == 0 else SAND_D
            c.drawRect(skia.Rect(x - w / 2, GROUND - h, x + w / 2, GROUND), P(colr))
            for wy in range(GROUND - h + 60, GROUND - 120, 110):
                for wx in (x - w / 4, x + w / 4):
                    c.drawRect(skia.Rect(wx - 22, wy, wx + 22, wy + 50), P(GOLD_L if self.lit() and (wx + wy) % 3 else col(60, 40, 24), .85))
        c.drawLine(W * .5, GROUND, W * .5, GROUND - 420, P(col(40, 50, 46), Style=skia.Paint.kStroke_Style, StrokeWidth=8))
        c.drawCircle(W * .5, GROUND - 430, 18, P(GOLD_L if self.lit() else CREAM, .9))

    def place_field(self, c, t):
        for k in range(5):
            y = GROUND - 10 + k * 22
            c.drawLine(-50, y, W + 50, y + 4, P(col(92, 62, 36), .7, Style=skia.Paint.kStroke_Style, StrokeWidth=10))
        for x in (90, 980): self.palm(c, x, 300, t, .9)
        for x in range(160, W, 140):
            c.drawLine(x, GROUND - 2, x, GROUND - 40, P(col(60, 130, 80), Style=skia.Paint.kStroke_Style, StrokeWidth=5))

    def place_mosque(self, c, t):
        cx = W * .62; base = GROUND
        c.drawRect(skia.Rect(cx - 260, base - 330, cx + 260, base), P(CREAM, .92))
        c.drawArc(skia.Rect(cx - 170, base - 560, cx + 170, base - 230), 180, 180, True, P(GOLD, .95))
        c.drawRect(skia.Rect(cx + 300, base - 720, cx + 360, base), P(CREAM, .92))
        c.drawArc(skia.Rect(cx + 296, base - 790, cx + 364, base - 690), 180, 180, True, P(GOLD))
        for ax in (cx - 160, cx, cx + 160):
            c.drawRect(skia.Rect(ax - 40, base - 200, ax + 40, base), P(col(30, 80, 64)))
            c.drawArc(skia.Rect(ax - 40, base - 240, ax + 40, base - 160), 180, 180, True, P(col(30, 80, 64)))
            if self.lit(): c.drawRect(skia.Rect(ax - 40, base - 200, ax + 40, base), P(GOLD_L, .35))

    def place_market(self, c, t):
        for k, x in enumerate((180, 540, 900)):
            c.drawRect(skia.Rect(x - 150, GROUND - 180, x + 150, GROUND), P(SAND_D))
            for j in range(6):
                c.drawRect(skia.Rect(x - 170 + j * 57, GROUND - 330, x - 170 + (j + 1) * 57, GROUND - 260),
                           P(col(190, 60, 50) if (j + k) % 2 else CREAM))
            for j in range(4): c.drawCircle(x - 90 + j * 60, GROUND - 200, 24, P([col(200, 80, 60), GOLD, col(120, 160, 70), col(230, 140, 60)][j]))

    def foreground(self, c, t):
        if self.plant:
            x, lv = self.plant; h = 30 + 170 * lv
            c.drawLine(x, GROUND + 4, x, GROUND - h, P(col(70, 150, 80), Style=skia.Paint.kStroke_Style, StrokeWidth=8, StrokeCap=skia.Paint.kRound_Cap))
            for k in range(int(1 + lv * 5)):
                yy = GROUND - 20 - k * h / 6; s = 18 + 14 * lv; d = 1 if k % 2 else -1
                lf = skia.Path(); lf.moveTo(x, yy); lf.quadTo(x + d * s * 1.4, yy - s * 1.2, x + d * s * 2, yy - s * .2); lf.quadTo(x + d * s, yy + s * .3, x, yy)
                c.drawPath(lf, P(col(90, 170, 90)))
            if lv > .9: c.drawCircle(x, GROUND - h - 10, 22, P(GOLD_L))
        if self._drops:
            x, y, t = self._drops
            for k in range(8):
                ph = (t * 2.4 + k / 8) % 1.; c.drawCircle(x + (k % 3 - 1) * 8, y + ph * (GROUND - y), 5, P(col(170, 220, 240), 1 - ph * .5))

    def draw(self, c, t, cam=True, show_diamond=True):
        self.update(t)
        c.save()
        fx, fy = self.focus(t)
        z = {"wide": 1.2, "medium": 1.5, "close": 1.8}.get(self.shot, 1.5)
        z *= 1 + .05 * inout((t - self.t0) / max(.5, self.t1 - self.t0))        # دفع خفيف طول المشهد
        if cam:
            fx = max(W / (2 * z), min(W - W / (2 * z), fx))       # لا نخرج عن المسرح
            self._cx = getattr(self, "_cx", fx); cx = fx
            c.translate(W / 2, GROUND + 20); c.scale(z, z); c.translate(-cx, -(GROUND + 20))
        self.background(c, t)
        for ch in sorted(self.cast.values(), key=lambda q: (q._busy, q.scale)):   # من يفعل الآن في الأمام
            ch.draw(c, GROUND)
        self.foreground(c, t)
        if show_diamond: self.diamond(c, t)
        c.restore()

    def diamond(self, c, t):
        a = 1 - cl((t - self.t0 - 1.2) / .6)               # المعيّن يفتح المشهد ثم يختفي حتى لا يُحسب جزءًا من القصة
        if a <= 0: return
        act = [b for b in self.beats if b.t0 <= t <= b.t1]
        if act and act[-1].actor in self.cast:
            hx, hy = self.cast[act[-1].actor].head_xy; x, y = hx, hy - 120 - 12 * math.sin(t * 3)
        else:
            x, y = W / 2, 520 + 14 * math.sin(t * 2)
        self._dxy = getattr(self, "_dxy", (x, y)); dx, dy = self._dxy; dx += (x - dx) * .18; dy += (y - dy) * .18; self._dxy = (dx, dy)
        r = 30
        c.drawCircle(dx, dy, r * 2.4, blur(GOLD_L, r, .45 * a))
        d = skia.Path(); d.moveTo(dx, dy - r * 1.2); d.lineTo(dx + r, dy); d.lineTo(dx, dy + r * 1.2); d.lineTo(dx - r, dy); d.close()
        c.drawPath(d, P(GOLD, a)); h = skia.Path(); h.moveTo(dx, dy - r * 1.2); h.lineTo(dx + r, dy); h.lineTo(dx, dy); h.close(); c.drawPath(h, P(GOLD_L, a))

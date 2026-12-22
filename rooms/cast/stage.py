"""المسرح: الأماكن (دار، حومة، حقل، جامع، سوق) ووقت النهار، والشخصيات تؤدي الأفعال في وقتها، والكاميرا تقرب من الفاعل،
والمعيّن الذهبي (هوية دُعاة) يحوم فوق من يفعل. كل شيء مرسوم بالكود."""
import math, random
import skia
from rig import Character, GOLD, GOLD_L, CREAM, col, pose, draw_heart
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
            self.cast[cid] = ch
        # مسافة دنيا بين الشخصيات: الجالس تمتد ركبتاه، فلا يتراكبون
        order = sorted(self.cast.values(), key=lambda q: q.x)
        def need(a, b): return 420 * (.56 if (a.base.get("hp_f", 0) > 1.2 or b.base.get("hp_f", 0) > 1.2) else .34)
        for _ in range(3):
            for a, b in zip(order, order[1:]):
                gap = need(a, b) - (b.x - a.x)
                if gap > 0: a.x -= gap / 2; b.x += gap / 2
            lo, hi = order[0].x, order[-1].x
            if lo < 130: [setattr(q, "x", q.x + 130 - lo) for q in order]
            if hi > W - 130: [setattr(q, "x", q.x - (hi - (W - 130))) for q in order]
        for ch in self.cast.values(): ch.x0, ch.f0, ch.hold0 = ch.x, ch.facing, dict(ch.hold)
        self.beats = []

    def xmap(self, x):
        """الشخصيات في الساحة المفتوحة؛ الدار في أقصى اليمين لا تغطيهم."""
        return 150 + x * (W - 300)

    def anchor(self, name, x=None):
        if x is not None: return self.xmap(float(x))
        return {"door": W * .9 - 110, "left": W * .18, "right": W * .82, "center": W * .5, "tv": W * .1}.get(name, W * .5)

    def plant_at(self, x, level):
        if self.plant is None: self.plant = [x, 0.]
        self.plant[1] = max(self.plant[1], level)

    def drops(self, x, y, t): self._drops = (x, y, t)

    # ── تقييم الزمن ──
    def update(self, t):
        self._drops = None; self.door_open = 0.; self.plant = None; self.tv_on = False; self.floor = []; self.warm = 0.; self.stand = None
        for ch in self.cast.values():                 # كل إطار يُحسب من البداية: نفس النتيجة مهما كان ترتيب الإطارات
            ch.p = dict(ch.base); ch._busy = False; ch.x, ch.facing, ch.hold = ch.x0, ch.f0, dict(ch.hold0); ch.heart = 0.; ch.glow = 0.; ch._hugging = False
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
                if b.action in ("sit", "sit_beside", "fall", "regret", "dua", "weak", "read", "kiss_head", "hug",
                                "use_phone", "watch_tv", "let_down", "sit_alone", "eat", "heart_light", "notice"): pass
                else: ch.p = dict(ch.base) if b.action not in ("help_up",) else pose()
                if b.action == "help_up" and b.target in self.cast: self.cast[b.target].base = pose()
        for ch in self.cast.values():            # الكتاب المحمول يبقى عند الصدر (احترام، وما يبانش متدلي)
            bk = ch.hold.get("f")
            if bk and bk.kind == "book" and ch.p.get("sh_f", 0) < .6:
                ch.p["sh_f"], ch.p["el_f"] = .8, 1.4; bk.tilt = 0.          # عند الصدر، بعيد عن الفم
        for ch in self.cast.values():            # حياة خفيفة: تنفس، ميل الوزن، الذراعان تتأرجحان قليلًا
            ph = t * 1.9 + ch.x0 * .013
            ch.p["head"] = ch.p.get("head", 0.) + .02 * math.sin(ph * 1.1)
            if not ch._busy:
                ch.p["lean"] = ch.p.get("lean", 0.) + .012 * math.sin(ph)
                ch.p["sh_f"] = ch.p.get("sh_f", 0.) + .03 * math.sin(ph * .7); ch.p["sh_b"] = ch.p.get("sh_b", 0.) - .03 * math.sin(ph * .7 + .5)
                if ch.p.get("hp_f", 0) < 1: ch.x += 2.5 * math.sin(ph * .4)

    def put_on_stand(self, ch, prop):
        """كرسي المصحف (رحلة) خلف الشخص، والكتاب مفتوح عليه باحترام."""
        if self.stand is None:            # خلف الشخص وبعيد عن الطعام
            x = ch.x - ch.facing * .5 * 420 * ch.scale
            for fx, pp in self.floor:
                if pp.kind == "meal" and abs(fx - x) < 260: x = fx + (260 if x >= fx else -260)
            self.stand = (max(80, min(W - 80, x)), prop)

    def draw_stand(self, c):
        if not self.stand: return
        x, _ = self.stand; y = GROUND - 6; w = 34
        wood = P(col(122, 82, 48), Style=skia.Paint.kStroke_Style, StrokeWidth=9, StrokeCap=skia.Paint.kRound_Cap)
        c.drawLine(x - w, y, x + w, y - 62, wood); c.drawLine(x + w, y, x - w, y - 62, wood)
        bk = skia.Path(); bk.moveTo(x - w * 1.5, y - 66); bk.lineTo(x, y - 56); bk.lineTo(x + w * 1.5, y - 66); bk.lineTo(x + w * 1.5, y - 76); bk.lineTo(x, y - 66); bk.lineTo(x - w * 1.5, y - 76); bk.close()
        c.drawPath(bk, P(col(30, 90, 70))); c.drawLine(x, y - 56, x, y - 66, P(GOLD, Style=skia.Paint.kStroke_Style, StrokeWidth=3))

    def put_on_floor(self, ch, prop, tgt=None, quiet=False):
        """على الأرض قدّام الشخص المقصود (جهة وجهه)، لا فوقه؛ وما يكونش زوج من نفس الشيء."""
        x = tgt.x + tgt.facing * .06 * 420 * tgt.scale if tgt else ch.x + ch.facing * .2 * 420 * ch.scale
        if prop.kind == "book": return self.put_on_stand(ch, prop)        # الكتاب ما يتحطش في الأرض
        if not any(pp.kind == prop.kind for _, pp in self.floor): self.floor.append((x, prop))

    def focus(self, t, ids=None):
        if ids is None:
            act = [b for b in self.beats if b.t0 <= t <= b.t1]
            ids = {b.actor for b in act} | {b.target for b in act if b.target in self.cast}
        chs = [self.cast[i] for i in ids if i in self.cast] or list(self.cast.values())
        if not chs: return W / 2, GROUND - 300, [W / 2 - 200, W / 2 + 200], 1.
        xs = [c.x for c in chs]
        return sum(xs) / len(xs), GROUND - 260, [min(xs), max(xs)], max(c.R["h"] for c in chs)

    # ── الرسم ──
    def background(self, c, t):
        if self.place == "home": return self.place_home(c, t)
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
        """داخل دار جزائرية: حائط بزليج، نافذة مقوسة يدخل منها الضوء، جلسة، زربية، تلفاز، باب، فانوس."""
        WB = GROUND - 300                                         # قاعدة الحائط
        c.drawRect(skia.Rect(-900, -900, W + 900, WB), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, -200), (0, WB)], [col(16, 78, 64), col(24, 98, 80)])))
        for gx in range(-400, W + 400, 120):                      # نقش خفيف على الحائط
            for gy in range(-200, WB - 120, 120):
                c.drawCircle(gx + (60 if (gy // 120) % 2 else 0), gy, 24, P(0xFFFFFFFF, .03, Style=skia.Paint.kStroke_Style, StrokeWidth=2))
        # الأرض بعمق: بلاط يضيق نحو الحائط
        c.drawRect(skia.Rect(-900, WB, W + 900, H + 600), P(col(176, 140, 98)))
        for k in range(-14, 16):
            x0 = W / 2 + k * 90; x1 = W / 2 + k * 190
            c.drawLine(x0, WB, x1, H + 300, P(col(150, 116, 78), .55, Style=skia.Paint.kStroke_Style, StrokeWidth=3))
        yy = WB
        for k in range(9):
            yy += 26 + k * 18; c.drawLine(-900, yy, W + 900, yy, P(col(150, 116, 78), .5, Style=skia.Paint.kStroke_Style, StrokeWidth=3))
        c.drawRect(skia.Rect(-900, WB, W + 900, WB + 40), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, WB), (0, WB + 40)], [0x55000000, 0x00000000])))
        # زليج أسفل الحائط
        c.drawRect(skia.Rect(-900, WB - 110, W + 900, WB), P(CREAM))
        for k in range(-20, 40):
            x = k * 50; cc = [col(20, 110, 90), GOLD, col(150, 60, 50)][k % 3]
            d = skia.Path(); d.moveTo(x, WB - 95); d.lineTo(x + 20, WB - 55); d.lineTo(x, WB - 15); d.lineTo(x - 20, WB - 55); d.close(); c.drawPath(d, P(cc, .9))
        c.drawRect(skia.Rect(-900, WB - 118, W + 900, WB - 108), P(GOLD))
        # النافذة المقوسة والسماء
        wx, wt, ww = W * .6, WB - 760, 250
        sky = {"day": (col(150, 205, 220), col(225, 240, 230)), "evening": (col(240, 150, 80), col(250, 210, 140)), "night": (col(10, 20, 50), col(30, 50, 90))}[self.time]
        win = skia.Path(); win.addRect(skia.Rect(wx - ww / 2, wt + ww / 2, wx + ww / 2, WB - 260)); win.addOval(skia.Rect(wx - ww / 2, wt, wx + ww / 2, wt + ww))
        c.drawPath(win, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(0, wt), (0, WB - 260)], list(sky))))
        if self.time == "night": c.drawCircle(wx + 50, wt + 120, 28, P(CREAM))
        fr = P(col(110, 76, 44), Style=skia.Paint.kStroke_Style, StrokeWidth=14); c.drawPath(win, fr)
        c.drawLine(wx, wt + 10, wx, WB - 260, fr); c.drawLine(wx - ww / 2, wt + ww * .9, wx + ww / 2, wt + ww * .9, fr)
        if self.time != "night":                                    # شعاع الضوء على الأرض
            beam = skia.Path(); beam.moveTo(wx - ww / 2, wt + ww / 2); beam.lineTo(wx + ww / 2, wt + ww / 2)
            beam.lineTo(wx + ww * 1.9, GROUND + 200); beam.lineTo(wx - ww * .2, GROUND + 200); beam.close()
            c.drawPath(beam, blur(col(255, 236, 180) if self.time == "day" else col(255, 180, 100), 30, .16))
        # الجلسة (صالون تقليدي) تحت النافذة
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(W * .24, WB - 190, W * .8, WB + 30), 26, 26), P(col(120, 40, 44)))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(W * .24, WB - 60, W * .8, WB + 30), 20, 20), P(col(150, 56, 56)))
        c.drawRect(skia.Rect(W * .24, WB - 66, W * .8, WB - 58), P(GOLD))
        for k in range(4):
            px_ = W * .3 + k * 135; c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(px_ - 50, WB - 170, px_ + 50, WB - 80), 22, 22), P([CREAM, GOLD_L][k % 2], .95))
        # التلفاز على خزانة
        tx = W * .1
        c.drawRect(skia.Rect(tx - 150, WB - 140, tx + 150, WB + 20), P(col(96, 64, 38)))
        c.drawRect(skia.Rect(tx - 135, WB - 380, tx + 135, WB - 170), P(col(20, 22, 26)))
        on = self.tv_on
        scr = col(120, 180, 230) if on else col(40, 46, 52)
        c.drawRect(skia.Rect(tx - 122, WB - 368, tx + 122, WB - 182), P(scr, .55 + .45 * on * (.8 + .2 * math.sin(t * 11))))
        if on: c.drawCircle(tx, WB - 270, 360, blur(col(140, 200, 255), 120, .22 + .06 * math.sin(t * 7)))
        # الباب
        dx = W * .9
        c.drawRect(skia.Rect(dx - 90, WB - 520, dx + 90, WB + 10), P(col(84, 54, 32)))
        c.drawArc(skia.Rect(dx - 90, WB - 610, dx + 90, WB - 430), 180, 180, True, P(col(84, 54, 32)))
        c.drawCircle(dx - 55, WB - 250, 9, P(GOLD))
        # الزربية
        rug = skia.Path(); rug.moveTo(W * .12, GROUND - 120); rug.lineTo(W * .88, GROUND - 120); rug.lineTo(W * 1.0, GROUND + 90); rug.lineTo(W * .0, GROUND + 90); rug.close()
        c.drawPath(rug, P(col(132, 42, 46))); inner = skia.Path(); inner.moveTo(W * .17, GROUND - 100); inner.lineTo(W * .83, GROUND - 100); inner.lineTo(W * .93, GROUND + 70); inner.lineTo(W * .07, GROUND + 70); inner.close()
        c.drawPath(inner, P(GOLD, .8, Style=skia.Paint.kStroke_Style, StrokeWidth=8))
        for k in range(5):
            x = W * .25 + k * W * .125; d = skia.Path(); d.moveTo(x, GROUND - 70); d.lineTo(x + 30, GROUND - 15); d.lineTo(x, GROUND + 40); d.lineTo(x - 30, GROUND - 15); d.close(); c.drawPath(d, P(CREAM, .5))
        # فانوس معلق
        lx = W * .3
        c.drawLine(lx, -900, lx, WB - 900, P(col(60, 44, 30), Style=skia.Paint.kStroke_Style, StrokeWidth=4))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(lx - 34, WB - 900, lx + 34, WB - 810), 10, 10), P(GOLD))
        if self.lit():
            c.drawCircle(lx, WB - 850, 260, blur(col(255, 210, 130), 110, .35)); c.drawCircle(lx, WB - 855, 16, P(col(255, 240, 200)))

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

    def camera(self, t, shot):
        """اللقطة: wide (الغرفة كاملة)، medium (الأشخاص بالطول يملؤون الصورة)، close (الصدر والرأس)."""
        kind = (shot or {}).get("kind", self.shot); ids = (shot or {}).get("ids")
        t0, t1 = (shot or {}).get("t0", self.t0), (shot or {}).get("t1", self.t1)
        fx, _, (xa, xb), hmax = self.focus(t, ids)
        prog = inout((t - t0) / max(.5, t1 - t0))
        if kind == "close" and ids and len([i for i in ids if i in self.cast]) > 1:     # قريبة لزوج: الاثنان يملآن الصورة
            sel = [self.cast[i] for i in ids if i in self.cast]
            for q in sel: q.solve(GROUND)
            xa, xb = min(q.x for q in sel), max(q.x for q in sel); fx = (xa + xb) / 2
            top = min(q.j["head"][1] for q in sel); fy = (top + GROUND) / 2
            z = max(1.3, min(2.6, W * .8 / ((xb - xa) + 380))) * (1 + .05 * prog); sy = 760
        elif kind == "close":
            ch = self.cast.get(next(iter(ids), None)) if ids else None
            ch = ch or min(self.cast.values(), key=lambda q: abs(q.x - fx)) if self.cast else None
            if ch:
                ch.solve(GROUND); j = ch.j; sitting = ch.p.get("hp_f", 0) > 1.2
                fx = (j["head"][0] * .6 + j["hip"][0] * .4); fy = (j["head"][1] * .55 + j["hip"][1] * .45)
                z = min(2.7, 1.55 / max(.6, ch.R["h"]) * (1.15 if sitting else 1.)) * (1 + .05 * prog); sy = 700
            else: fy, z, sy = GROUND, 2., 1255
        elif kind == "wide":
            fx, fy, z, sy = W / 2 + (fx - W / 2) * .4, GROUND, 1.2 * (1 + .03 * prog), 1255
        else:
            if ids is not None and len(self.cast) <= 3:          # المتوسطة تبين كل من في المشهد
                xs = [q.x for q in self.cast.values()]; xa, xb = min(xs), max(xs); fx = (xa + xb) / 2
            span = (xb - xa) + 420 * .7
            z = max(1.55, min(2.1, W * .9 / span)) * (1 + .04 * prog); fy = GROUND; sy = 1255
        fx += 14 * math.sin(t * .35 + self.t0)            # انجراف خفيف حتى لا تتجمد الصورة
        fx = max(W / (2 * z) - 40, min(W - W / (2 * z) + 40, fx))
        return fx, fy, z, sy

    @staticmethod
    def _apply(c, fx, fy, z, sy, d=1.):
        zz = 1 + (z - 1) * d; xx = W / 2 + (fx - W / 2) * d
        c.translate(W / 2, sy); c.scale(zz, zz); c.translate(-xx, -fy)

    def draw(self, c, t, cam=True, show_diamond=True, shot=None):
        self.update(t)
        fx, fy, z, sy = self.camera(t, shot) if cam else (W / 2, GROUND, 1., GROUND)
        c.save(); self._apply(c, fx, fy, z, sy, .82); self.background(c, t); c.restore()     # الخلفية تتحرك أبطأ: عمق
        c.save(); self._apply(c, fx, fy, z, sy)
        self.draw_stand(c)
        for ch in sorted(self.cast.values(), key=lambda q: (q._hugging, q._busy, q.scale)):   # من يفعل الآن في الأمام
            ch.draw(c, GROUND)
        self.floor_props(c)
        for ch in self.cast.values(): draw_heart(c, ch)
        self.foreground(c, t)
        if show_diamond: self.diamond(c, t)
        c.restore()
        if z < 2.: c.save(); self._apply(c, fx, fy, z, sy, 1.22); self.front_layer(c, t); c.restore()     # أشياء قريبة من الكاميرا
        self.light(c, t)

    def floor_props(self, c):
        for x, pr in self.floor: pr.draw(c, x, GROUND + 48, 300)     # على الأرض قدّام الشخص، أقرب للكاميرا: لا يختبئ تحت الركب

    def front_layer(self, c, t):
        if self.place != "home": return
        x, y = W + 40, GROUND + 140                       # نبتة في أصيص قرب الكاميرا
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - 70, y - 120, x + 70, y + 40), 16, 16), P(col(150, 96, 56)))
        for k in range(7):
            a = math.radians(-150 + k * 22 + 4 * math.sin(t + k)); L = 190 + 40 * (k % 2)
            lf = skia.Path(); lf.moveTo(x, y - 110); lf.quadTo(x + L * .6 * math.cos(a) - 30, y - 110 + L * .6 * math.sin(a) - 40, x + L * math.cos(a), y - 110 + L * math.sin(a))
            c.drawPath(lf, P(col(30, 110, 70) if k % 2 else col(22, 84, 56), Style=skia.Paint.kStroke_Style, StrokeWidth=26, StrokeCap=skia.Paint.kRound_Cap))

    def light(self, c, t):
        """ضوء ولون حسب الوقت، وتظليل الأطراف حتى تتجه العين للوسط."""
        tint = {"day": (col(255, 236, 190), .05), "evening": (col(255, 150, 70), .12), "night": (col(30, 50, 110), .2)}.get(self.time)
        c.drawRect(skia.Rect(0, 0, W, GROUND + 70), P(tint[0], tint[1] * (1 - self.warm)))
        if self.warm > 0:      # لحظة الأثر: ضوء دافئ ذهبي
            c.drawRect(skia.Rect(0, 0, W, GROUND + 70), skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, 760), 900, [col(255, 214, 140), col(255, 170, 80)], [0., 1.]), Alphaf=.16 * self.warm))
        vg = skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, 700), 900, [0x00000000, 0x66000000 if self.warm < .5 else 0x33000000], [0.55, 1.0]))
        c.drawRect(skia.Rect(0, 0, W, GROUND + 70), vg)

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

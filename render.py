"""فيديو فائدة 9:16 بجودة إنتاج عالية (v3) لدروس المسجد العامة — دُعاة إلى الخير.

قواعد سامي: صوت الشيخ وحده، دخول مباشر في الموضوع، شخصيات بلا وجوه تتحرك، معلومات الدرس في شريط صغير تحت،
والمعيّن المسطح للانتقال فقط. هذا المستودع فيه كود الرسم فقط: لا بيانات طلبة، ولا مفاتيح، ولا كود الموقع.

العمق: طبقات (بعيدة، وسط، قريبة) تتحرك بسرعات مختلفة مع الكاميرا. الإضاءة: مصباح دافئ، أشعة من النافذة، ظلال ناعمة،
حواف ذهبية على الشخصيات، تعتيم الأطراف وحبيبات خفيفة. الكلمات: تصعد كلمة بكلمة، والكلمات المفتاحية تنزل بقوة مع بريق.
الصوت: صوت الشيخ كما هو، وتحته مؤثرات خفيفة جدًا تنخفض وحدها حين يتكلم، بلا موسيقى.

python3 render.py story.json out_dir
"""
import json, math, os, random, subprocess, sys, time, wave
import numpy as np, skia, uharfbuzz as hb, qrcode

story = json.load(open(sys.argv[1])); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
# محرّك التنويع (سامي 21 ديسمبر): كل فيديو بتركيبة مختلفة عن اللي قبلو. style.py يختارها ويكتبها في القصة.
STYLE = {"hook": "slam", "caption": "pill", "trans": "diamond", "palette": "emerald", "backdrop": "scenes", "ending": "payoff", "camera": "drift", **story.get("style", {})}
FIX = story.get("fix", {})          # إصلاحات مكتب المراجعة إن رجع الفيديو
PERSONS = [0]
W, H, FPS = 1080, 1920, 60
HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.environ.get("DOAT_FONTS", os.path.join(HERE, "fonts"))
GOLD = 0xFFB7862B; GOLD_L = 0xFFF3D58A; GOLD_D = 0xFF8A5A14; EMER = 0xFF073E2E; WHITE = 0xFFFFFFFF; DARK = 0xFF052A20
SKIN = 0xFFE3C3A0; SKIN_D = 0xFFC9A27C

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
AMIRI = Face(f"{FD}/amiri-arabic-700-normal.ttf")
PLEX = Face(f"{FD}/ibm-plex-sans-arabic-arabic-700-normal.ttf")
PLEX6 = Face(f"{FD}/ibm-plex-sans-arabic-arabic-600-normal.ttf")
LATIN = Face(f"{FD}/ibm-plex-sans-arabic-latin-600-normal.ttf")

def cl(t): return max(0., min(1., t))
def ease(t): t = cl(t); return 1 - (1 - t) ** 3
def ease5(t): t = cl(t); return 1 - (1 - t) ** 5
def inout(t): t = cl(t); return t * t * t * (t * (t * 6 - 15) + 10)
def back(t, c=1.7): t = cl(t); return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
def lerp(a, b, t): return a + (b - a) * t
def paint(color, alpha=1.0, **kw):
    p = skia.Paint(AntiAlias=True, Color=color, **kw); p.setAlphaf(cl(alpha) * ((color >> 24) & 255) / 255); return p
def stroke(color, w, alpha=1.0): return paint(color, alpha, Style=skia.Paint.kStroke_Style, StrokeWidth=w, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)
def blurp(color, sigma, alpha):
    p = skia.Paint(AntiAlias=True, Color=color, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma)); p.setAlphaf(cl(alpha)); return p
def glow(c, x, y, r, color, a): c.drawCircle(x, y, r, blurp(color, r * .45, a))
def radial(c, x, y, r, inner, a=1.):
    p = skia.Paint(Shader=skia.GradientShader.MakeRadial((x, y), r, [inner, inner & 0x00FFFFFF], [0, 1])); p.setAlphaf(cl(a)); c.drawCircle(x, y, r, p)
def surf_img(w, h, draw):
    s = skia.Surface(int(w), int(h)); cc = s.getCanvas(); cc.clear(0x00000000); draw(cc); return s.makeImageSnapshot()
def text_c(c, face, text, size, cx, y, color, alpha=1., scale=1., shadow=True, rot=0.):
    if alpha <= .003: return 0
    b, w = face.blob(text, size)
    c.save(); c.translate(cx, y); c.rotate(rot); c.scale(scale, scale)
    if shadow: c.drawTextBlob(b, -w / 2, 6, blurp(0xFF000000, 10, .55 * alpha))
    c.drawTextBlob(b, -w / 2, 0, paint(color, alpha)); c.restore(); return w

# ═════════ الشخصيات (بلا وجوه) ═════════
PAL = {
    "man":   (0xFFFBF3E2, 0xFFD9C8A4, 0xFFB9A57E),
    "boy":   (0xFFF1E6CC, 0xFFD2C29E, 0xFFAF9D78),
    "woman": (0xFF6B4524, 0xFF4E3118, 0xFF372111),
    "sheikh": (0xFFFFFDF7, 0xFFE9E1CF, 0xFFC9BC9E),
    "student": (0xFFE6EEE9, 0xFFC4D3C9, 0xFF9DB2A4),
}
def person(c, x, y, h, kind, t, walk=0., arm_l=0., arm_r=0., tilt=0., hop=0., face=1, talk=0., lean=0.):
    PERSONS[0] += 1
    s = h / 400.
    ph = walk * math.pi * 2
    step = math.sin(ph) if walk else 0.
    bounce = (abs(math.sin(ph)) * 9 if walk else 0) + math.sin(t * 2.1 + x * .013) * 2.5 + talk * 7 + hop
    light, mid, dark = PAL[kind]
    c.save(); c.translate(x, y)
    # ظل ناعم على الأرض
    c.drawOval(skia.Rect.MakeLTRB(-110 * s, -14 * s, 110 * s, 16 * s), blurp(0xFF000000, 10 * s, .32))
    c.scale(s * face, s)
    for side, p in ((-1, step), (1, -step)):     # القدمان
        fx = side * 32 + p * 32; lift = max(0, p) * 16
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(fx - 26, -20 - lift, fx + 36, -lift), 12, 12), paint(0xFF2F2216))
    c.translate(0, -bounce); c.rotate(lean + (math.sin(ph) * 2 if walk else 0))
    sway = math.sin(t * 1.7 + x * .02) * 3 + step * 9
    body = skia.Path(); body.moveTo(-58, -300); body.cubicTo(-92, -235, -102, -90, -90 + sway, -14); body.lineTo(90 + sway, -14)
    body.cubicTo(102, -90, 92, -235, 58, -300); body.close()
    c.drawPath(body, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(-100, -300), (100, -20)], [light, mid, dark], [0, .55, 1])))
    # طيات الثوب
    for fx, fy in ((-30, 0), (18, 0), (52, 0)):
        fp = skia.Path(); fp.moveTo(fx * .5, -250); fp.cubicTo(fx * .7, -170, fx + sway * .4, -90, fx + sway * .8, -18)
        c.drawPath(fp, stroke(dark, 3, .35))
    if kind != "woman":   # فتحة الصدر وأزرار ذهبية
        c.drawLine(0, -296, 0, -205, stroke(dark, 3, .45))
        for by in (-280, -258, -236): c.drawCircle(0, by, 3.5, paint(GOLD))
    # حافة ضوء دافئة من جهة المصباح
    c.save(); c.clipRect(skia.Rect.MakeLTRB(20, -320, 140, 0)); c.drawPath(body, stroke(GOLD_L, 5, .45)); c.restore()
    def arm(sx, ang, back_side):
        a = math.radians(ang + (math.sin(ph) * 24 * (1 if back_side else -1) if walk else 0))
        ex, ey = sx + math.sin(a) * 100, -285 + math.cos(a) * 100
        fa = a + math.radians(28 if ang > 40 else 12)
        hx, hy = ex + math.sin(fa) * 88, ey + math.cos(fa) * 88
        pth = skia.Path(); pth.moveTo(sx, -285); pth.lineTo(ex, ey); pth.lineTo(hx, hy)
        c.drawPath(pth, stroke(dark if back_side else mid, 32)); c.drawPath(pth, stroke(light if not back_side else mid, 24, .9))
        c.drawCircle(hx, hy, 16, paint(SKIN)); c.drawCircle(hx + 3, hy + 3, 16, paint(SKIN_D, .35))
        return hx, hy
    arm(-40, arm_l, True)
    hand = arm(40, arm_r, False)
    c.save(); c.translate(0, -348); c.rotate(tilt)
    if kind == "woman":
        c.drawCircle(0, 0, 62, paint(0xFF4A2F18)); c.drawCircle(5, 5, 38, paint(SKIN)); c.drawCircle(13, 10, 34, paint(SKIN_D, .25))
        cape = skia.Path(); cape.moveTo(-62, 0); cape.cubicTo(-78, 58, -72, 88, -64, 110); cape.lineTo(64, 110); cape.cubicTo(72, 88, 78, 58, 62, 0); cape.close()
        c.drawPath(cape, paint(0xFF4A2F18)); c.drawCircle(5, 3, 38, paint(SKIN)); c.drawCircle(13, 9, 33, paint(SKIN_D, .22))
        c.drawArc(skia.Rect.MakeLTRB(-62, -62, 62, 62), 200, 70, False, stroke(GOLD_L, 4, .35))
    else:
        c.drawCircle(0, 0, 50, paint(SKIN)); c.drawCircle(10, 8, 44, paint(SKIN_D, .22))
        if kind in ("man", "sheikh"):
            bd = skia.Path(); bd.moveTo(-36, 22); bd.cubicTo(-30, 60, 30, 60, 36, 22); bd.cubicTo(18, 36, -18, 36, -36, 22); bd.close()
            c.drawPath(bd, paint(0xFF3B2A1C if kind == "man" else 0xFFEDE8DC))
        if kind == "sheikh":   # عمامة
            c.drawOval(skia.Rect.MakeLTRB(-60, -72, 60, -8), paint(WHITE)); c.drawOval(skia.Rect.MakeLTRB(-52, -60, 52, -18), paint(0xFFEFE9DC))
            c.drawArc(skia.Rect.MakeLTRB(-60, -72, 60, -8), 200, 120, False, stroke(GOLD, 3, .6))
        else:
            cap = skia.Path(); cap.addArc(skia.Rect.MakeLTRB(-53, -55, 53, 16), 180, 180); cap.close()
            c.drawPath(cap, paint(WHITE)); c.drawLine(-50, -12, 50, -12, stroke(0xFFDCD2BE, 4))
        c.drawArc(skia.Rect.MakeLTRB(-50, -50, 50, 50), 300, 60, False, stroke(GOLD_L, 4, .4))
    c.restore(); c.restore()
    return x + hand[0] * s * face, y + (hand[1] - bounce) * s

# ═════════ الأشياء ═════════
def book(c, x, y, w, t, flip=0.):
    c.save(); c.translate(x, y)
    st = skia.Path(); st.moveTo(-w * .45, w * .32); st.lineTo(w * .45, -w * .02); st.moveTo(w * .45, w * .32); st.lineTo(-w * .45, -w * .02)
    c.drawPath(st, stroke(0xFF6E461B, w * .055)); c.drawPath(st, stroke(0xFF9A6A30, w * .025))
    for side in (-1, 1):
        pg = skia.Path(); pg.moveTo(0, 0); pg.cubicTo(side * w * .2, -w * .08, side * w * .35, -w * .06, side * w * .5, -w * .02)
        pg.lineTo(side * w * .5, -w * .32); pg.cubicTo(side * w * .35, -w * .36, side * w * .2, -w * .38, 0, -w * .3); pg.close()
        c.drawPath(pg, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(0, 0), (side * w * .5, 0)], [0xFFEFE3C8, 0xFFFFFAEE], [0, 1])))
        c.drawPath(pg, stroke(GOLD, 3, .8))
        for k in range(5):
            yy = -w * (.25 - k * .045); c.drawLine(side * w * .08, yy, side * w * .42, yy + w * .01, stroke(0xFF9C8360, 2.5, .6))
    if flip > 0:
        f = flip % 1; sx = math.cos(f * math.pi); lift = math.sin(f * math.pi) * w * .1
        pg = skia.Path(); pg.moveTo(0, 0); pg.lineTo(sx * w * .5, -w * .02 - lift); pg.lineTo(sx * w * .5, -w * .32 - lift); pg.lineTo(0, -w * .3); pg.close()
        c.drawPath(pg, paint(0xFFFFFBF0)); c.drawPath(pg, stroke(GOLD, 2, .6))
    radial(c, 0, -w * .2, w * .8, 0xFFF3D58A, .35 + .12 * math.sin(t * 4))
    c.restore()

def phone(c, x, y, t, a=1.):
    radial(c, x, y, 260, 0xFF7FD8FF, (.35 + .15 * math.sin(t * 7)) * a)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - 42, y - 76, 84, 152), 17, 17), paint(0xFF141C26, a))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - 35, y - 65, 70, 130), 10, 10),
                skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(x, y - 65), (x, y + 65)], [0xFFBFF0FF, 0xFF5CB8E8], [0, 1])))

ICOL = [0xFFE86A5C, 0xFF5CB8E8, 0xFFE8C65C, 0xFF8BE85C, 0xFFC45CE8, 0xFFE89A5C]
def app_icons(c, x, y, t, k, n=6):
    for i in range(n):
        d = ease((k - i * .08) * 2.5)
        if d <= 0: continue
        a = t * 1.5 + i * 2 * math.pi / n; r = (120 + 130 * d) + 18 * math.sin(t * 3 + i)
        ix, iy = x + r * math.cos(a), y + r * .62 * math.sin(a); depth = .75 + .25 * math.sin(a)
        c.save(); c.translate(ix, iy); c.rotate(math.sin(t * 4 + i) * 12); sc = back(d * 1.2) * depth; c.scale(sc, sc)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-34, -30, 68, 68), 17, 17), blurp(0xFF000000, 6, .3))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-34, -34, 68, 68), 17, 17), paint(ICOL[i % 6], .95))
        c.drawCircle(0, 0, 13, paint(WHITE, .9)); c.restore()

def table_food(c, x, y, w, t):
    c.save(); c.translate(x, y)
    c.drawOval(skia.Rect.MakeLTRB(-w * .55, w * .26, w * .55, w * .36), blurp(0xFF000000, 12, .35))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(-w / 2, -w * .08, w / 2, 0), 14, 14),
                skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(0, -w * .08), (0, 0)], [0xFFA8733A, 0xFF7A4E20], [0, 1])))
    for lx in (-.42, .36): c.drawRect(skia.Rect.MakeLTRB(w * lx, 0, w * (lx + .06), w * .32), paint(0xFF5E3C17))
    c.drawArc(skia.Rect.MakeLTRB(-w * .3, -w * .2, -w * .02, w * .04), 0, 180, True, paint(0xFFF7EDD8))
    for k in range(4): c.drawCircle(-w * .24 + k * .06 * w, -w * .1, w * .032, paint([0xFFD9A441, 0xFFC0702E, 0xFF9DBE5A, 0xFFD9A441][k]))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(w * .1, -w * .21, w * .2, -w * .08), 7, 7), paint(0xFFF7EDD8))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(w * .25, -w * .25, w * .34, -w * .08), 7, 7), paint(0xFFDDEFF0, .85))
    for k in range(3):
        p = (t * .7 + k * .33) % 1; sx = -w * .16 + k * w * .05
        sp = skia.Path(); sp.moveTo(sx, -w * .2); sp.cubicTo(sx - 22, -w * .2 - 40 * p - 20, sx + 22, -w * .2 - 70 * p - 30, sx, -w * .2 - 120 * p - 30)
        c.drawPath(sp, stroke(WHITE, 7, .45 * (1 - p)))
    c.restore()

def heart_shape(x, y, s):
    p = skia.Path(); p.moveTo(x, y + s * .35)
    p.cubicTo(x - s * .9, y - s * .2, x - s * .45, y - s * .85, x, y - s * .38)
    p.cubicTo(x + s * .45, y - s * .85, x + s * .9, y - s * .2, x, y + s * .35); p.close(); return p

def diamond2d(c, x, y, s, rot, a=1.):
    c.save(); c.translate(x, y); c.rotate(rot)
    p = skia.Path(); p.moveTo(0, -s); p.lineTo(s * .66, 0); p.lineTo(0, s); p.lineTo(-s * .66, 0); p.close()
    glow(c, 0, 0, s * 1.2, GOLD_L, .5 * a)
    c.drawPath(p, paint(GOLD, a))
    for pts, col, al in (([(0, -s), (s * .66, 0), (0, 0)], 0xFFF6DE97, 1), ([(0, s), (-s * .66, 0), (0, 0)], GOLD_D, .85), ([(0, -s), (-s * .66, 0), (0, 0)], 0xFFE2B455, 1)):
        q = skia.Path(); q.addPoly([skia.Point(*xy) for xy in pts], True); c.drawPath(q, paint(col, al * a))
    c.drawPath(p, stroke(0xFFFFF1C4, 2.5, .8 * a)); c.restore()

# ═════════ الخلفيات بطبقات (تُرسم مرة وتُحرّك) ═════════
SPAN = W + 360   # أعرض من الشاشة لتحرك الكاميرا
def build_room():
    def far(c):
        c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, H)], [0xFF0C523D, 0xFF07402F, 0xFF04281D], [0, .6, 1])))
        for gy in range(-40, 1300, 150):          # زخرفة الجدار
            for gx in range(-40, SPAN + 80, 150):
                p = skia.Path()
                for i in range(16):
                    a = math.pi / 8 * i; r = 46 if i % 2 == 0 else 29
                    (p.moveTo if i == 0 else p.lineTo)(gx + (75 if (gy // 150) % 2 else 0) + r * math.cos(a), gy + r * math.sin(a))
                p.close(); c.drawPath(p, stroke(GOLD, 2, .07))
        wx, wy = SPAN * .5, 330      # النافذة المقوسة
        arch = skia.Path(); arch.moveTo(wx - 175, wy + 400); arch.lineTo(wx - 175, wy + 120); arch.cubicTo(wx - 175, wy - 25, wx - 42, wy - 65, wx, wy - 115)
        arch.cubicTo(wx + 42, wy - 65, wx + 175, wy - 25, wx + 175, wy + 120); arch.lineTo(wx + 175, wy + 400); arch.close()
        c.drawPath(arch, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(0, wy - 115), (0, wy + 400)], [0xFF0B1E3A, 0xFF1C3E5E], [0, 1])))
        c.save(); c.clipPath(arch, doAntiAlias=True)
        moon = skia.Path(); moon.addCircle(wx + 60, wy + 60, 56); cut = skia.Path(); cut.addCircle(wx + 86, wy + 44, 49)
        glow(c, wx + 60, wy + 60, 120, GOLD_L, .25)
        c.drawPath(skia.Op(moon, cut, skia.PathOp.kDifference_PathOp), paint(0xFFF8E7B0))
        # مآذن بعيدة في النافذة
        for mx, mh in ((wx - 120, 160), (wx - 40, 110), (wx + 120, 140)):
            c.drawRect(skia.Rect.MakeLTRB(mx - 9, wy + 400 - mh, mx + 9, wy + 400), paint(0xFF07182C))
            c.drawCircle(mx, wy + 400 - mh - 10, 12, paint(0xFF07182C))
        c.restore()
        c.drawPath(arch, stroke(0xFF8A5A24, 22)); c.drawPath(arch, stroke(GOLD, 6, .95))
        c.drawRect(skia.Rect.MakeLTRB(wx - 200, wy + 400, wx + 200, wy + 422), paint(0xFF8A5A24))
        # رف كتب
        for sx in (SPAN * .14, SPAN * .80):
            c.drawRect(skia.Rect.MakeLTRB(sx - 130, 760, sx + 130, 776), paint(0xFF6E461B))
            random.seed(int(sx))
            bx = sx - 120
            while bx < sx + 110:
                bw = 16 + random.random() * 14; bh = 70 + random.random() * 45
                c.drawRect(skia.Rect.MakeLTRB(bx, 760 - bh, bx + bw, 760), paint(random.choice([0xFF7A2E2A, 0xFF1F4E3D, 0xFF2D3E66, 0xFF8A5A24, 0xFF5A3A62])))
                c.drawLine(bx + 3, 760 - bh + 10, bx + bw - 3, 760 - bh + 10, stroke(GOLD, 2, .7)); bx += bw + 3
        # المصباح المعلق
        lx = SPAN * .82
        c.drawLine(lx, 0, lx, 470, stroke(0xFF3A2A1C, 3))
        lamp = skia.Path(); lamp.moveTo(lx - 46, 470); lamp.lineTo(lx, 410); lamp.lineTo(lx + 46, 470); lamp.lineTo(lx, 560); lamp.close()
        c.drawPath(lamp, paint(GOLD)); c.drawPath(lamp, stroke(0xFFFFE9A8, 3, .8))
        # الأرض والسجادة
        c.drawRect(skia.Rect.MakeLTRB(0, 1270, SPAN, H), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 1270), (0, H)], [0xFF06301F, 0xFF031A11], [0, 1])))
        rug = skia.Path(); rug.moveTo(SPAN * .18, 1300); rug.lineTo(SPAN * .82, 1300); rug.lineTo(SPAN * .95, 1700); rug.lineTo(SPAN * .05, 1700); rug.close()
        c.drawPath(rug, paint(0xFF5A1E1E)); c.drawPath(rug, stroke(GOLD, 6, .8))
        inner = skia.Path(); inner.moveTo(SPAN * .23, 1325); inner.lineTo(SPAN * .77, 1325); inner.lineTo(SPAN * .88, 1675); inner.lineTo(SPAN * .12, 1675); inner.close()
        c.drawPath(inner, stroke(GOLD, 3, .5))
        for k in range(7):
            mx = SPAN * (.25 + k * .085); d = skia.Path(); d.moveTo(mx, 1440); d.lineTo(mx + 28, 1480); d.lineTo(mx, 1520); d.lineTo(mx - 28, 1480); d.close()
            c.drawPath(d, paint(GOLD, .45))
    def near(c):   # ستائر قريبة ضبابية في الحافتين
        for side in (0, 1):
            x0 = 0 if side == 0 else SPAN - 140
            p = skia.Path(); p.addRect(skia.Rect.MakeLTRB(x0, -50, x0 + 140, H + 50))
            c.drawPath(p, blurp(0xFF3A1414, 22, .85))
            for k in range(4): c.drawLine(x0 + 20 + k * 32, -50, x0 + 30 + k * 32, H + 50, blurp(0xFF5A2020, 8, .7))
    return surf_img(SPAN, H, far), surf_img(SPAN, H, near)
def build_outside():
    def far(c):
        c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, 1250)], [0xFF1A2F55, 0xFF7A4E5E, 0xFFE8A86A], [0, .6, 1])))
        glow(c, SPAN * .7, 930, 260, 0xFFFFD58A, .7); c.drawCircle(SPAN * .7, 930, 90, paint(0xFFFFE7B0))
        random.seed(5)
        x = 0
        while x < SPAN:   # مدينة بعيدة
            bw = 60 + random.random() * 90; bh = 90 + random.random() * 160
            c.drawRect(skia.Rect.MakeLTRB(x, 1180 - bh, x + bw, 1190), paint(0xFF3A2A44, .85)); x += bw + 6
        for mx in (SPAN * .32, SPAN * .58):
            c.drawRect(skia.Rect.MakeLTRB(mx - 12, 780, mx + 12, 1190), paint(0xFF2A1E36))
            dm = skia.Path(); dm.moveTo(mx - 90, 1000); dm.cubicTo(mx - 90, 880, mx + 90, 880, mx + 90, 1000); dm.close(); c.drawPath(dm, paint(0xFF2A1E36))
            c.drawCircle(mx, 765, 14, paint(GOLD_L, .9))
    def mid(c):
        for k in range(5):
            x0 = -200 + k * 420; hp = skia.Path(); hp.moveTo(x0, 1260); hp.cubicTo(x0 + 120, 1120, x0 + 300, 1120, x0 + 420, 1260); hp.close()
            c.drawPath(hp, paint(0xFF0F5A43))
        c.drawRect(skia.Rect.MakeLTRB(0, 1240, SPAN, H), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 1240), (0, H)], [0xFF0B4A37, 0xFF04281D], [0, 1])))
        path = skia.Path(); path.moveTo(SPAN * .3, 1240); path.lineTo(SPAN * .7, 1240); path.lineTo(SPAN, H); path.lineTo(0, H); path.close()
        c.drawPath(path, paint(0xFFC9A86A, .35))
    def near(c):
        random.seed(9)
        for k in range(60):
            gx = random.random() * SPAN; gh = 40 + random.random() * 90
            g = skia.Path(); g.moveTo(gx, H); g.quadTo(gx + 10, H - gh * .6, gx + 4 + random.random() * 20, H - gh)
            c.drawPath(g, blurp(0xFF0A3A2A, 4, .9))
    return surf_img(SPAN, H, far), surf_img(SPAN, H, mid), surf_img(SPAN, H, near)
ROOM = build_room(); OUTS = build_outside()
VIGN = surf_img(W, H, lambda c: c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeRadial((W / 2, H * .48), 1250, [0x00000000, 0x00000000, 0xAA000000], [0, .55, 1]))))
rng = np.random.default_rng(1)
GRAIN = []
for _ in range(6):
    n = (rng.random((H // 2, W // 2)) * 14).astype(np.uint8)   # مضروبة مسبقًا في الشفافية (14 من 255)
    a = np.dstack([n, n, n, np.full_like(n, 14)])
    GRAIN.append(skia.Image.fromarray(a, colorType=skia.ColorType.kRGBA_8888_ColorType))

def layer(c, img, cam, depth, y=0):
    c.drawImage(img, -(SPAN - W) / 2 - cam * depth, y)

def room(c, t, cam):
    far, _ = ROOM
    layer(c, far, cam, .35)
    # أشعة من النافذة
    wx = SPAN * .5 - (SPAN - W) / 2 - cam * .35
    c.save()
    for k in range(3):
        a = .05 + .025 * math.sin(t * .8 + k)
        bp = skia.Path(); bp.moveTo(wx - 140 + k * 90, 380); bp.lineTo(wx - 20 + k * 90, 380); bp.lineTo(wx + 260 + k * 160, 1500); bp.lineTo(wx + 40 + k * 160, 1500); bp.close()
        c.drawPath(bp, blurp(0xFFFFF1C4, 30, a))
    c.restore()
    lx = SPAN * .82 - (SPAN - W) / 2 - cam * .35
    radial(c, lx, 500, 520, 0xFFFFD58A, .32 + .03 * math.sin(t * 5))
def room_front(c, t, cam):
    layer(c, ROOM[1], cam, 1.25)
def outside(c, t, cam, scroll=0.):
    far, mid, _ = OUTS
    layer(c, far, cam + scroll * .15, .3)
    layer(c, mid, cam + scroll * .55, .6)
def outside_front(c, t, cam, scroll=0.):
    layer(c, OUTS[2], cam + scroll * 1.2, 1.25)

# ═════════ المشاهد ═════════
FL = 1300
SCENES = {}
def sc(name, kind="room"):
    def deco(f): SCENES[name] = (f, kind); return f
    return deco

@sc("kids")
def _(c, t, k, e):
    bx = lerp(W + 160, W * .52, ease5(k / 1.1)); walking = k < 1.1
    person(c, W * .2, FL, 540, "man", t, arm_r=lerp(0, 72, ease((k - .6) / .5)), arm_l=lerp(0, 48, ease((k - .6) / .5)), tilt=-6 * ease(k / .8), talk=e)
    person(c, W * .82, FL, 505, "woman", t, arm_r=60 + 26 * math.sin(t * 8) if k > .4 else 0, face=-1)
    person(c, bx, FL, 340, "boy", t, walk=t * 2.4 if walking else 0, arm_r=20, face=-1, hop=abs(math.sin(k * 7)) * 22 * ease((k - 1.1) / .2) * (1 - ease((k - 1.7) / .3)))
    return (bx, FL - 430)
@sc("world")
def _(c, t, k, e):
    person(c, lerp(W * .2, -220, ease((k - .3) / 1.6)), FL, 540, "man", t, walk=t * 1.8 if .3 < k < 1.9 else 0, face=-1)
    person(c, W * .5, FL, 340, "boy", t, arm_r=95, arm_l=80, tilt=12, lean=-3)
    phone(c, W * .5 + 72, FL - 236, t); app_icons(c, W * .5 + 40, FL - 340, t, k)
    return (W * .5 + 60, FL - 540)
@sc("care")
def _(c, t, k, e):
    fx = lerp(-220, W * .5 - 150, ease5(k / 1.2))
    person(c, W * .5 + 60, FL, 340, "boy", t, arm_r=lerp(95, 10, ease((k - 1) / .4)), tilt=lerp(12, -8, ease((k - 1) / .4)), face=-1)
    if k < 1.4: phone(c, W * .5 + 20, FL - 236 + 220 * ease((k - 1) / .4), t, 1 - ease((k - 1) / .4))
    person(c, fx, FL, 540, "man", t, walk=t * 2 if k < 1.2 else 0, arm_r=lerp(0, 62, ease((k - 1.1) / .4)), tilt=8 * ease((k - 1.2) / .4))
    return (W * .5, FL - 580)
@sc("walk", "out")
def _(c, t, k, e):
    person(c, W * .38, 1260, 540, "man", t, walk=t * 1.7, arm_r=35, talk=e)
    person(c, W * .6, 1260, 340, "boy", t, walk=t * 2.2, arm_l=30)
    return (W * .5, 1260 - 620)
@sc("study")
def _(c, t, k, e):
    person(c, W * .29, FL, 340, "boy", t, arm_r=70, arm_l=60, tilt=6 + 4 * math.sin(t * 3))
    book(c, W * .52, FL - 255, 250, t, flip=(k * .7) if k > .5 else 0)
    person(c, W * .77, FL, 540, "man", t, arm_r=lerp(0, 105, ease(k / .5)) + 8 * math.sin(t * 6), tilt=-10, face=-1, talk=e)
    return (W * .52, FL - 480)
@sc("ask")
def _(c, t, k, e):
    person(c, W * .3, FL, 540, "man", t, arm_r=70 + 20 * math.sin(t * 5), tilt=-12, talk=e)
    person(c, W * .68, FL, 340, "boy", t, arm_r=lerp(0, 150, ease((k - .6) / .3)), hop=abs(math.sin(k * 6)) * 14 * ease((k - .6) / .3), face=-1)
    for i in range(3):
        d = ease((k - i * .22) / .4)
        if d > 0: text_c(c, PLEX, "؟", 96 + 22 * i, W * .3 + 70 + i * 64, FL - 660 - 64 * i - 30 * d, GOLD_L, d, back(d), rot=-10 + 10 * i)
    return (W * .5, FL - 640)
@sc("alone")
def _(c, t, k, e):
    person(c, lerp(W * .32, -230, ease((k - .2) / 1.8)), FL, 540, "man", t, walk=t * 1.8 if .2 < k < 2 else 0, face=-1)
    person(c, lerp(W * .72, W + 230, ease((k - .4) / 1.8)), FL, 505, "woman", t, walk=t * 1.8 if .4 < k < 2.2 else 0)
    person(c, W * .5, FL, 340, "boy", t, tilt=lerp(0, 14, ease(k / 1.5)), arm_r=30, lean=lerp(0, 4, ease(k / 1.5)))
    c.drawPaint(paint(0xFF000000, .28 * ease(k / 2)))
    radial(c, W * .5, FL - 200, 300, 0xFFF3D58A, .15)
    return (W * .5, FL - 440)
@sc("food")
def _(c, t, k, e):
    table_food(c, W * .5, FL - 120, 470, t)
    person(c, W * .19, FL, 540, "man", t, arm_r=lerp(10, 82, ease(k / .5)) - 10 * math.sin(t * 5), talk=e)
    person(c, W * .83, FL, 505, "woman", t, arm_r=70, face=-1)
    person(c, W * .5, FL + 45, 310, "boy", t, arm_r=60 + 26 * math.sin(t * 7))
    return (W * .5, FL - 430)
@sc("heart")
def _(c, t, k, e):
    person(c, W * .38, FL, 540, "man", t, arm_r=lerp(0, 76, ease(k / .5)), tilt=10)
    person(c, W * .56, FL, 340, "boy", t, arm_l=20, tilt=-8, face=-1)
    d = back(k / .6); beat = .5 + .5 * math.sin(t * 9) * (.5 + e)
    hx, hy = W * .56, FL - 230 - 290 * ease(k / 1)
    hs = 70 + 160 * d + 18 * beat
    radial(c, hx, hy, hs * 2.4, 0xFFF3D58A, .45)
    c.drawPath(heart_shape(hx, hy, hs), blurp(GOLD_L, 30, .6))
    c.drawPath(heart_shape(hx, hy, hs), skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(hx, hy - hs), (hx, hy + hs * .4)], [0xFFF6DE97, GOLD, GOLD_D], [0, .5, 1])))
    c.drawPath(heart_shape(hx, hy, hs), stroke(0xFFFFF1C4, 5, .9))
    for i in range(10):
        a = i * math.pi / 5 + t * .8; r0 = hs * 1.0; r1 = r0 + 46 + 24 * beat
        c.drawLine(hx + r0 * math.cos(a), hy + r0 * math.sin(a) * .9, hx + r1 * math.cos(a), hy + r1 * math.sin(a) * .9, stroke(GOLD_L, 6, .7 * ease(k / .6)))
    return (hx, hy - hs)
@sc("road", "out")
def _(c, t, k, e):
    for i in range(16):
        yy = 520 + (i * 97) % 720; xx = W - ((t * 950 + i * 230) % (W + 420))
        c.drawLine(xx, yy, xx + 170, yy - 12, stroke(WHITE, 4, .22))
    person(c, W * .42, 1260, 540, "man", t, walk=t * 1.2, arm_r=45, tilt=-10, lean=-6)
    person(c, W * .62, 1260, 340, "boy", t, walk=t * 1.5, arm_l=55, tilt=-10, lean=-6)
    return (W * .72, 700)


def mosque_big(c, x, y, w, t, glow_a=.6):
    c.save(); c.translate(x, y)
    radial(c, 0, -w * .45, w * 1.1, 0xFFF3D58A, .25 * glow_a)
    body = paint(0xFFF4ECDC); shade = paint(0xFFD9CDB4)
    c.drawRect(skia.Rect.MakeLTRB(-w * .42, -w * .34, w * .42, 0), body)
    c.drawRect(skia.Rect.MakeLTRB(w * .08, -w * .34, w * .42, 0), shade)
    dome = skia.Path(); dome.moveTo(-w * .26, -w * .34); dome.cubicTo(-w * .26, -w * .74, w * .26, -w * .74, w * .26, -w * .34); dome.close()
    c.drawPath(dome, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(-w * .26, 0), (w * .26, 0)], [0xFF2E8A6A, 0xFF0F5A43], [0, 1])))
    c.drawPath(dome, stroke(GOLD, 4, .9)); c.drawLine(0, -w * .64, 0, -w * .74, stroke(GOLD, 5)); c.drawCircle(0, -w * .77, 9, paint(GOLD_L))
    for side in (-1, 1):
        mx = side * w * .52
        c.drawRect(skia.Rect.MakeLTRB(mx - w * .04, -w * .9, mx + w * .04, 0), body)
        c.drawRect(skia.Rect.MakeLTRB(mx - w * .055, -w * .62, mx + w * .055, -w * .58), paint(GOLD))
        cone = skia.Path(); cone.moveTo(mx - w * .045, -w * .9); cone.lineTo(mx, -w * 1.0); cone.lineTo(mx + w * .045, -w * .9); cone.close(); c.drawPath(cone, paint(0xFF0F5A43))
    for k in range(-2, 3):
        ax = k * w * .14; arch = skia.Path(); arch.moveTo(ax - w * .045, 0); arch.lineTo(ax - w * .045, -w * .14); arch.cubicTo(ax - w * .045, -w * .2, ax + w * .045, -w * .2, ax + w * .045, -w * .14); arch.lineTo(ax + w * .045, 0); arch.close()
        c.drawPath(arch, paint(0xFFF8D98A if k == 0 else 0xFF6E5A3A, .95 if k == 0 else .6))
    c.restore()

def night_bg(c, t, cam):
    c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, H)], [0xFF050B1E, 0xFF0C1F3E, 0xFF14385A], [0, .6, 1])))
    random.seed(21)
    for k in range(120):
        sx = (random.random() * SPAN - (SPAN - W) / 2 - cam * .2); sy = random.random() * 1300
        c.drawCircle(sx, sy, .8 + random.random() * 2.2, paint(WHITE, .3 + .5 * (.5 + .5 * math.sin(t * (1 + random.random() * 3) + k))))
    mx = W * .66 - cam * .25
    glow(c, mx, 520, 230, 0xFFF8E7B0, .35)
    moon = skia.Path(); moon.addCircle(mx, 520, 120); cut = skia.Path(); cut.addCircle(mx + 52, 488, 106)
    c.drawPath(skia.Op(moon, cut, skia.PathOp.kDifference_PathOp), paint(0xFFF8E7B0))

def bricks(c, x, y, cols, rows, k):
    for r in range(rows):
        for q in range(cols):
            idx = r * cols + q; d = ease((k * 9 - idx * .35))
            if d <= 0: continue
            bx = x + q * 74 + (37 if r % 2 else 0); by = y - r * 40 - (1 - d) * 60
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(bx, by - 36, 70, 36), 5, 5), paint(0xFFD9B98A, d))
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(bx, by - 36, 70, 36), 5, 5), stroke(0xFF9C7A4A, 2, .7 * d))

@sc("mosque_out", "out")
def _(c, t, k, e):
    mosque_big(c, W * .5, 1240, 560, t)
    if not NOPEOPLE:
        for i, (st, sz, kd, ex) in enumerate(((.0, 430, "man", .14), (.3, 280, "boy", .27), (.6, 410, "man", .86))):
            x = lerp(-150 if ex < .5 else W + 150, W * ex, ease((k - st) / 2.4)); walking = k < st + 2.4
            person(c, x, 1330 + i * 20, sz, kd, t, walk=t * 1.9 if walking else 0, arm_r=20 if walking else 55, face=1 if ex < .5 else -1, tilt=0 if walking else -10)
    return (W * .5, 1240 - 560 * .8)
@sc("build", "out")
def _(c, t, k, e):
    mosque_big(c, W * .72, 1230, 420, t, .3)
    bricks(c, W * .08, 1250, 5, 6, k)
    if not NOPEOPLE:
        hx, hy = person(c, lerp(W * .9, W * .62, ease(k / 1.2)), 1300, 520, "man", t, walk=t * 1.8 if k < 1.2 else 0, arm_r=150 + 10 * math.sin(t * 4), face=-1)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(hx - 35, hy - 40, 70, 36), 5, 5), paint(0xFFD9B98A))
        person(c, W * .2, 1310, 330, "boy", t, arm_r=90 + 20 * math.sin(t * 6), hop=abs(math.sin(t * 5)) * 6)
    return (W * .3, 1250 - 6 * 40 - 120)
@sc("circle")
def _(c, t, k, e):
    if not NOPEOPLE:
        person(c, W * .64, FL - 20, 560, "sheikh", t, arm_r=0, arm_l=0, talk=e, face=-1, tilt=-6)
    book(c, W * .38, FL - 230, 230, t, flip=(k * .5) if k > .8 else 0)
    if not NOPEOPLE:
        for i, (x, sz) in enumerate(((.1, 330), (.22, 290), (.86, 290), (.96, 330))):
            person(c, W * x, FL + 20, sz, "student", t + i, tilt=(-8 if x < .5 else 8) + 4 * math.sin(t * 2 + i), face=1 if x < .5 else -1,
                   hop=abs(math.sin((k - i * .15) * 5)) * 10 * ease((k - .3 - i * .1) / .3) * (1 - ease((k - 1.2) / .3)))
    return (W * .4, FL - 560)
@sc("book")
def _(c, t, k, e):
    radial(c, W * .5, FL - 420, 620, 0xFFF3D58A, .35 + .15 * e)
    for i in range(12):
        a = -math.pi / 2 + (i - 5.5) * .12 + math.sin(t * .6) * .03
        c.drawLine(W * .5, FL - 330, W * .5 + math.cos(a) * 900, FL - 330 + math.sin(a) * 900, stroke(GOLD_L, 8, .08 + .05 * math.sin(t * 2 + i)))
    c.save(); c.translate(W * .5, FL - 150); c.scale(1.6 + .04 * ease(k / 2), 1.6 + .04 * ease(k / 2)); book(c, 0, 0, 260, t, flip=k * .6); c.restore()
    return (W * .5, FL - 720)
@sc("sky", "night")
def _(c, t, k, e):
    for i in range(6):
        x = (i * 230 + t * 30) % (W + 300) - 150
        c.drawOval(skia.Rect.MakeXYWH(x, 900 + (i % 3) * 60, 260, 50), blurp(0xFF2A4A6A, 20, .35))
    mosque_big(c, W * .3, 1300, 420, t, .2)
    if not NOPEOPLE:
        person(c, W * .66, 1320, 480, "man", t, arm_r=120 + 8 * math.sin(t * 2), tilt=-14, face=-1)
        person(c, W * .8, 1330, 320, "boy", t, arm_r=130, tilt=-16, face=-1)
    return (W * .66, 560)
@sc("heart_only")
def _(c, t, k, e):
    d = back(k / .6); beat = .5 + .5 * math.sin(t * 9) * (.5 + e)
    hx, hy, hs = W * .5, FL - 520, 140 + 180 * d + 22 * beat
    radial(c, hx, hy, hs * 2.6, 0xFFF3D58A, .45)
    c.drawPath(heart_shape(hx, hy, hs), skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(hx, hy - hs), (hx, hy + hs * .4)], [0xFFF6DE97, GOLD, GOLD_D], [0, .5, 1])))
    c.drawPath(heart_shape(hx, hy, hs), stroke(0xFFFFF1C4, 5, .9))
    return (hx, hy - hs)
@sc("road_only", "out")
def _(c, t, k, e):
    mosque_big(c, W * .5, 1180, 360 + 120 * ease(k / 4), t)
    for i in range(16):
        yy = 520 + (i * 97) % 720; xx = W - ((t * 700 + i * 230) % (W + 420))
        c.drawLine(xx, yy, xx + 150, yy - 10, stroke(WHITE, 3, .18))
    return (W * .5, 760)

# خلفية الزخرفة (فكرة «بساطة الصورة» في المقاطع الناجحة): نجمة ثمانية تتكرر وتدور ببطء، محراب مضيء، وشيء واحد في الوسط.
def star8(cx, cy, r, inner=.62):
    p = skia.Path()
    for i in range(16):
        a_ = math.radians(i * 22.5 - 90); rr = r if i % 2 == 0 else r * inner
        (p.moveTo if i == 0 else p.lineTo)(cx + rr * math.cos(a_), cy + rr * math.sin(a_))
    p.close(); return p
def arch_path(x0, y0, x1, y1):
    p = skia.Path(); mx = (x0 + x1) / 2; top = y0 + (x1 - x0) * .55
    p.moveTo(x0, y1); p.lineTo(x0, top); p.cubicTo(x0, y0 + (x1 - x0) * .15, mx - (x1 - x0) * .12, y0 + 30, mx, y0)
    p.cubicTo(mx + (x1 - x0) * .12, y0 + 30, x1, y0 + (x1 - x0) * .15, x1, top); p.lineTo(x1, y1); p.close(); return p
def pattern_scene(c, name, t, k, e, cam):
    light = STYLE["palette"] == "dawn"                  # «الفجر» على الزخرفة: ورق فاتح بخطوط خضراء
    c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, H)], [0xFFF7EEDA, 0xFFEFE2C4, 0xFFD9C9A3] if light else [0xFF0D5944, 0xFF073E2E, 0xFF032119], [0, .55, 1])))
    LINE = EMER if light else GOLD_L
    step = 168 + (sum(map(ord, name)) % 3) * 26
    c.save(); c.translate(W / 2 + cam * .3, H * .45); c.rotate(t * 1.6 + (sum(map(ord, name)) % 7) * 6)
    for gx in range(-6, 7):
        for gy in range(-9, 10):
            x, y = gx * step, gy * step
            c.drawPath(star8(x, y, step * .46), stroke(LINE, 2.2, .16 if light else .14))
            c.drawPath(star8(x + step / 2, y + step / 2, step * .2, .5), stroke(GOLD, 1.6, .1))
    c.restore()
    for i in range(5):                                 # أشعة من فوق
        a0 = -18 + i * 9 + math.sin(t * .6 + i) * 2
        ray = skia.Path(); ray.moveTo(W / 2, -80)
        ray.lineTo(W / 2 + math.tan(math.radians(a0 - 2.5)) * 1600, 1500); ray.lineTo(W / 2 + math.tan(math.radians(a0 + 2.5)) * 1600, 1500); ray.close()
        c.drawPath(ray, blurp(GOLD_L, 30, .05 + .03 * math.sin(t + i)))
    ar = arch_path(190, 470, 890, 1420)
    c.drawPath(ar, paint(0xFFFFF8EA if light else 0xFF021912, .55 if light else .42)); c.drawPath(ar, blurp(GOLD_L, 18, .35)); c.drawPath(ar, stroke(GOLD if light else GOLD_L, 5, .85 if light else .75))
    c.drawPath(arch_path(222, 512, 858, 1420), stroke(GOLD, 2, .45))
    c.save(); c.clipPath(ar, skia.ClipOp.kIntersect, True)
    focus = (W / 2, 980)
    if name in ("mosque_out", "build", "care", "circle"): mosque_big(c, W / 2, 1300, 520, t)
    elif name in ("book", "study", "ask", "food", "kids", "world"): book(c, W / 2, 1120, 330, t, flip=(k * .6) if k > .6 else 0)
    elif name in ("heart", "heart_only"):
        hp = heart_shape(W / 2, 1000, 300 * (1 + .04 * math.sin(t * 3)))
        c.drawPath(hp, blurp(GOLD_L, 40, .5)); c.drawPath(hp, paint(GOLD, .9)); c.drawPath(hp, stroke(0xFFFFF1C4, 4, .8))
    else:                                              # هلال ونجوم
        c.drawCircle(W / 2, 960, 190, blurp(GOLD_L, 60, .35))
        moon = skia.Path(); moon.addCircle(W / 2, 960, 170); cut = skia.Path(); cut.addCircle(W / 2 + 70, 930, 150)
        moon = skia.Op(moon, cut, skia.PathOp.kDifference_PathOp); c.drawPath(moon, paint(GOLD if light else 0xFFF6DE97))
        if light: c.drawPath(moon, stroke(GOLD_D, 4, .8))
        random.seed(5)
        for _ in range(26):
            x, y = 230 + random.random() * 620, 560 + random.random() * 760
            c.drawPath(star8(x, y, 6 + random.random() * 8, .4), paint(GOLD if light else GOLD_L, .5 + .5 * math.sin(t * 2 + x)))
    c.restore()
    return focus

def draw_scene(c, name, t, k, e, cam, scroll):
    if STYLE["backdrop"] == "pattern": return pattern_scene(c, name, t, k, e, cam)
    f, kind = SCENES.get(name, SCENES["kids"])
    if kind == "out": outside(c, t, cam, scroll)
    elif kind == "night": night_bg(c, t, cam)
    else: room(c, t, cam)
    c.save(); c.translate(-cam * .8, 0)
    focus = f(c, t, k, e)
    c.restore()
    if kind == "out": outside_front(c, t, cam, scroll)
    elif kind == "room": room_front(c, t, cam)
    return (focus[0] - cam * .8, focus[1])

# ═════════ البيانات ═════════
VOICE = story["voice"]; mn = story["main"]; LEAD = 150
NOPEOPLE = bool(story.get("noPeople"))   # كلام عن النبي ﷺ أو الصحابة: لا شخصيات أبدًا، مشاهد أشياء وأماكن فقط
MAIN_LEN = mn["toMs"] - mn["fromMs"]; VEND = LEAD + MAIN_LEN
END = VEND + (1700 if STYLE["ending"] == "payoff" else 650)
def wide(ms): return mn["fromMs"] + ms - LEAD
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", VOICE, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
a = np.frombuffer(pcm, np.float32); hop = 80
rms = np.sqrt(np.convolve(a * a, np.ones(hop) / hop, "same"))[::hop]; rms = np.clip(rms / (np.percentile(rms, 98) + 1e-6), 0, 1)
def env(ms): i = int(wide(ms) / 10); return float(rms[i]) if 0 <= i < len(rms) and LEAD <= ms <= LEAD + MAIN_LEN else 0.

CLEAN = lambda x: x.replace("…", "").replace(".", "").replace("«", "").replace("»", "").replace("!", "").replace(":", "").replace("?", "؟").replace('"', "")
words = []
for w in story["words"]:
    if mn["fromMs"] - 100 <= w["t"] <= mn["toMs"]:
        words.append({"w": CLEAN(w["w"]), "t": w["t"], "end": w["w"].endswith((".", "؟", "!"))})
chunks, cur = [], []
for i, w in enumerate(words):
    cur.append(i)
    if len(cur) >= 3 or w["end"] or w["w"].endswith(("،", "؟")) or i == len(words) - 1: chunks.append(cur); cur = []
scenes = sorted(story["scenes"], key=lambda s: s["fromMs"])
for s in scenes: s["at"] = max(0, LEAD + s["fromMs"] - mn["fromMs"])
keys = story.get("keywords", [])
for kw in keys: kw["at"] = LEAD + kw["fromMs"] - mn["fromMs"]

QR = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_M); QR.add_data(story["qr"]); QR.make(); QM = QR.get_matrix()
def _qr(c):
    c.clear(WHITE); n = len(QM); cell = 120 / n
    for yy, row in enumerate(QM):
        for xx, v in enumerate(row):
            if v: c.drawRect(skia.Rect.MakeXYWH(6 + xx * cell, 6 + yy * cell, cell + .5, cell + .5), paint(DARK))
QIMG = surf_img(132, 132, _qr)
def _strip(c):
    c.drawRect(skia.Rect.MakeLTRB(0, 0, W, 168), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, 168)], [0xE6052A20, 0xF2031A13], [0, 1])))
    c.drawLine(0, 1, W, 1, stroke(GOLD, 2.5, .85))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(36, 18, 136, 136), 14, 14), paint(WHITE))
    c.drawImageRect(QIMG, skia.Rect.MakeXYWH(38, 20, 132, 132))
    b, w = PLEX6.blob(story["strip1"], 34); c.drawTextBlob(b, W - 44 - w, 58, paint(WHITE, .95))
    b, w = PLEX6.blob(story["strip2"], 28); c.drawTextBlob(b, W - 44 - w, 98, paint(GOLD_L, .92))
    b, w = LATIN.blob(story["qr"].replace("https://", ""), 26); c.drawTextBlob(b, W - 44 - w, 138, paint(WHITE, .6))
    b, w = AMIRI.blob("دُعاة إلى الخير", 42); c.drawTextBlob(b, 336 - w / 2, 102, paint(GOLD_L))
STRIP = surf_img(W, 168, _strip)
random.seed(7); DUST = [(random.random() * W, random.random() * H, .4 + random.random(), random.random() * 6.28) for _ in range(46)]
SPARK = {}   # شرارات الكلمات المفتاحية

# ═════════ التنويع: الألوان، الافتتاح، الكتابة، الخاتمة ═════════
def grade(c):
    pal = STYLE["palette"]
    if pal == "night":
        c.drawPaint(skia.Paint(Color4f=skia.Color4f.FromColor(0xFF0B1B3C), Alphaf=.38, BlendMode=skia.BlendMode.kMultiply))
        c.drawPaint(skia.Paint(Color4f=skia.Color4f.FromColor(0xFF1E3A6A), Alphaf=.12, BlendMode=skia.BlendMode.kScreen))
    elif pal == "dawn" and STYLE["backdrop"] != "pattern":
        c.drawPaint(skia.Paint(Color4f=skia.Color4f.FromColor(0xFFF3C77A), Alphaf=.32, BlendMode=skia.BlendMode.kSoftLight))
        c.drawPaint(skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 0), (0, H * .5)], [0x40F6D28C, 0x00F6D28C])))
PILL = {"emerald": 0xFF031A13, "night": 0xFF071226, "dawn": 0xFF2A1A08}

BOXES = []      # مربعات الكتابة في كل إطار، لمكتب المراجعة
def box(kind, l, t_, r, b): BOXES.append((kind, l, t_, r, b))

def wrap(face, text, size, maxw):
    lines, cur = [], ""
    for wd in text.split():
        tr = (cur + " " + wd).strip()
        if cur and face.blob(tr, size)[1] > maxw: lines.append(cur); cur = wd
        else: cur = tr
    if cur: lines.append(cur)
    return lines

HOOKWORD = None
if STYLE["hook"] == "slam":                         # فكرة «الكتابة أولًا»: أقوى كلمة من كلام الشيخ تظهر قبل كل شيء
    cand = keys[0]["text"] if keys else next((w["w"] for w in words if len(w["w"]) >= 4), "")
    HOOKWORD = cand
TYPED = CLEAN(" ".join((story.get("benefit") or "").split()[:7])).rstrip("،")
def hook(c, ms):
    hk = STYLE["hook"]
    if hk == "slam" and HOOKWORD and ms < 1250:
        d = ms / 1000; inn = back(d / .25, 2.4); out = 1 - ease((d - .95) / .3)
        size = int(176 * FIX.get("textScale", 1)); b, w = AMIRI.blob(HOOKWORD, size)
        while w > W - 160: size = int(size * .9); b, w = AMIRI.blob(HOOKWORD, size)
        c.drawPaint(paint(0xFF000000, .35 * out))
        c.save(); c.translate(W / 2, 820); c.scale(inn, inn)
        c.drawTextBlob(b, -w / 2, 0, blurp(GOLD_L, 30, .6 * out))
        c.drawTextBlob(b, -w / 2, 0, paint(DARK, out, Style=skia.Paint.kStroke_Style, StrokeWidth=12, StrokeJoin=skia.Paint.kRound_Join))
        c.drawTextBlob(b, -w / 2, 0, paint(GOLD_L, out)); c.restore()
        box("hook", W / 2 - w / 2 * inn, 820 - size * .8 * inn, W / 2 + w / 2 * inn, 820 + size * .3 * inn)
    elif hk == "typewriter" and TYPED and ms < 2300:   # فكرة «ابدأ بالفكرة»: سطر الفائدة يُكتب حرفًا حرفًا
        d = ms / 1000; out = 1 - ease((d - 1.9) / .4)
        size = int(78 * FIX.get("textScale", 1)); lines = wrap(AMIRI, TYPED, size, W - 220)
        allw = TYPED.split(); shown = int(len(allw) * cl(d / 1.3) + .999)   # كلمة كلمة (الحرف وحده يكسر الوصل العربي)
        c.drawPaint(paint(0xFF000000, .45 * out))
        y = 760 - (len(lines) - 1) * size * .65; done = 0
        for ln in lines:
            lw = ln.split(); k_ = max(0, min(len(lw), shown - done)); done += len(lw)
            fw = AMIRI.blob(ln, size)[1]; x = W / 2 + fw / 2
            for j, wd in enumerate(lw[:k_]):
                b, w = AMIRI.blob(wd, size); age = d - (done - len(lw) + j) * 1.3 / max(1, len(allw))
                a2 = ease(age / .18) * out; x -= w
                c.drawTextBlob(b, x, y + 14 * (1 - ease(age / .18)), paint(0xFFFFF6E0, a2)); x -= AMIRI.blob(" ", size)[1] or size * .25
            box("hook", W / 2 - fw / 2, y - size * .8, W / 2 + fw / 2, y + size * .3); y += size * 1.3
    elif hk == "reveal" and ms < 1000:               # فكرة «الكشف المفاجئ»: يفتح المحراب على المشهد
        p = inout(ms / 1000); x0 = W / 2 - 60 - 900 * p; x1 = W / 2 + 60 + 900 * p
        ar = arch_path(x0, 900 - 300 - 1100 * p, x1, 1100 + 1200 * p)
        c.save(); c.clipPath(ar, skia.ClipOp.kDifference, True); c.drawPaint(paint(0xFF02140E)); c.restore()
        c.drawPath(ar, blurp(GOLD_L, 22, .7 * (1 - p))); c.drawPath(ar, stroke(GOLD_L, 6, 1 - p))

def captions(c, ms):
    tw = wide(ms); cj = -1
    for n_, ch in enumerate(chunks):
        if words[ch[0]]["t"] - 120 <= tw: cj = n_
    if not (cj >= 0 and tw <= words[chunks[cj][-1]]["t"] + 1500 and ms <= VEND + 200): return
    ch = chunks[cj]; st = STYLE["caption"]; sc_ = FIX.get("textScale", 1)
    ca = ease((tw - words[ch[0]]["t"] + 120) / 160)
    if st == "center":                                # فكرة «كلمة واحدة كبيرة»: الكلمة الحالية وحدها
        cur = None
        for i in ch:
            if words[i]["t"] <= tw: cur = i
        if cur is None: return
        wt = words[cur]["t"]; size = int(118 * sc_); b, w = PLEX.blob(words[cur]["w"], size)
        while w > W - 160: size = int(size * .9); b, w = PLEX.blob(words[cur]["w"], size)
        pop = 1 + .12 * (1 - ease5((tw - wt) / 220)); y = 1600
        c.save(); c.translate(W / 2, y); c.scale(pop, pop)
        c.drawTextBlob(b, -w / 2, 6, blurp(0xFF000000, 14, .7))
        c.drawTextBlob(b, -w / 2, 0, paint(DARK, 1, Style=skia.Paint.kStroke_Style, StrokeWidth=14, StrokeJoin=skia.Paint.kRound_Join))
        c.drawTextBlob(b, -w / 2, 0, paint(GOLD_L if (tw - wt) < 260 else WHITE)); c.restore()
        box("cap", W / 2 - w / 2 * pop, y - size * .8 * pop, W / 2 + w / 2 * pop, y + size * .3 * pop)
        return
    size = int((84 if st == "karaoke" else 76) * sc_); gap = int(36 * sc_)
    blobs = [PLEX.blob(words[i]["w"], size) for i in ch]
    total = sum(bw for _, bw in blobs) + gap * (len(ch) - 1)
    if total > W - 160:                       # سطر طويل: الخط يصغر قليلًا بدل أن تتلاصق الكلمات
        f_ = (W - 160) / total; size = int(size * f_); gap = int(gap * f_)
        blobs = [PLEX.blob(words[i]["w"], size) for i in ch]
        total = sum(bw for _, bw in blobs) + gap * (len(ch) - 1)
    x = W / 2 + total / 2; y = 1640
    if st == "pill":
        pad = skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(W / 2 - total / 2 - 36, y - 82, W / 2 + total / 2 + 36, y + 32), 28, 28)
        c.drawRRect(pad, blurp(0xFF000000, 16, .35 * ca))
        c.drawRRect(pad, paint(PILL[STYLE["palette"]], .62 * ca)); c.drawRRect(pad, stroke(GOLD, 1.5, .5 * ca))
        box("pill", W / 2 - total / 2 - 36, y - 82, W / 2 + total / 2 + 36, y + 32)
    for i, (bb, bw) in zip(ch, blobs):
        x -= bw; wt = words[i]["t"]; said = tw >= wt; nxtw = words[i + 1]["t"] if i + 1 < len(words) else 1e12
        cur_ = said and tw < nxtw
        al = (1 if said else .38) * ca
        rise = 18 * (1 - ease5((tw - wt) / 200)) if said else 0
        pop = 1 + .07 * (1 - ease5((tw - wt) / 200)) if said else 1
        c.save(); c.translate(x + bw / 2, y - rise); c.scale(pop, pop)
        if st == "karaoke":                          # فكرة «الكلمة الحالية مظللة»: شريط ذهبي خلف الكلمة
            if cur_: c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(-bw / 2 - 12, -size * .82, bw / 2 + 12, size * .3), 16, 16), paint(GOLD_L, al))
            c.drawTextBlob(bb, -bw / 2, 0, paint(DARK, al * (1 if cur_ else .9), Style=skia.Paint.kStroke_Style, StrokeWidth=0 if cur_ else 10, StrokeJoin=skia.Paint.kRound_Join))
            c.drawTextBlob(bb, -bw / 2, 0, paint(DARK if cur_ else WHITE, al))
        else:
            if cur_: c.drawTextBlob(bb, -bw / 2, 0, blurp(GOLD_L, 12, .55 * al))
            c.drawTextBlob(bb, -bw / 2, 0, paint(GOLD_L if cur_ else WHITE, al))
            if cur_: c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(-bw / 2, 14, -bw / 2 + bw * ease5((tw - wt) / 250), 20), 3, 3), paint(GOLD_L, al))
        c.restore()
        box("cap", x + bw / 2 - bw / 2 * pop, y - rise - size * .8 * pop, x + bw / 2 + bw / 2 * pop, y - rise + size * .3 * pop)
        x -= gap

PAYOFF = CLEAN(" ".join((story.get("benefit") or "").split()[:16])).rstrip("،")
def payoff(c, ms):                                    # فكرة «الخاتمة التي تُشارَك»: الفائدة مكتوبة على هدوء
    d = (ms - VEND - 150) / 1000; a_ = ease(d / .45)
    c.drawPaint(paint(0xFF021912, .72 * a_))
    diamond2d(c, W / 2, 560 - 30 * (1 - a_), 38, d * .6, a_)
    size = int(66 * FIX.get("textScale", 1)); lines = wrap(AMIRI, PAYOFF, size, W - 200)[:5]
    y = 760
    for ln in lines:
        b, w = AMIRI.blob(ln, size); c.drawTextBlob(b, W / 2 - w / 2, y + 20 * (1 - a_), paint(0xFFFFF6E0, a_))
        box("payoff", W / 2 - w / 2, y - size * .8, W / 2 + w / 2, y + size * .3); y += size * 1.45
    b, w = PLEX6.blob("دُعاة إلى الخير", 40); c.drawTextBlob(b, W / 2 - w / 2, y + 60, paint(GOLD_L, a_))

# ═════════ الإطار ═════════
SW = 560
def frame(c, ms):
    t = ms / 1000; e = env(ms)
    ci = 0
    for i, s in enumerate(scenes):
        if ms >= s["at"]: ci = i
    s = scenes[ci]; k = (ms - s["at"]) / 1000
    nxt = scenes[ci + 1]["at"] if ci + 1 < len(scenes) else END
    dur = max(.5, (nxt - s["at"]) / 1000)
    dirx = (-1) ** ci
    if STYLE["camera"] == "push":                     # دفع ثابت نحو الوسط
        cam = 0.; zoom = 1.0 + .12 * inout(k / dur) + .01 * e
    else:                                              # حركة كاميرا ناعمة طول المشهد
        cam = dirx * 70 * (inout(k / dur) - .5); zoom = 1.03 + .06 * inout(k / dur) + .01 * e
    scroll = k * 240
    c.save(); c.translate(W / 2, H * .56); c.scale(zoom, zoom); c.translate(-W / 2, -H * .56)
    focus = draw_scene(c, s["scene"], t, k, e, cam, scroll)
    c.restore()
    fx, fy = W / 2 + (focus[0] - W / 2) * zoom, H * .56 + (focus[1] - H * .56) * zoom
    if ci > 0 and ms - s["at"] < SW:                   # انتقال بالمعيّن المسطح
        p = (ms - s["at"]) / SW
        prev = scenes[ci - 1]; pk = (ms - prev["at"]) / 1000
        ms_ = 2700 * inout(p) + 1; tr = STYLE["trans"]
        if tr == "girih": clip = star8(fx, fy, ms_ * .9, .55)
        elif tr == "iris": clip = skia.Path(); clip.addCircle(fx, fy, ms_ * .8)
        elif tr == "sweep":                            # خط ضوء مائل يمسح الشاشة
            sx = -500 + (W + 1000) * inout(p); clip = skia.Path(); clip.addPoly([skia.Point(-600, -100), skia.Point(sx + 300, -100), skia.Point(sx - 300, H + 100), skia.Point(-600, H + 100)], True)
        elif tr == "push":
            clip = skia.Path(); clip.addRect(skia.Rect.MakeLTRB(W * (1 - inout(p)), -10, W + 10, H + 10))
        else: clip = skia.Path(); clip.moveTo(fx, fy - ms_); clip.lineTo(fx + ms_ * .66, fy); clip.lineTo(fx, fy + ms_); clip.lineTo(fx - ms_ * .66, fy); clip.close()
        c.save(); c.clipPath(clip, skia.ClipOp.kDifference, True)
        pdir = (-1) ** (ci - 1); pdur = max(.5, (s["at"] - prev["at"]) / 1000)
        c.save(); c.translate(W / 2, H * .56); c.scale(1.09 + .03 * p, 1.09 + .03 * p); c.translate(-W / 2, -H * .56)
        draw_scene(c, prev["scene"], t, pk, e, pdir * 70 * (inout(pk / pdur) - .5), pk * 240); c.restore()
        c.drawPaint(paint(0xFF000000, .25 * p))
        c.restore()
        gp_ = stroke(GOLD_L, 26 * (1 - p) + 4, .8 * (1 - p)); gp_.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 12)); c.drawPath(clip, gp_); c.drawPath(clip, stroke(0xFFFFF1C4, 8 * (1 - p) + 2, 1 - p))
        if STYLE["trans"] == "diamond": diamond2d(c, fx, fy, 64 * (1 - p) + 22, p * 5, 1 - p)
    if STYLE["ending"] == "loop" and ms > END - 560:   # الخاتمة ترجع للمشهد الأول (فكرة الحلقة: يعيد الفيديو بلا قطع)
        p = (ms - (END - 560)) / 560; r_ = 1500 * inout(p) + 1
        cp = skia.Path(); cp.addCircle(W / 2, H * .5, r_)
        c.save(); c.clipPath(cp, skia.ClipOp.kIntersect, True)
        draw_scene(c, scenes[0]["scene"], t, 0, 0, 0, 0); c.restore()
        c.drawPath(cp, stroke(GOLD_L, 10 * (1 - p) + 2, 1 - p))
    grade(c)
    for (dx, dy, sp, ph) in DUST:                      # غبار ذهبي في الضوء
        y = (dy - t * 38 * sp) % H; x = dx + math.sin(t + ph) * 22
        c.drawCircle(x, y, 2.3 * sp, paint(GOLD_L, .22 + .2 * math.sin(t * 2 + ph)))
    c.drawImage(VIGN, 0, 0)
    # الكلمات المفتاحية: تنزل بقوة مع بريق وشرارات
    for n_, kw in enumerate(keys):
        d = (ms - kw["at"]) / 1000; du = kw.get("dur", 1.6)
        if 0 <= d < du:
            inn = back(d / .26, 2.2); out = 1 - ease((d - du + .3) / .3)
            shake = math.sin(d * 70) * 6 * (1 - ease(d / .3))
            size = int(kw.get("size", 150) * FIX.get("textScale", 1)); y = kw.get("y", 560) + FIX.get("keyY", 0)
            b, w = AMIRI.blob(kw["text"], size)
            box("key", W / 2 - w / 2 * inn, y - size * .8 * inn, W / 2 + w / 2 * inn, y + size * .3 * inn)
            c.save(); c.translate(W / 2 + shake, y); c.rotate(kw.get("rot", -3)); c.scale(inn * (1 + .02 * math.sin(d * 10)), inn * (1 + .02 * math.sin(d * 10)))
            c.drawTextBlob(b, -w / 2, 10, blurp(0xFF000000, 18, .7 * out))
            c.drawTextBlob(b, -w / 2, 0, blurp(GOLD_L, 26, .55 * out))
            c.drawTextBlob(b, -w / 2, 0, paint(DARK, out, Style=skia.Paint.kStroke_Style, StrokeWidth=10, StrokeJoin=skia.Paint.kRound_Join))
            gp = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(0, -size * .8), (0, size * .15)], [0xFFFFF1C4, 0xFFF3D58A, GOLD], [0, .5, 1])); gp.setAlphaf(out)
            c.drawTextBlob(b, -w / 2, 0, gp)
            sweep = (d / .7) % 2.5                       # لمعة تمر على الكلمة
            if sweep < 1:
                c.save(); c.clipRect(skia.Rect.MakeLTRB(-w / 2, -size, w / 2, size * .3))
                sx = -w / 2 + sweep * w * 1.4 - w * .2
                lp = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(sx - 60, 0), (sx + 60, 0)], [0x00FFFFFF, 0xAAFFFFFF, 0x00FFFFFF])); lp.setAlphaf(out)
                c.drawTextBlob(b, -w / 2, 0, lp); c.restore()
            c.restore()
            random.seed(n_ * 31)
            for j in range(18):
                ang = random.random() * 6.28; sp = 300 + random.random() * 500; life = cl(d / .9)
                px, py = W / 2 + math.cos(ang) * sp * ease(life), y - size * .3 + math.sin(ang) * sp * .6 * ease(life) + 200 * life * life
                c.drawCircle(px, py, 5 * (1 - life) + 1, paint(GOLD_L, (1 - life) * out))
    hook(c, ms)
    captions(c, ms)
    if STYLE["ending"] == "payoff" and ms > VEND + 150: payoff(c, ms)
    c.drawImage(STRIP, 0, H - 168)
    c.drawImageRect(GRAIN[int(ms / 1000 * 24) % len(GRAIN)], skia.Rect.MakeWH(W, H))

# ═════════ الصوت: مؤثرات خفيفة جدًا تحت صوت الشيخ ═════════
SR = 48000
def sfx_track():
    n = int(END / 1000 * SR); out = np.zeros(n, np.float32); r = np.random.default_rng(3)
    def put(at_ms, sig):
        i = int(at_ms / 1000 * SR); j = min(n, i + len(sig))
        if i < n: out[i:j] += sig[: j - i]
    def whoosh(d=.5):
        m = int(d * SR); x = r.standard_normal(m).astype(np.float32)
        spec = np.fft.rfft(x); f = np.fft.rfftfreq(m, 1 / SR)
        y = np.zeros(m, np.float32); seg = 8
        for q in range(seg):     # مرشح يصعد مع الوقت
            lo, hi = q * m // seg, (q + 1) * m // seg; fc = 300 * (8 ** (q / seg))
            band = np.fft.irfft(spec * np.exp(-((f - fc) / (fc * .6)) ** 2), m).astype(np.float32)
            y[lo:hi] = band[lo:hi]
        envl = np.sin(np.linspace(0, np.pi, m)) ** 2
        return (y / (np.abs(y).max() + 1e-6) * envl * .35).astype(np.float32)
    def thump():
        m = int(.6 * SR); tt = np.arange(m) / SR
        return (np.sin(2 * np.pi * (70 - 30 * tt) * tt) * np.exp(-tt * 9) * .5 + np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt * 30) * .08).astype(np.float32)
    def shimmer():
        m = int(1.2 * SR); tt = np.arange(m) / SR
        s = sum(np.sin(2 * np.pi * f0 * tt) * np.exp(-tt * (3 + i)) for i, f0 in enumerate((1760, 2637, 3520)))
        return (s * .06 * np.minimum(1, tt * 40)).astype(np.float32)
    for sc_ in scenes[1:]: put(sc_["at"] - 120, whoosh())
    for kw in keys: put(kw["at"], thump()); put(kw["at"] + 30, shimmer())
    if STYLE["hook"] == "slam" and HOOKWORD: put(40, thump())
    if STYLE["ending"] == "payoff": put(VEND + 150, shimmer())
    path = f"{OUT}/sfx.wav"
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes())
    return path

# ═════════ فحص الكتابة (لمكتب المراجعة) ═════════
ISSUES = []
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 28, W - 28, 90, H - 168 - 6
def check_layout(ms):
    for k_, l, t_, r, b in BOXES:
        if l < SAFE_L or r > SAFE_R or t_ < SAFE_T or b > SAFE_B: ISSUES.append({"ms": int(ms), "kind": "offscreen", "what": k_})
    caps = [x for x in BOXES if x[0] == "cap"]
    for i in range(len(caps)):
        for j in range(i + 1, len(caps)):
            a_, b_ = caps[i], caps[j]
            if min(a_[3], b_[3]) - max(a_[1], b_[1]) > 3 and min(a_[4], b_[4]) - max(a_[2], b_[2]) > 3: ISSUES.append({"ms": int(ms), "kind": "words_touch"})
    for a_ in BOXES:
        if a_[0] not in ("key", "hook"): continue
        for b_ in BOXES:
            if b_[0] in ("cap", "pill") and min(a_[3], b_[3]) - max(a_[1], b_[1]) > 3 and min(a_[4], b_[4]) - max(a_[2], b_[2]) > 3: ISSUES.append({"ms": int(ms), "kind": "text_overlap"})

# ═════════ الإخراج ═════════
if os.environ.get("STILLS"):          # صور ثابتة للفحص فقط
    sf = skia.Surface(W, H)
    for ms in [float(x) for x in os.environ["STILLS"].split(",")]:
        sf.getCanvas().clear(0xFF000000); BOXES.clear(); frame(sf.getCanvas(), ms); check_layout(ms); sf.makeImageSnapshot().save(f"{OUT}/still_{int(ms)}.png", skia.kPNG)
    print(json.dumps({"issues": ISSUES[:10], "persons": PERSONS[0]}, ensure_ascii=False))
    sys.exit(0)
N = int(END / 1000 * FPS); t0 = time.time()
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-c:v", "libx264", "-preset", os.environ.get("X264_PRESET", "medium"), "-crf", os.environ.get("X264_CRF", "18"), "-maxrate", "4800k", "-bufsize", "9600k", "-pix_fmt", "yuv420p",
                        "-profile:v", "high", "-movflags", "+faststart", f"{OUT}/video_only.mp4"], stdin=subprocess.PIPE)
surf = skia.Surface(W, H); cv = surf.getCanvas()
cover_at = int(story.get("coverMs", 1500) / 1000 * FPS)
for f in range(N):
    ms = f * 1000 / FPS; cv.clear(0xFF000000); BOXES.clear(); frame(cv, ms)
    if f % 3 == 0: check_layout(ms)
    img = surf.makeImageSnapshot(); enc.stdin.write(img.tobytes())
    if f == cover_at: img.save(f"{OUT}/cover.jpg", skia.kJPEG, 92)
enc.stdin.close(); enc.wait(); t1 = time.time()
sfx = sfx_track()
ms_, me = mn["fromMs"] / 1000, mn["toMs"] / 1000
fc = (f"[1:a]atrim={ms_}:{me},asetpts=PTS-STARTPTS,afade=t=in:d=0.04,afade=t=out:st={me-ms_-0.25}:d=0.25,adelay={LEAD}|{LEAD},apad=whole_dur={END/1000},aresample=48000,asplit=2[v][vk];"
      f"[2:a]volume=0.55[fx];[fx][vk]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=350[fxd];"
      f"[v][fxd]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{OUT}/video_only.mp4", "-i", VOICE, "-i", sfx, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", f"{OUT}/video.mp4"], check=True)
for f in ("video_only.mp4", "sfx.wav"): os.remove(f"{OUT}/{f}")
json.dump({"issues": ISSUES[:30], "issueCount": len(ISSUES), "persons": PERSONS[0], "style": STYLE}, open(f"{OUT}/layout.json", "w"), ensure_ascii=False)
print(json.dumps({"frames": N, "seconds": round(END / 1000, 1), "render_s": round(t1 - t0, 1), "total_s": round(time.time() - t0, 1)}))

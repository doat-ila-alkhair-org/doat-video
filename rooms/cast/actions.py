"""مكتبة الأفعال: كل فعل دالة (الشخصية، u من 0 إلى 1، المشهد، المعطيات) تضع الوقفة والمكان والأدوات.
السيناريو لا يستعمل إلا ما هنا؛ المدقق يرفض أي فعل آخر."""
import math
from rig import Prop, lerp_pose, pose

def cl(t): return max(0., min(1., t))
def ease(t): t = cl(t); return 1 - (1 - t) ** 3
def inout(t): t = cl(t); return t * t * (3 - 2 * t)
def seg(u, a, b): return inout((u - a) / max(1e-6, b - a))
def antic(u, a=0., b=1.):
    """تحضير ثم تجاوز ثم استقرار (anticipation / follow-through): يرجع قليلًا للخلف، يندفع أبعد قليلًا من الهدف، ثم يستقر."""
    x = cl((u - a) / max(1e-6, b - a))
    if x < .2: return -.12 * math.sin(x / .2 * math.pi / 2)
    y = (x - .2) / .8
    return 1 - 1.12 * (1 - y) ** 3 + .1 * math.sin(y * math.pi) * (1 - y)

STAND = pose()
def breathe(t): return .02 * math.sin(t * 2.2)

def walk_pose(ph, speed=1.):
    s = math.sin(ph); c2 = math.cos(ph)
    return pose(hp_f=.42 * s, kn_f=.25 + .25 * max(0, -c2), hp_b=-.42 * s, kn_b=.25 + .25 * max(0, c2),
                sh_f=-.35 * s, sh_b=.35 * s, el_f=.25, el_b=.25, lift=.012 * abs(c2), lean=.05)

def face_to(ch, x): ch.facing = 1 if x >= ch.x else -1

def ik_arm(ch, tx, ty, back=False):
    """زاويتا الكتف والمرفق حتى تصل اليد لنقطة (حركة عكسية بسيطة بذراعين)."""
    from rig import L_UARM, L_FARM, REST_SH
    ch.solve(1240 if not hasattr(ch, "_g") else ch._g); j = ch.j; s = j["s"]; f = ch.facing
    sx, sy = j["neck"][0], j["neck"][1] + .02 * s
    dx, dy = (tx - sx) * f, ty - sy; d = max(1e-3, math.hypot(dx, dy)); a, b = L_UARM * s, L_FARM * s
    d = min(d, (a + b) * .98)
    base = math.atan2(dx, dy)                                     # 0 = نازل، موجب = للأمام
    cosA = (a * a + d * d - b * b) / (2 * a * d); A = math.acos(max(-1, min(1, cosA)))
    cosB = (a * a + b * b - d * d) / (2 * a * b); B = math.acos(max(-1, min(1, cosB)))
    ang = base - A if not back else base + A                      # المرفق للأسفل
    el = math.pi - B if not back else -(math.pi - B)
    return ang - REST_SH - j["lean"] * .3, el

def shelve_books(ch, sc):
    """قاعدة: يد فيها كتاب (قد يكون مصحفًا) لا تأكل ولا تحضن ولا تحطه على الأرض: الكتاب يروح لكرسي المصحف بجنبه."""
    for side in ("f", "b"):
        pp = ch.hold.get(side)
        if pp and pp.kind == "book": ch.hold.pop(side); sc.put_on_stand(ch, pp)

def seated(ch): return ch.p.get("hp_f", 0) > 1.4 or ch.base.get("hp_f", 0) > 1.4

def reach_x(ch, tgt, gap):
    """مكان الوقوف قرب الهدف من جهة الشخصية؛ الجالس تمتد ركبتاه للأمام فنبعد أكثر من جهة وجهه."""
    side = -1 if ch.x < tgt.x else 1
    if seated(tgt) and side == tgt.facing: gap += .3
    return tgt.x + side * gap * 420 * tgt.scale


class Beat:
    def __init__(self, actor, action, t0, t1, target=None, prop=None, x=None):
        self.actor, self.action, self.t0, self.t1, self.target, self.prop, self.x = actor, action, t0, t1, target, prop, x
        self.start = None


# كل فعل: (المدة المفضلة بالثواني، هل يحتاج هدفًا، هل يحتاج أداة، الدالة)
def a_idle(ch, u, sc, b, t):
    ch.p = pose(head=breathe(t), sh_f=.05, sh_b=-.05)

def a_walk_to(ch, u, sc, b, t):
    x0 = b.start["x"]; x1 = reach_x(ch, sc.cast[b.target], getattr(b, "gap", .32)) if b.target in sc.cast else sc.anchor(b.target, b.x)
    if b.target in sc.cast and abs(x1 - sc.cast[b.target].x) > abs(x0 - sc.cast[b.target].x): x1 = x0   # قريب أصلًا: لا يرجع للخلف
    e = inout(u); ch.x = x0 + (x1 - x0) * e; face_to(ch, x1 if abs(x1 - x0) > 2 else ch.x + ch.facing)
    ph = abs(x1 - x0) * e / (90 * ch.scale) * math.pi
    ch.p = lerp_pose(walk_pose(ph), STAND, seg(u, .88, 1.)) if abs(x1 - x0) > 4 else pose()
    if b.target in sc.cast and abs(x1 - x0) <= 4: face_to(ch, sc.cast[b.target].x)
    if u > .88 and abs(x1 - x0) > 4: ch.p["lean"] = ch.p.get("lean", 0) + .06 * math.sin((u - .88) / .12 * math.pi) # يتوقف ويتمايل قليلًا

SITP = dict(hp_f=1.62, kn_f=2.95, hp_b=1.55, kn_b=2.95, lean=.04)     # جلسة على الركبتين (جلوس الدرس)
def arms(p, **kw):
    q = dict(p); q.update(kw); return q

def a_give(ch, u, sc, b, t):
    tgt = sc.cast.get(b.target)
    if tgt: face_to(ch, tgt.x)
    if b.prop and u < .55 and "f" not in ch.hold: ch.hold["f"] = Prop(b.prop)
    ext = seg(u, 0, .35) * (1 - seg(u, .7, 1.)); low = tgt is not None and seated(tgt)
    ch.p = pose(sh_f=(.6 if low else 1.35) * ext, el_f=.25 * (1 - ext), lean=(.5 if low else .12) * ext, head=(.35 if low else .12) * ext)
    if tgt:
        tgt.facing = -ch.facing
        rx = seg(u, .2, .45) * (1 - seg(u, .8, 1.) * .6)
        tgt.p = arms(tgt.p, sh_f=1.3 * rx, el_f=.2 + .5 * seg(u, .7, 1.), head=.1 * rx)
        if u >= .55 and "f" in ch.hold: tgt.hold["f"] = ch.hold.pop("f")

def a_receive(ch, u, sc, b, t):
    rx = seg(u, 0, .4); ch.p = arms(ch.p, sh_f=1.2 * rx * (1 - .5 * seg(u, .6, 1.)), el_f=.3 + 1.0 * seg(u, .6, 1.))
    if b.prop and u > .4: ch.hold["f"] = ch.hold.get("f") or Prop(b.prop)

def a_carry(ch, u, sc, b, t):
    if b.prop: ch.hold["f"] = ch.hold.get("f") or Prop(b.prop)
    if b.target in sc.cast or b.x is not None: a_walk_to(ch, u, sc, b, t); ch.p.update(sh_f=.9, el_f=.9, sh_b=.8, el_b=.9)
    else: ch.p = pose(sh_f=.9, el_f=.9, sh_b=.8, el_b=.9, head=breathe(t))

def a_plant(ch, u, sc, b, t):
    k = seg(u, 0, .3) * (1 - seg(u, .9, 1.))
    ch.p = lerp_pose(STAND, pose(hp_f=1.45, kn_f=1.5, hp_b=-.15, kn_b=2.2, lean=.55, sh_f=.55, el_f=.35, head=.35), k)
    sc.plant_at(ch.x + ch.facing * 95 * ch.scale, level=.25 * seg(u, .35, .7))

def a_water(ch, u, sc, b, t):
    can = ch.hold.get("f") or Prop("can"); ch.hold["f"] = can
    can.tilt = ch.facing * .7 * seg(u, .15, .35) * (1 - seg(u, .85, 1.))
    ch.p = pose(sh_f=.75, el_f=.15, lean=.15, head=.3)
    hx, hy = ch.hands.get("f", (ch.x, 0))
    if .3 < u < .9: sc.drops(hx + ch.facing * 60 * ch.scale, hy, t)
    sc.plant_at(ch.x + ch.facing * 150 * ch.scale, level=.25 + .75 * seg(u, .3, 1.))

def a_open_door(ch, u, sc, b, t):
    dx = sc.anchor("door") - ch.facing * 70 * ch.scale
    x0 = b.start["x"]; ch.x = x0 + (dx - x0) * seg(u, 0, .4)
    if u < .4 and abs(dx - x0) > 8: ch.p = walk_pose(u * 12)
    face_to(ch, sc.anchor("door")); ext = seg(u, .3, .55)
    if u >= .4 or abs(dx - x0) <= 8: ch.p = pose(sh_f=1.2 * ext * (1 - seg(u, .8, 1.)), el_f=.2); sc.door_open = max(sc.door_open, seg(u, .45, .8))

def a_help_up(ch, u, sc, b, t):
    tgt = sc.cast.get(b.target)
    if not tgt: return a_idle(ch, u, sc, b, t)
    face_to(ch, tgt.x); tgt.facing = -ch.facing
    bend = seg(u, 0, .3) * (1 - seg(u, .7, 1.))
    ch.p = pose(lean=.6 * bend, sh_f=.3 + .45 * bend, el_f=.1, head=.3 * bend, hp_b=-.1 * bend)
    up = seg(u, .4, .95)                  # الهدف ينهض من الجلوس على الأرض
    tgt.p = lerp_pose(pose(**SITP, sh_f=1.1 * seg(u, .2, .4), head=-.2), pose(sh_f=.6 * (1 - up)), up)

def a_fall(ch, u, sc, b, t):
    k = seg(u, .1, .7)
    ch.p = lerp_pose(pose(lean=.1), pose(**dict(SITP, lean=.3), head=.3, sh_f=.3), k)

def a_sit(ch, u, sc, b, t):
    k = seg(u, 0, .5); ch.p = lerp_pose(STAND, pose(**SITP, sh_f=.6, el_f=.7, head=breathe(t)), k)

def a_sit_beside(ch, u, sc, b, t):
    if b.target in sc.cast and seated(ch):          # جالس أصلًا: يتزحزح جالسًا، لا يقوم
        tgt = sc.cast[b.target]; x1 = reach_x(ch, tgt, .42); x0 = b.start["x"]
        if abs(x1 - tgt.x) > abs(x0 - tgt.x): x1 = x0
        ch.x = x0 + (x1 - x0) * seg(u, 0, .8); face_to(ch, tgt.x)
        ch.p = arms(ch.p, lift=.012 * abs(math.sin(u * math.pi * 6)) * (1 - seg(u, .7, .8)), sh_f=.6, el_f=.7)
        return
    if b.target in sc.cast and u < .55:
        tmp = Beat(b.actor, "walk_to", b.t0, b.t1, b.target); tmp.start = b.start; tmp.gap = .42; a_walk_to(ch, u / .55, sc, tmp, t)
    else:
        if b.target in sc.cast: face_to(ch, sc.cast[b.target].x)
        a_sit(ch, (u - .55) / .45, sc, b, t)

def a_hug(ch, u, sc, b, t):
    tgt = sc.cast.get(b.target)
    if not tgt: return a_idle(ch, u, sc, b, t)
    shelve_books(ch, sc); shelve_books(tgt, sc); ch._hugging = True
    low = seated(tgt)
    gx = tgt.x - tgt.facing * .05 * 420 * tgt.scale if low else reach_x(ch, tgt, .17)
    x0 = b.start["x"]; was_seated = seated(ch)
    if u < .4 and abs(gx - x0) > 6 and not was_seated: ch.x = x0 + (gx - x0) * seg(u, 0, .4); ch.p = walk_pose(u * 12)
    elif was_seated: ch.x = x0 + (tgt.x + (x0 - tgt.x) * .55 - x0) * seg(u, 0, .4)     # جالس: يقترب وهو جالس
    else: ch.x = gx if abs(gx - x0) > 6 else x0
    face_to(ch, tgt.x); tgt.facing = -ch.facing if not low else tgt.facing
    k = seg(u, .35, .6)
    sc.floor[:] = [(x, pp) for x, pp in sc.floor if pp.kind != "meal" or u < .3]
    if low:     # الجالس يُحضن من جنبه والحاضن ينزل على ركبتيه
        base = pose(**SITP) if (was_seated or u >= .4) else ch.p
        ch.p = arms(base, lean=.38 * k, head=.45 * k); ch._g = 1240
        tgt.p = arms(tgt.p, head=.2 * k, lean=.12 * k, sh_f=.9 * k, el_f=.9 * k)       # الولد يميل لصدر أبيه
        tgt.solve(1240); tj = tgt.j; ts = tj["s"]
        bx = tj["neck"][0] - tgt.facing * .07 * ts; by = (tj["neck"][1] * .6 + tj["hip"][1] * .4)   # ظهر الولد
        sf, ef = ik_arm(ch, bx, by); sb, eb = ik_arm(ch, bx - ch.facing * .03 * ts, by + .04 * ts)
        ch.p.update(sh_f=sf * k, el_f=ef * k, sh_b=sb * k, el_b=eb * k)
    else:
        if u >= .4: ch.p = pose(sh_f=1.05 * k, el_f=1.55 * k, sh_b=.95 * k, el_b=1.65 * k, lean=.14 * k, head=.18 * k)
        tgt.p = arms(tgt.p, sh_f=1.2 * k, el_f=1.2 * k, sh_b=1.1 * k, el_b=1.2 * k, head=.1 * k)

def a_kiss_head(ch, u, sc, b, t):
    tgt = sc.cast.get(b.target)
    if not tgt: return a_idle(ch, u, sc, b, t)
    gx = tgt.x - tgt.facing * .16 * 420 * tgt.scale if seated(tgt) else reach_x(ch, tgt, .24)   # الجالس: من جنبه، فوق رأسه
    x0 = b.start["x"]
    if u < .35: ch.x = x0 + (gx - x0) * seg(u, 0, .35); ch.p = walk_pose(u * 12) if abs(gx - x0) > 6 else STAND
    else: ch.x = gx if abs(gx - x0) > 6 else x0
    low = seated(tgt)
    face_to(ch, tgt.x + (tgt.facing * 10 if low else 0))
    if not low: tgt.facing = -ch.facing
    k = seg(u, .35, .6) * (1 - seg(u, .85, 1.))
    if u >= .35: ch.p = pose(lean=(.75 if low else .45) * k, head=.3 * k, sh_f=(.45 if low else .9) * k, el_f=.5 * k, sh_b=(.4 if low else .7) * k, el_b=.6 * k)
    tgt.p = arms(tgt.p, head=-.15 * k)

def a_turn_away(ch, u, sc, b, t):
    tgt = sc.cast.get(b.target)
    if tgt: ch.facing = -1 if tgt.x > ch.x else 1
    ch.x = b.start["x"] + ch.facing * 160 * ch.scale * seg(u, 0, .5)
    if u < .5: ch.p = walk_pose(u * 14)
    else: ch.p = pose(lean=.12, head=.25, sh_f=-.1, sh_b=.1)

def a_regret(ch, u, sc, b, t):
    k = seg(u, 0, .4); ch.p = arms(ch.p, lean=max(ch.p.get("lean", 0), .25 * k), head=.55 * k, sh_f=2.2 * k, el_f=1.9 * k, sh_b=.1)

def a_dua(ch, u, sc, b, t):
    shelve_books(ch, sc)
    k = seg(u, 0, .35); ch.p = arms(ch.p, sh_f=.75 * k, el_f=1.7 * k, sh_b=.7 * k, el_b=1.75 * k, head=-.3 * k + breathe(t))

def a_rejoice(ch, u, sc, b, t):
    shelve_books(ch, sc)
    k = seg(u, 0, .2); hop = abs(math.sin(u * math.pi * 4)) * .04 * k
    ch.p = pose(sh_f=2.6 * k, sh_b=2.4 * k, el_f=-.3, el_b=-.3, lift=hop, head=-.2 * k)

def a_greet(ch, u, sc, b, t):
    if b.target in sc.cast: face_to(ch, sc.cast[b.target].x)
    k = seg(u, 0, .3) * (1 - seg(u, .85, 1.)); ch.p = arms(ch.p, sh_f=2.2 * k, el_f=.9 * k, head=.05 * math.sin(t * 6) * k)

def a_point(ch, u, sc, b, t):
    if b.target in sc.cast: face_to(ch, sc.cast[b.target].x)
    k = seg(u, 0, .3); ch.p = arms(ch.p, sh_f=1.5 * k, el_f=0.)

def a_read(ch, u, sc, b, t):
    ch.hold["f"] = ch.hold.get("f") or Prop("book"); ch.p = arms(ch.p, sh_f=.85, el_f=1.0, sh_b=.8, el_b=1.0, head=.35 + breathe(t))

def a_weak(ch, u, sc, b, t):
    ch.hold["f"] = ch.hold.get("f") or Prop("cane")
    ch.p = pose(lean=.25, head=.25 + .05 * math.sin(t * 3), sh_f=.35, el_f=.1, kn_f=.1, kn_b=.15)

def a_sweep(ch, u, sc, b, t):     # ينظف/يخدم: حركة يد ذهابًا وإيابًا
    s = math.sin(u * math.pi * 6); ch.p = pose(lean=.35, sh_f=.7 + .35 * s, el_f=.2, sh_b=.6 + .3 * s, el_b=.3, head=.3)


# ═════════ أفعال القصة: الملهي، المحاولة، الخيبة، لحظة التحول، الأثر ═════════
def a_use_phone(ch, u, sc, b, t):
    """منشغل بالهاتف: رأسه نازل، الإبهام يتحرك، الضوء على وجهه؛ لا يلتفت لمن حوله."""
    ph = ch.hold.get("f") if ch.hold.get("f") and ch.hold["f"].kind == "phone" else Prop("phone"); ch.hold["f"] = ph; ph.level = t
    k = seg(u, 0, .2); thumb = .06 * math.sin(t * 9) * k
    ch.p = arms(ch.p, sh_f=.95 * k, el_f=1.35 * k + thumb, sh_b=.55 * k, el_b=1.2 * k, head=.5 * k + .03 * math.sin(t * 1.3), lean=max(ch.p.get("lean", 0), .08 * k))
    ch.glow = k

def a_watch_tv(ch, u, sc, b, t):
    face_to(ch, sc.anchor("tv")); sc.tv_on = True
    k = seg(u, 0, .25); ch.p = arms(ch.p, head=-.08 * k + .02 * math.sin(t * .8), sh_f=.2 * k, el_f=.6 * k); ch.glow = .6 * k

def a_show(ch, u, sc, b, t):
    """يمشي إلى شخص ويرفع له ما في يده (يحاول يلفت انتباهه)، ويبقى ينتظر."""
    tgt = sc.cast.get(b.target)
    if b.prop: ch.hold["f"] = ch.hold.get("f") or Prop(b.prop)
    if tgt and u < .4:
        tmp = Beat(b.actor, "walk_to", b.t0, b.t1, b.target); tmp.start = b.start; tmp.gap = .3; a_walk_to(ch, u / .4, sc, tmp, t)
        ch.p.update(sh_f=.8, el_f=1.4, sh_b=.75, el_b=1.4); face_to(ch, tgt.x)
        return
    if tgt: face_to(ch, tgt.x)
    k = antic(u, .4, .65); bounce = .03 * math.sin(t * 7) * seg(u, .6, .7) * (1 - seg(u, .85, 1.))
    ch.p = pose(lean=-.04 * k, head=-.2 * k, lift=max(0, bounce))
    if tgt:     # يمد الكتاب لصدر أبيه، لا لوجهه
        tgt.solve(1240); tj = tgt.j; ch._g = 1240
        tx = tj["neck"][0] + (ch.x - tgt.x) * .45; ty = tj["neck"][1] + .3 * tj["s"]      # قدّام حجره، بعيد عن الهاتف
        sf, ef = ik_arm(ch, tx, ty); sb, eb = ik_arm(ch, tx - ch.facing * 8, ty + 6)
        ch.p.update(sh_f=.8 + (sf - .8) * k, el_f=1.4 + (ef - 1.4) * k, sh_b=.75 + (sb - .75) * k, el_b=1.4 + (eb - 1.4) * k)
    else: ch.p.update(sh_f=.8 + .5 * k, el_f=1.4 - .9 * k, sh_b=.75 + .5 * k, el_b=1.4 - .9 * k)

def a_tug(ch, u, sc, b, t):
    """يشد ثوب الشخص مرتين أو ثلاث؛ الآخر لا يلتفت."""
    tgt = sc.cast.get(b.target)
    if tgt and u < .35:
        tmp = Beat(b.actor, "walk_to", b.t0, b.t1, b.target); tmp.start = b.start; tmp.gap = .2; a_walk_to(ch, u / .35, sc, tmp, t); return
    if tgt: face_to(ch, tgt.x)
    pull = max(0, math.sin((u - .35) * 6 * math.pi)) * (1 - seg(u, .85, 1.))
    if ch.hold.get("f") and ch.hold["f"].kind == "book": ch.hold["b"] = ch.hold.pop("f")      # الكتاب في اليد الأخرى عند الصدر
    hb_ = ch.hold.get("b") is not None
    ch.p = pose(sh_f=1.25 - .15 * pull, el_f=.25 + .3 * pull, lean=-.1 * pull, head=-.35, sh_b=.75 if hb_ else .1, el_b=1.4 if hb_ else 0.)
    if tgt: tgt.p = arms(tgt.p, lean=tgt.p.get("lean", 0) + .02 * pull)

def a_let_down(ch, u, sc, b, t):
    """خيبة: الكتفان يسقطان، الرأس ينزل، يرجع خطوتين ويبتعد ببطء."""
    k = antic(u, 0, .45)
    if b.target in sc.cast and u > .45:
        ch.facing = -1 if sc.cast[b.target].x > b.start["x"] else 1
        ch.x = b.start["x"] + ch.facing * 120 * ch.scale * seg(u, .45, 1.)
        w = walk_pose(u * 8) if u < .98 else pose(); w = {kk: v * .5 for kk, v in w.items()}
        ch.p = arms(w, lean=.22, head=.6, sh_f=.02, sh_b=-.02, el_f=.05)
    else:
        ch.p = arms(ch.p, lean=.2 * k, head=.6 * k, sh_f=.02, el_f=.05 * k, sh_b=-.02)
    if ch.hold.get("f") and ch.hold["f"].kind == "book":       # الكتاب يبقى مضموم للصدر، ما يتدلاش
        ch.p.update(sh_f=.8, el_f=1.4)

def a_sit_alone(ch, u, sc, b, t):
    """يقعد وحده ويضم ركبتيه، رأسه نازل: حزن ووحدة."""
    k = seg(u, 0, .5)
    ch.p = lerp_pose(STAND, pose(hp_f=1.55, kn_f=2.6, hp_b=1.5, kn_b=2.7, lean=.35, sh_f=.9, el_f=1.0, sh_b=.85, el_b=1.0, head=.55 + breathe(t)), k)

def a_notice(ch, u, sc, b, t):
    """لحظة التحول: يرفع رأسه فجأة ويلتفت بجسمه كله إلى الشخص، ثم يثبت."""
    tgt = sc.cast.get(b.target)
    k = antic(u, 0, .45)
    if tgt and u > .15: face_to(ch, tgt.x)
    ch.glow = 0.; hp = ch.hold.get("f")
    ch.p = arms(ch.p, head=ch.p.get("head", 0) * (1 - seg(u, 0, .3)) - .15 * k, lean=ch.p.get("lean", 0) * (1 - seg(u, 0, .3)) - .05 * k,
                sh_f=(ch.p.get("sh_f", 0)) * (1 - seg(u, .2, .6)), el_f=ch.p.get("el_f", 0) * (1 - seg(u, .2, .6)))
    later = any(o.actor == b.actor and o.action == "put_down" and o.t0 > b.t0 for o in sc.beats)
    if hp and hp.kind == "phone" and u > .5 and not later: sc.put_on_floor(ch, ch.hold.pop("f"))

def a_put_down(ch, u, sc, b, t):
    """يحط ما في يده (الهاتف، الصحن) على الأرض أو قدّام شخص، ويرجع واقف."""
    bend = seg(u, 0, .45) * (1 - seg(u, .6, 1.))
    if b.prop and u < .5 and not ch.hold.get("f") and not any(pp.kind == b.prop for _, pp in sc.floor): ch.hold["f"] = Prop(b.prop)
    tgt = sc.cast.get(b.target)
    if tgt: face_to(ch, tgt.x)
    ch.p = arms(ch.p, lean=max(.0, ch.p.get("lean", 0)) + .5 * bend, sh_f=.6 * bend, el_f=.1, head=.35 * bend); ch.glow = 0.
    if u >= .5 and (ch.hold.get("f") or b.prop):
        pp = ch.hold.pop("f", None) or Prop(b.prop)
        if any(q.kind == pp.kind for _, q in sc.floor) or (sc.stand and pp.kind == "book"): return
        if pp.kind == "book": sc.put_on_stand(ch, pp)
        else: sc.put_on_floor(ch, pp, tgt)

def a_pat_head(ch, u, sc, b, t):
    tgt = sc.cast.get(b.target)
    if not tgt: return a_idle(ch, u, sc, b, t)
    shelve_books(ch, sc)
    face_to(ch, tgt.x); k = seg(u, 0, .3) * (1 - seg(u, .9, 1.)); pat = .06 * math.sin(t * 6) * k
    low = tgt.R["h"] < ch.R["h"] * .8 or seated(tgt)
    ch.p = arms(ch.p, sh_f=(1.0 if low else 1.7) * k + pat, el_f=.5 * k, lean=ch.p.get("lean", 0) + .1 * k, head=.25 * k)
    tgt.p = arms(tgt.p, head=tgt.p.get("head", 0) - .1 * k)

def a_eat(ch, u, sc, b, t):
    """ياكل: صحن قدّامه واليد الفارغة تروح للفم. (الأكل والشرب: ما يكفيش وحده)"""
    shelve_books(ch, sc)
    if ch.hold.get("f") and ch.hold["f"].kind == "meal": ch.hold.pop("f")     # الصحن في الأرض قدّامه، ماشي في يده
    if not any(pp.kind == "meal" for _, pp in sc.floor): sc.floor.append((ch.x + ch.facing * .06 * 420 * ch.scale, Prop("meal")))
    bite = max(0, math.sin(t * 3.2)); ch.p = arms(ch.p, sh_f=.4 + .9 * bite, el_f=.6 + 1.6 * bite, head=.15 + .1 * (1 - bite))

def a_heart_light(ch, u, sc, b, t):
    """قلب ذهبي يضيء في صدر الشخص (رمز لإصلاح القلب)."""
    tgt = sc.cast.get(b.target) or ch
    tgt.heart = max(tgt.heart, antic(u, 0, .6) * (1 + .06 * math.sin(t * 4))); sc.warm = max(sc.warm, seg(u, 0, .7))

def a_teach(ch, u, sc, b, t):
    """يشرح: يده تشير للكتاب ورأسه يهز؛ الآخر يسمع."""
    tgt = sc.cast.get(b.target)
    has = tgt and any(pp.kind == "book" for pp in tgt.hold.values())
    if not has: ch.hold["b"] = ch.hold.get("b") or (ch.hold.pop("f") if ch.hold.get("f") and ch.hold["f"].kind == "book" else Prop("book"))
    k = seg(u, 0, .2); wag = .12 * math.sin(t * 4)
    ch.p = arms(ch.p, sh_b=(0 if has else .8) * k, el_b=(0 if has else 1.0) * k, sh_f=(.95 + wag) * k, el_f=.25 * k, head=.25 + .08 * math.sin(t * 3))
    if tgt: tgt.p = arms(tgt.p, head=.3 + .06 * math.sin(t * 2.5 + 1))

def a_nod(ch, u, sc, b, t):
    ch.p = arms(ch.p, head=.15 + .18 * max(0, math.sin(u * math.pi * 5)))


ACTIONS = {
    # الاسم: (المدة المفضلة، يحتاج هدفًا، يحتاج أداة، الدالة، الشرح للنموذج)
    "idle": (1.5, False, False, a_idle, "standing still, breathing"),
    "walk_to": (2.5, True, False, a_walk_to, "walk to a person id or to a place anchor (door, left, right, center)"),
    "give": (2.4, True, True, a_give, "hand a prop to a person (the other reaches and takes it)"),
    "receive": (1.6, False, False, a_receive, "reach out and take something"),
    "carry": (2.5, False, True, a_carry, "hold a prop with both hands, optionally walking to a target"),
    "plant": (2.6, False, False, a_plant, "kneel and plant a seed in the soil; a sprout appears"),
    "water": (3.0, False, False, a_water, "water the plant with a can; the plant grows"),
    "open_door": (2.2, False, False, a_open_door, "walk to the house door and open it"),
    "help_up": (3.0, True, False, a_help_up, "bend and give a hand to a person sitting on the ground, who rises"),
    "fall": (1.8, False, False, a_fall, "an elder or tired person sinks down to sit on the ground"),
    "sit": (1.6, False, False, a_sit, "sit down on the ground"),
    "sit_beside": (2.8, True, False, a_sit_beside, "walk to a person and sit beside them"),
    "hug": (2.6, True, False, a_hug, "walk to a person and embrace them"),
    "kiss_head": (2.8, True, False, a_kiss_head, "walk to an elder or parent and kiss their head respectfully"),
    "turn_away": (2.2, True, False, a_turn_away, "turn the back on a person and step away (neglect)"),
    "regret": (2.4, False, False, a_regret, "head down, hand on forehead: regret or sadness"),
    "dua": (2.6, False, False, a_dua, "raise both hands in supplication"),
    "rejoice": (2.0, False, False, a_rejoice, "arms up, small hops of joy"),
    "greet": (1.8, False, False, a_greet, "raise the hand in salam greeting to a person"),
    "point": (1.6, False, False, a_point, "point toward a person"),
    "read": (2.6, False, False, a_read, "read from a book held in both hands"),
    "weak": (2.4, False, False, a_weak, "stand bent with a cane, tired and old"),
    "serve": (2.4, False, False, a_sweep, "busy hands serving or cleaning for someone"),
}
ACTIONS.update({
    "use_phone": (3.0, False, False, a_use_phone, "busy looking down at a phone, ignoring others (distraction)"),
    "watch_tv": (3.0, False, False, a_watch_tv, "watch the television, ignoring others (distraction; place home)"),
    "show": (2.8, True, True, a_show, "walk to a person and hold a prop up to them, trying to get their attention"),
    "tug": (2.4, True, False, a_tug, "pull at a person's sleeve to get attention; they do not react"),
    "let_down": (2.6, False, False, a_let_down, "disappointed: shoulders drop, head down, steps back from target (target optional)"),
    "sit_alone": (2.4, False, False, a_sit_alone, "sit alone hugging the knees, sad"),
    "notice": (1.8, True, False, a_notice, "TURNING POINT: suddenly look up from the distraction and turn fully to a person"),
    "put_down": (2.0, False, False, a_put_down, "put a held prop down on the floor, or in front of a target person"),
    "pat_head": (2.2, True, False, a_pat_head, "gently pat a person's head (affection)"),
    "eat": (2.6, False, False, a_eat, "sit and eat from a plate (food only)"),
    "heart_light": (2.4, False, False, a_heart_light, "a golden heart lights up in the target's chest (the heart is reformed); target optional"),
    "teach": (3.0, True, False, a_teach, "explain from a book to a person, pointing and nodding"),
    "nod": (1.6, False, False, a_nod, "nod in understanding"),
})
TARGET_ANCHORS = ["door", "left", "right", "center", "tv"]
# أصناف للمخرج: أي لقطة لأي فعل، ومن يحمل التحول والخيبة
CLOSE_ACTS = {"hug", "show", "use_phone", "watch_tv", "let_down", "sit_alone", "regret", "notice", "put_down", "heart_light", "dua", "eat", "pat_head", "nod", "read", "teach", "tug"}
WIDE_ACTS = {"walk_to", "turn_away", "sit_beside", "open_door", "carry"}
DISTRACT_ACTS = {"use_phone", "watch_tv", "turn_away", "eat"}
SAD_ACTS = {"let_down", "sit_alone", "regret", "weak", "fall"}
TURN_ACTS = {"notice", "put_down", "walk_to", "sit_beside", "help_up", "open_door", "give", "hug", "kiss_head"}
PAYOFF_ACTS = {"hug", "rejoice", "pat_head", "heart_light", "dua", "read", "teach", "kiss_head", "give", "nod", "sit_beside", "help_up"}

"""مكتبة الأفعال: كل فعل دالة (الشخصية، u من 0 إلى 1، المشهد، المعطيات) تضع الوقفة والمكان والأدوات.
السيناريو لا يستعمل إلا ما هنا؛ المدقق يرفض أي فعل آخر."""
import math
from rig import Prop, lerp_pose, pose

def cl(t): return max(0., min(1., t))
def ease(t): t = cl(t); return 1 - (1 - t) ** 3
def inout(t): t = cl(t); return t * t * (3 - 2 * t)
def seg(u, a, b): return inout((u - a) / max(1e-6, b - a))

STAND = pose()
def breathe(t): return .02 * math.sin(t * 2.2)

def walk_pose(ph, speed=1.):
    s = math.sin(ph); c2 = math.cos(ph)
    return pose(hp_f=.42 * s, kn_f=.25 + .25 * max(0, -c2), hp_b=-.42 * s, kn_b=.25 + .25 * max(0, c2),
                sh_f=-.35 * s, sh_b=.35 * s, el_f=.25, el_b=.25, lift=.012 * abs(c2), lean=.05)

def face_to(ch, x): ch.facing = 1 if x >= ch.x else -1

def seated(ch): return ch.p.get("hp_f", 0) > 1.4 or ch.base.get("hp_f", 0) > 1.4

def reach_x(ch, tgt, gap):
    """مكان الوقوف قرب الهدف من جهة الشخصية؛ الجالس تمتد ركبتاه للأمام فنبعد أكثر من جهة وجهه."""
    side = -1 if ch.x < tgt.x else 1
    if seated(tgt) and side == tgt.facing: gap += .2
    return tgt.x + side * gap * 420 * tgt.scale


class Beat:
    def __init__(self, actor, action, t0, t1, target=None, prop=None, x=None):
        self.actor, self.action, self.t0, self.t1, self.target, self.prop, self.x = actor, action, t0, t1, target, prop, x
        self.start = None


# كل فعل: (المدة المفضلة بالثواني، هل يحتاج هدفًا، هل يحتاج أداة، الدالة)
def a_idle(ch, u, sc, b, t):
    ch.p = pose(head=breathe(t), sh_f=.05, sh_b=-.05)

def a_walk_to(ch, u, sc, b, t):
    x0 = b.start["x"]; x1 = reach_x(ch, sc.cast[b.target], .32) if b.target in sc.cast else sc.anchor(b.target, b.x)
    e = inout(u); ch.x = x0 + (x1 - x0) * e; face_to(ch, x1 if abs(x1 - x0) > 2 else ch.x + ch.facing)
    ph = abs(x1 - x0) * e / (90 * ch.scale) * math.pi
    ch.p = lerp_pose(walk_pose(ph), STAND, seg(u, .88, 1.)) if abs(x1 - x0) > 4 else pose()

SITP = dict(hp_f=2.2, kn_f=2.25, hp_b=2.0, kn_b=2.1, lean=.05)        # جلوس على الأرض، الركبتان مرفوعتان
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
    if b.target in sc.cast and u < .55:
        tmp = Beat(b.actor, "walk_to", b.t0, b.t1, b.target); tmp.start = b.start; a_walk_to(ch, u / .55, sc, tmp, t)
    else:
        if b.target in sc.cast: face_to(ch, sc.cast[b.target].x)
        a_sit(ch, (u - .55) / .45, sc, b, t)

def a_hug(ch, u, sc, b, t):
    tgt = sc.cast.get(b.target)
    if not tgt: return a_idle(ch, u, sc, b, t)
    gx = reach_x(ch, tgt, .17)
    x0 = b.start["x"]
    if u < .4: ch.x = x0 + (gx - x0) * seg(u, 0, .4); ch.p = walk_pose(u * 12) if abs(gx - x0) > 6 else STAND
    else: ch.x = gx if abs(gx - x0) > 6 else x0
    face_to(ch, tgt.x); tgt.facing = -ch.facing
    k = seg(u, .35, .6)
    if u >= .4: ch.p = pose(sh_f=1.3 * k, el_f=1.2 * k, sh_b=1.2 * k, el_b=1.3 * k, lean=.12 * k, head=.15 * k)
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
    k = seg(u, 0, .35); ch.p = arms(ch.p, sh_f=.75 * k, el_f=1.7 * k, sh_b=.7 * k, el_b=1.75 * k, head=-.3 * k + breathe(t))

def a_rejoice(ch, u, sc, b, t):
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
TARGET_ANCHORS = ["door", "left", "right", "center"]

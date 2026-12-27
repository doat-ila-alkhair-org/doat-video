"""غرفة ٣ — السيناريو: توقيت كل كلمة للجمل المختارة (Whisper على نافذتها فقط)، القص في أهدأ لحظة بين كلمتين،
ثم الترتيب: خطاف ← قصة ← خاتمة، وصوت الشيخ وحده موصولًا بفواصل قصيرة.
python3 rooms/script.py work   → work/story.json و work/voice.wav"""
import json, os, re, subprocess, sys, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PART, PROPHET, raw_path, align, cut_clean, envelope, norm, part_audio, quiet_near, sim, whisper_words
from llm import CFG

work = sys.argv[1]
L = json.load(open(os.path.join(work, "lesson.json"))); CH = json.load(open(os.path.join(work, "choice.json")))
segs = L["segments"]; V = CFG["video"]; SR = 48000
os.makedirs(os.path.join(work, "sent"), exist_ok=True)


def read_wav(p):
    with wave.open(p) as w: return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def find_span(aligned, quote):
    T = [norm(x["w"]) for x in aligned]; Q = [norm(x) for x in quote if norm(x)]
    best, at = 0, 0
    for k in range(0, max(1, len(T) - len(Q) + 1)):
        sc = sum(sim(a, b) for a, b in zip(Q, T[k:k + len(Q)])) / max(1, len(Q))
        if sc > best: best, at = sc, k
    return at, at + len(Q) - 1



# ── التلعثم والكلام الجانبي: نحذف الكلمة من الصوت والكتابة معًا، بلا تبديل ولا ترتيب لكلام الشيخ ──
PUNCT = "،,.:؛؟!?…"
ASIDE = {"سامحني", "سامحوني", "سمحلي", "اسمحلي", "سمحولي", "سامحنا"}
ADDR = {"استاذ", "استاذي", "يا", "اخي", "خويا", "شيخ", "شيخنا"}
PARTICLE = {"ما", "مما", "في", "من", "على", "عن", "الى", "مع", "بلي", "باش", "اللي", "لي", "كي", "اذا", "بش"}     # ما يكملوش جملة: قبل وقفة = تلعثم
OPENERS = {"بل", "و", "ف", "يعني", "ثم", "اذن", "ها", "اه"}      # ماشي «إذا» ولا «لكن»: يبدلو المعنى
KEEP = {"لا", "نعم", "ها", "هاه", "ايه", "اه", "بلى", "يا", "اي", "هو", "هي", "هم", "انا", "انت", "نحن", "الله"}
def _cl(w): return re.sub(r"[ـ\u064b-\u0652]", "", norm(w).strip(PUNCT))
def _bare(w): c_ = _cl(w); return c_[1:] if len(c_) > 3 and c_[0] in "وف" else c_
def stumbles(words):
    """أرقام الكلمات اللي هي تلعثم: كلمة مقطوعة (ـ)، اعتذار جانبي («سامحني أستاذ»)، بداية تتعاود («المقا، … المقال»، «ومثل، … مثل»)،
    تكرار مباشر («ما ما»)، وقطعة قصيرة عند وقفة («ما،»، «يتا،»)."""
    n = len(words); drop = set()
    for i, w in enumerate(words):
        raw = w["w"].strip(PUNCT); c_ = _cl(w["w"])
        if raw.endswith("ـ") or not c_:
            drop.add(i)
            if i > 0 and len(_cl(words[i - 1]["w"])) <= 3 and i + 1 < n and _cl(words[i - 1]["w"])[:1] == _cl(words[i + 1]["w"])[:1]: drop.add(i - 1)   # «ولا تـ، وما…»
            continue
        if c_ in ASIDE:
            drop.add(i); j = i + 1
            while j < n and _cl(words[j]["w"]) in ADDR: drop.add(j); j += 1
            continue
        if w["w"].rstrip().endswith(("،", ",")):
            b_ = _bare(w["w"])
            if c_ in PARTICLE or (len(c_) <= 3 and c_[:2] in ("يت", "تت", "نت")): drop.add(i); continue      # حرف عند وقفة («ما،» «في،») أو بداية فعل مقطوعة («يتا،»)
            if len(b_) >= 4 and any(_bare(words[j]["w"]) != b_ and _bare(words[j]["w"]).startswith(b_) for j in range(i + 1, min(n, i + 8))): drop.add(i); continue      # «المقا، … المقال» (ماشي «به، … بصره»)
            if any(_bare(words[j]["w"]) == b_ and _cl(words[j]["w"]) != c_ for j in range(i + 1, min(n, i + 5))): drop.add(i); continue
    j = 0                                                       # رابط في أول المقطع («بل»، «و»، «يعني») يبان مقطوع من جملة قبلو: يتحذف إذا الجملة تقوم بلاه
    while j < n - 3 and (j in drop or _cl(words[j]["w"]) in OPENERS):
        if _cl(words[j]["w"]) in OPENERS: drop.add(j)
        j += 1
    kept = [i for i in range(n) if i not in drop]
    for a_, b_ in zip(kept, kept[1:]):
        if _cl(words[a_]["w"]) == _cl(words[b_]["w"]) and not words[a_]["w"].rstrip().endswith(("؟", "?", ".", "!", ":")): drop.add(a_)      # «ما ما» (ماشي «من هو الولي؟ الولي هو»)
    return sorted(drop)


def cut_words(x, words, drop):
    """يقص كل مجموعة كلمات متتالية من الصوت في أهدأ نقطة قبلها وبعدها، ويزيح توقيت ما بعدها."""
    runs, cur = [], []
    for i in drop:
        if cur and i != cur[-1] + 1: runs.append(cur); cur = []
        cur.append(i)
    if cur: runs.append(cur)
    fr = int(.01 * SR)
    def quiet(a, b):
        a, b = int(max(0, a) * SR / 1000), int(min(len(x) / SR * 1000, b) * SR / 1000)
        if b - a <= fr: return (a + b) / 2 / SR * 1000
        r = [float(np.mean(x[j:j + fr] ** 2)) for j in range(a, b - fr, fr)]
        return (a + int(np.argmin(r)) * fr + fr / 2) / SR * 1000
    for run in reversed(runs):
        i0, i1 = run[0], run[-1]
        c0 = quiet(words[i0 - 1]["e"], words[i0]["t"]) if i0 > 0 else 0.
        c1 = quiet(words[i1]["e"], words[i1 + 1]["t"]) if i1 + 1 < len(words) else len(x) / SR * 1000
        if c1 <= c0: continue
        a, b = int(c0 * SR / 1000), int(c1 * SR / 1000); f = min(int(.012 * SR), a, len(x) - b)
        head, tail = x[:a].copy(), x[b:].copy()
        if f > 0: head[-f:] *= np.linspace(1, 0, f); tail[:f] *= np.linspace(0, 1, f)
        x = np.concatenate([head, tail])
        for w_ in words[i1 + 1:]: w_["t"] -= c1 - c0; w_["e"] -= c1 - c0
        del words[i0:i1 + 1]
    return x, words


out = []
for n, c0 in enumerate(CH["sentences"]):
    for c in [c0] + ([{**c0, **c0["narrow"]}] if c0.get("narrow") else []):     # الموسّع أولًا؛ إذا الصوت ما وافقش، المقطع الأصلي الأضيق
        if c is not c0: print("  نجربو المقطع الأصلي قبل التوسيع:", c["segIds"][0], "-", c["segIds"][-1])
        ids = c["segIds"]; s0, s1 = segs[ids[0]]["s"], segs[ids[-1]]["e"]
        part = s0 // PART + 1
        if (s1 - 1) // PART + 1 != part: print("جملة على حدّين، تُرمى"); continue
        mp3 = part_audio(L["contentId"], part, work)
        w0 = max(0, s0 - (part - 1) * PART - 1500); w1 = s1 - (part - 1) * PART + 1500
        win = os.path.join(work, "sent", f"w{n}.wav"); cut_clean(mp3, w0, w1, win)
        asr = whisper_words(raw_path(win) if os.path.exists(raw_path(win)) else win)      # التوقيت من الصوت الخام، والصوت النهائي منظّف
        text = " ".join(segs[i]["text"] for i in ids).split()
        aligned, nm = align(text, asr)
        if nm < .6 * len(text):        # Whisper يطلع أحيانًا فارغ أو مخربط على نافذة (ماشي التوقيت): نعاودو بإعدادات أثبت قبل ما نرميو
            print(f"  Whisper سمع {nm}/{len(text)}: نعاودو بإعدادات أثبت", flush=True)
            asr2 = whisper_words(raw_path(win) if os.path.exists(raw_path(win)) else win, alt=True); al2, nm2 = align(text, asr2)
            if nm2 > nm: asr, aligned, nm = asr2, al2, nm2; print(f"  المحاولة الثانية: {nm2}/{len(text)}", flush=True)
        if not aligned: print("لا توقيت، تُرمى:", " ".join(c["words"])[:50]); continue
        a, b = find_span(aligned, c["words"])
        span = aligned[a:b + 1]
        # المقطع ينتهي على معنى كامل: ما ينتهيش على شرط أو ربط مفتوح («وإذا…»، «لكن…»)؛ التفريغ قليل النقاط، فنقص الذيل المفتوح
        OPEN = re.compile(r"^(و|ف)?(إذا|اذا|إن|ان|لو|لكن|لكنّ|لأن|لان|حتى|ثم|أما|اما)$")
        k_end = max((i_ for i_, x_ in enumerate(span) if re.search(r"[.!?؟…]$", x_["w"])), default=-1)
        if k_end < len(span) - 1:
            tail = [i_ for i_ in range(k_end + 1, len(span)) if OPEN.match(norm(span[i_]["w"]).strip("،,"))]
            if tail and tail[-1] >= .6 * len(span) and tail[-1] > 0: print(f"  نقصنا ذيلًا مفتوحًا ({len(span) - tail[-1]} كلمة)"); span = span[:tail[-1]]
            elif tail and k_end + 1 >= .6 * len(span): print("  نقصنا المقطع لآخر جملة كاملة"); span = span[:k_end + 1]
            elif tail: print("المقطع ينتهي على كلام مفتوح: يُرمى"); continue
        # كم كلمة من الجملة سمعها Whisper فعلًا قرب مكانها (مطابقة الكلام للتفريغ)
        heard = sum(1 for x in span if any(sim(norm(x["w"]), norm(y["w"])) >= .6 and abs(y["t"] - x["t"]) < 700 for y in asr))
        env = envelope(win)
        st = quiet_near(env, span[0]["t"] - 110, 260, 90)
        en = quiet_near(env, span[-1]["e"] + 120, 90, 380)
        if en - st < 1500: print("قصيرة جدًا، تُرمى"); continue
        st = max(0, st); full = read_wav(win); x = full[int(st * SR / 1000): int(en * SR / 1000)]
        if len(x) < SR:   # الصوت ما يوافقش التوقيت (ملف ناقص أو توقيت التفريغ مزاح): نسجل ونرمي، لا نخمّن
            print(f"الصوت لا يوافق التوقيت: النافذة {round(len(full) / SR, 1)}ث، المطلوب {round(st / 1000, 1)}-{round(en / 1000, 1)}ث، الجزء {part}، من {round(w0 / 1000)}ث"); continue
        f = int(.012 * SR); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
        if heard < .6 * len(span) and os.environ.get("DOAT_STRICT_HEARD", "1") == "1":   # الصوت ما يقولش هذا الكلام (توقيت التفريغ مزاح): لا نركّب كتابة على صوت آخر
            print(f"الصوت لا يطابق التفريغ (سُمع {heard}/{len(span)}): تُرمى"); continue
        words = [{"w": y["w"], "t": max(0, y["t"] - st), "e": max(0, y["e"] - st)} for y in span]
        # فجوة طويلة بين كلمتين: إذا كان صمتًا نقصّره، وإذا كان كلامًا ليس في التفريغ نرمي المقطع (لا كتابة على كلام لا نعرفه، ولا تخمين)
        talk_gap = None
        for i_ in range(len(words) - 2, -1, -1):
            g0, g1 = words[i_]["e"], words[i_ + 1]["t"]
            if g1 - g0 < 1500: continue
            seg = x[int(g0 * SR / 1000):int(g1 * SR / 1000)]
            fr = int(.05 * SR); rms = [float(np.sqrt(np.mean(seg[j:j + fr] ** 2))) for j in range(0, max(0, len(seg) - fr), fr)]
            loud = float(np.sqrt(np.mean(x ** 2))) or 1e-6
            if rms and sum(1 for r_ in rms if r_ > .35 * loud) / len(rms) > .35: talk_gap = (g0, g1); break
            keep = 600; cut0, cut1 = g0 + keep // 2, g1 - keep // 2                  # صمت: يبقى منه 0.6 ث
            x = np.concatenate([x[:int(cut0 * SR / 1000)], x[int(cut1 * SR / 1000):]])
            for w_ in words[i_ + 1:]: w_["t"] -= cut1 - cut0; w_["e"] -= cut1 - cut0
            print(f"  قصّرنا صمتًا {round((g1 - g0) / 1000, 1)} ث")
        if talk_gap:
            print(f"  كلام ماشي في التفريغ بين {round(talk_gap[0] / 1000, 1)} و {round(talk_gap[1] / 1000, 1)} ث: المقطع يُرمى"); continue
        dr = stumbles(words)
        if len(dr) > .25 * len(words): print(f"  تلعثم كثير ({len(dr)}/{len(words)} كلمة): المقطع يُرمى"); continue
        if dr:
            print("  حذفنا تلعثمًا وكلامًا جانبيًا:", " ".join(words[i]["w"] for i in dr))
            x, words = cut_words(x, words, dr)
        out.append({**{k: c[k] for k in ("role", "meaning", "metaphor", "prompt", "motion", "sfx")}, "shots": c.get("shots", []),
                    "audio": x, "words": words, "match": round(heard / max(1, len(span)), 3),
                    "absMs": [s0, s1], "noPeople": bool(PROPHET.search(" ".join(norm(y["w"]) for y in span)))})
        print(f"  {c['role']:5} {round((en - st) / 1000, 1)}ث سُمع {heard}/{len(span)}")
        break

if len(out) < min(2, len(CH["sentences"])): sys.exit("السيناريو فشل: لا جمل صالحة")
rank = {"hook": 0, "story": 1, "close": 2}
out.sort(key=lambda s: rank.get(s["role"], 1))          # ترتيب مستقر: داخل كل دور كما اختار النموذج
gap = V["gapMs"]
def total(ss): return sum(len(s["audio"]) for s in ss) / SR * 1000 + gap * (len(ss) - 1) + 600
while total(out) > V["maxSec"] * 1000 and len(out) > 2:
    k = max((i for i, s in enumerate(out) if s["role"] == "story"), default=len(out) - 2, key=lambda i: len(out[i]["audio"]))
    out.pop(k)

# ── الوصل ──
LEAD = 300
pieces = [np.zeros(int(LEAD * SR / 1000), np.float32)]; t = LEAD; sents = []
for i, s in enumerate(out):
    d = len(s["audio"]) / SR * 1000
    gw = [{"w": w["w"], "t": round(t + w["t"]), "e": round(t + w["e"])} for w in s["words"]]
    shots = []
    for sh in s["shots"] or [{"at": 0, "subject": s["prompt"], "mustShow": "", "effect": "none", "camera": s["motion"]}]:
        k = min(max(0, sh["at"]), len(gw) - 1)
        st_ = round(t) if not shots else gw[k]["t"] - 120
        if shots and st_ - shots[-1]["startMs"] < 1400: continue        # لقطة قصيرة جدًا: تُدمج
        shots.append(sh | {"startMs": st_})
    sents.append({k: v for k, v in s.items() if k not in ("audio", "shots")} | {"startMs": round(t), "endMs": round(t + d), "words": gw, "shots": shots})
    pieces.append(s["audio"]); t += d
    if i < len(out) - 1: pieces.append(np.zeros(int(gap * SR / 1000), np.float32)); t += gap
pieces.append(np.zeros(int(1.0 * SR), np.float32)); t += 1000
y = np.concatenate(pieces); peak = float(np.max(np.abs(y))) or 1.
y = np.clip(y * min(1.0, .89 / peak), -1, 1)
voice = os.path.join(work, "voice.wav")
with wave.open(voice, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype(np.int16).tobytes())

# الفائدة الأقرب للجمل (لربط الطلب في الموقع كما كان)
item = L["itemId"]
if item == "auto":
    timed = [b for b in L["benefits"] if b.get("s") is not None]
    ov = lambda b: sum(max(0, min(b["e"], s["absMs"][1]) - max(b["s"], s["absMs"][0])) for s in out)
    item = max(timed, key=ov)["id"] if timed else (L["benefits"][0]["id"] if L["benefits"] else "auto")
styles = sorted(os.listdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "styles")))
styles = [x[:-5] for x in styles if x.endswith(".json")]
style = os.environ.get("DOAT_STYLE") or styles[sum(map(ord, L["contentId"])) % len(styles)]
hook = " ".join(w["w"] for w in sents[0]["words"])
story = {"voice": voice, "durationMs": round(t), "sentences": sents, "style": style, "title": CH.get("title") or L["title"],
         "lesson": L["title"], "sheikh": L["sheikh"], "contentId": L["contentId"], "itemId": item, "benefit": hook,
         "provider": CH.get("provider"), "noPeople": any(s["noPeople"] for s in sents)}
json.dump(story, open(os.path.join(work, "story.json"), "w"), ensure_ascii=False, indent=1)
print("السيناريو:", len(sents), "جمل،", round(t / 1000, 1), "ث، أسلوب", style)

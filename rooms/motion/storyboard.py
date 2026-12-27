"""كاتب السيناريو (طريق الموشن): نموذج مجاني (Gemini) يكتب السيناريو من مكتبة معاني الحركة فقط، ومدقق بالكود يقبله أو يرفضه.
القاعدة الأولى (سامي): كل جملة يقولها الشيخ، الصورة في تلك اللحظة تبيّن معناها؛ من يتفرج بلا صوت يفهم.
يقرأ في كل مرة: rooms/motion/LESSONS.md (ما نجح وما فشل) و state/ideas.json (أفكار الفيديوهات الأخيرة، حتى لا تتكرر).
لا رجوع لأي أسلوب قديم: إذا لم ينجح أي سيناريو بعد عدة محاولات، لا فيديو، ويُسجَّل الفشل.
  python3 rooms/motion/storyboard.py <work> choose   → work/choice.json   (الفائدة والمقطع)
  python3 rooms/motion/storyboard.py <work> write    → work/storyboard.json (بعد توقيت الكلمات: work/story.json)"""
import json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOMS = os.path.dirname(HERE); ROOT = os.path.dirname(ROOMS)
sys.path.insert(0, ROOMS); sys.path.insert(0, HERE)
from common import norm, norm_text, sim, PROPHET
from llm import ask_json, LOG
from meanings import MEANINGS, ALIASES, ROLES, DISTRACTIONS, STATIONS, GROUP

work, step = sys.argv[1], sys.argv[2]
L = json.load(open(os.path.join(work, "lesson.json")))
IDEAS_P = os.path.join(ROOT, "state", "ideas.json")
IDEAS = json.load(open(IDEAS_P)) if os.path.exists(IDEAS_P) and not os.environ.get("SB_IGNORE_IDEAS") else []
LESSONS = open(os.path.join(HERE, "LESSONS.md")).read()
TRIES = int(os.environ.get("SB_TRIES", "4"))
os.environ.setdefault("LLM_MAX_REQ", "3")                     # سقف الطلبات لكل محاولة كتابة
_ND = ["النبي", "الرسول", "رسول الله", "صلى الله عليه", "الصحابة", "الصحابي", "صحابي", "رضي الله", "نبينا", "عليه السلام", "الملائكة", "ملائكة",
       "الأنبياء", "جبريل", "قال رسول", "سمعت رسول", "يا أيها الناس إن", "حدثنا", "أخبرنا", "حدثني", "عن أبي", "عن عبد الله", "روي عن",
       "في الحديث", "في حديث", "يقول صلى", "فرعون", "النمرود", "قارون", "هامان", "إبليس", "أبو جهل", "أبو لهب"]   # شخصيات قصص الأنبياء: نتركها
NO_DRAW = re.compile("|".join(re.escape(norm_text(x)) for x in _ND) + r"|(?:^| )(?:ال)?نبي(?: |$)")
# مقطع فيه كلام النبي ﷺ أو صحابي أو قصته، أو ذكر نبي أو ملَك: لا يُرسم فيه شخص، فنتركه (عند الشك نتركه)
NEG = [("لا", "يجوز"), ("لا", "يحل"), ("لا", "ينبغي")]; NEG1 = {"حرام", "محرم", "نهي", "نهانا", "اياك", "احذر", "احذروا", "يحرم", "تحريم"}
HAPPENING = {"wither", "distract", "thin", "dim", "door_close", "feed_shell"}     # صور تُري الشيء يحدث

CHOOSE_SYS = """أنت مخرج فيديو دعوي قصير (30 إلى 45 ثانية) بأسلوب موشن سينمائي: فضاء من نور، أشخاص من نور بلا وجوه، قلب كل شخص جوهرة،
خيوط نور تربط الناس، أشياء تجرّ الإنسان (هواتف، مال، ظلال)، دخول الكاميرا إلى القلب، بذرة نور تنبت شجرة، حلقة نور تحمي.
اختر فائدة واحدة من الدرس يُرسم معناها بهذه اللغة، فيها قبل وبعد واضح، وفيها كلام الشيخ نفسه يشرحها (ليس إعلانًا ولا تنظيمًا).
رتّب بهذا الميزان: (١) كل جملة في المقطع لها صورة تبيّن معناها، (٢) فيها تحوّل يُرى (من ظلمة إلى نور، من بُعد إلى قرب، من بذرة إلى شجرة)،
(٣) لا تقوم على حكم فقهي مجرد أو أسماء أو أسانيد أو مواسم، ولا على خبر تاريخي أو مسألة عقدية نظرية: نريد ما يفعله المستمع اليوم أو يغيّره في قلبه (action_today).
لا تختر ما لا يُرسم إلا بتصوير النبي ﷺ أو الصحابة أو الأنبياء أو الملائكة.
المقطع يكون شرح الشيخ بكلامه هو (kind = explanation)، لا نص حديث على لسان النبي ﷺ ولا حكاية عن النبي ﷺ أو صحابي: الشخص المرسوم قد يُفهم أنه هو.
ثم انقل من التفريغ مقطعًا متصلًا من كلام الشيخ يشرح هذه الفائدة، حرفيًا كما هو، مدته بين 30 و45 ثانية (مدة كل مقطع مكتوبة بجانب رقمه: [رقم | ثوانٍ]).
أعد JSON فقط."""

if step == "choose":
    from passage import choose
    used = [i.get("benefitId") for i in IDEAS if i.get("contentId") == L["contentId"] and i.get("benefitId")] + [x for x in os.environ.get("CHOOSE_AVOID", "").split(",") if x]
    for k in range(4):     # مقطع يحكي قصة صحابي أو نبي أو ملائكة: لا يُرسم ولو بلا وجه، نختار فائدة أخرى
        CH = choose(work, L, CHOOSE_SYS, avoid=used, prefer_not=NO_DRAW)
        q = " ".join(CH["sentences"][0]["words"])
        if not NO_DRAW.search(norm_text(q)) and CH.get("kind", "explanation") == "explanation" and len(CH.get("action_today", "")) > 8: sys.exit(0)
        print("المقطع لا يصلح (يحكي عن من لا يُرسم، أو خبر بلا عمل لليوم): نختار فائدة أخرى", flush=True)
        used.append(CH.get("benefitId")); os.remove(os.path.join(work, "choice.json"))
    sys.exit("لا فائدة تصلح للرسم في هذا الدرس")

# ── كتابة السيناريو ──
CH = json.load(open(os.path.join(work, "choice.json"))); meaning = CH["sentences"][0]["meaning"]
st = json.load(open(os.path.join(work, "story.json")))
WORDS = [w for s in st["sentences"] for w in s["words"]]; NW = [norm(w["w"]) for w in WORDS]
quote = " ".join(w["w"] for w in WORDS)
TARGET = {k for k, v in MEANINGS.items() if v[1]}
INSIDE_OK = {"pulse", "feed_shell", "ignite", "dim", "dive"}         # ما يُرى وهي داخل القلب
EXIT = {"pull_out", "guard", "hold"} | set(STATIONS)
ENDS = {"hold", "guard", "ignite", "grow", "imitate", "circle", "doorway", "dua", "lamp", "pray"}      # نهاية دافئة
SYMB = {"path_split", "scale", "door_open", "door_close", "lamp", "wall", "rain", "chain_break", "mirror", "crowd_spread"}
# كلمات تنادي الصورة الرئيسية لآخر فيديو: بلا هذي الكلمات ما نعاودوش صورته
MAIN_TRIG = {
    "screens": re.compile(r"(هاتف|تلفون|تيليفون|بورطابل|شاش|انترنت|فيسبوك|تيك|يوتيوب|العاب|ملهي|مشغل|انشغ|تلفاز|تلفزيون)"),
    "thread": re.compile(r"(صله|رحم|رابط|علاق|ارتباط|يتصل|وصل|حبل)"),
    "society": re.compile(r"(مجتمع|امه|اسر|عائل|الناس|بيوت|كثير من)"),
}
MAIN_OF = {"distract": "screens", "phone_scene": "screens", "connect": "thread", "pulse": "thread", "pull_out": "society"}
HOMEW = re.compile(r"(بيت|البيت|دار|الدار|منزل|دخل|يدخل|رجع|يرجع|عاد|يعود|اسر|عائل|اهل|باب|دارو|دارهم)")
TIMEW = re.compile(r"(وقت|ساع|يوم|ايام|ليل|نهار|عمر|زمن|دقيق|سنه|سنين|شهر|صبح|فجر|غدوه|امس|بكري|متاخر|اعمار|الدهر)")


def pos(ph, start=0):
    """مكان العبارة في المقطع، بعد مكان المعنى السابق (العبارات قد تتكرر في كلام الشيخ)."""
    q = [norm(x) for x in str(ph).split() if norm(x)][:5]          # حتى 5 كلمات: الشيخ يعاود «يشوف الأب تاعه» ثلاث مرات
    if not q: return None, 0
    best, k0 = 0, 0
    for k in range(start, len(NW)):
        s_ = sum(sim(a, b) for a, b in zip(q, NW[k:k + len(q)])) / len(q)
        if s_ > best: best, k0 = s_, k
    return k0, best


def signature(sb): return {"cast": sb.get("cast"), "distraction": sb.get("distraction", "phones"), "meanings": sorted({b["meaning"] for b in sb["beats"]})}


def validate(sb):
    E = []
    if not isinstance(sb, dict): return ["not a JSON object"]
    cast = sb.get("cast") or {}
    if cast.get("a") not in ROLES: E.append(f'cast.a must be one of {list(ROLES)}')
    solo = not cast.get("b")
    if not solo and cast.get("b") not in ROLES: E.append(f'cast.b must be one of {list(ROLES)} or null')
    if sb.get("distraction", "phones") not in DISTRACTIONS: E.append(f'distraction must be one of {DISTRACTIONS}')
    beats = sb.get("beats") or []
    if not 8 <= len(beats) <= 18: E.append(f"use 8 to 18 beats (you used {len(beats)})")
    last, inside, lastpos = -1, False, 0
    for i, b in enumerate(beats):
        m = b.get("meaning"); sub = ALIASES.get(b.get("subject"), b.get("subject")); tg = ALIASES.get(b.get("target"), b.get("target"))
        if m not in MEANINGS: E.append(f"beat {i}: unknown meaning '{m}'"); continue
        if not str(b.get("why", b.get("shows", ""))).strip(): E.append(f"beat {i}: 'why' is empty (say why this picture fits these words)")
        if sub not in ("a", "b", "idea", None): E.append(f"beat {i}: subject must be a, b or idea")
        if solo and (sub == "b" or tg == "b" or m in TARGET): E.append(f"beat {i}: '{m}' needs a second person, but cast has only a")
        if m in TARGET and not solo and (tg not in ("a", "b") or tg == sub): E.append(f"beat {i}: '{m}' needs a target (a or b, not the subject)")
        k, sc = pos(b.get("at", ""), last + 1)
        if k is None or sc < .72: E.append(f"beat {i}: 'at' must copy 2-3 words exactly from the quote ('{b.get('at')}' not found)"); continue
        if k <= last: E.append(f"beat {i}: 'at' must come after the previous beat in the quote")
        qn = [norm(x) for x in str(b.get("at", "")).split() if norm(x)][:5]
        twins = [j for j in range(last + 1, len(NW)) if j != k and sum(sim(a_, b_) for a_, b_ in zip(qn, NW[j:j + len(qn)])) / max(1, len(qn)) >= sc - 1e-9]
        if twins: E.append(f"beat {i}: 'at' ('{b.get('at')}') appears more than once from here: copy 4-5 words so it points to one place")
        if i == 0 and k > 2: E.append("beat 0 must start at the first word of the quote")
        if k - max(last, 0) > 14 and i > 0: E.append(f"beat {i}: more than 14 words without a new beat before '{b.get('at')}' (add a beat in between)")
        if inside and m not in INSIDE_OK | EXIT: E.append(f"beat {i}: '{m}' is not visible while the camera is inside the heart; come out first (pull_out, guard or hold)")
        nxt = pos(beats[i + 1].get("at", ""), k + 1)[0] if i + 1 < len(beats) else len(NW)
        win = NW[k:(nxt or len(NW))]
        forbids = any(w in NEG1 for w in win) or any(win[j] == a_ and j + 1 < len(win) and win[j + 1] == b_ for j in range(len(win)) for a_, b_ in NEG)
        if forbids and m in HAPPENING: E.append(f"beat {i}: the words here forbid something; show it being prevented (guard, wall, break_free, chain_break), never happening ('{m}' shows it happening)")
        if m == "dive": inside = True
        if m in EXIT: inside = False
        last, lastpos = k, k
    if beats and len(NW) - lastpos > 16: E.append("the last beats leave the end of the quote empty: add a beat near the end")
    if inside: E.append("the camera stays inside the heart at the end: come out with pull_out, guard or hold")
    if beats and beats[-1].get("meaning") not in ENDS: E.append(f"end on one of {sorted(ENDS)}")
    if beats and beats[-1].get("meaning") in ENDS:            # النهاية الدافئة تبقى في الصورة ثانيتين على الأقل
        kl = pos(beats[-1].get("at", ""), 0)[0]
        if kl is not None and WORDS[-1]["e"] / 1000. - WORDS[kl]["t"] / 1000. < .7: E.append("the last beat starts too late to be seen: start the closing beat a few words earlier")
    if sum(1 for b in beats if b.get("meaning") in SYMB) > 2: E.append(f"use at most 2 symbolic scenes ({', '.join(sorted(SYMB))}); tell the rest with the same two people in everyday scenes")
    for i, b in enumerate(beats):           # الساعة غير كي يهدر الشيخ على الوقت
        if b.get("meaning") != "clock": continue
        k0 = pos(b.get("at", ""), 0)[0] or 0; k1 = pos(beats[i + 1].get("at", ""), k0 + 1)[0] if i + 1 < len(beats) else len(NW)
        if not any(TIMEW.search(w) for w in NW[max(0, k0 - 3):(k1 or len(NW))]): E.append(f"beat {i}: 'clock' only where the words speak of time; pick another picture here")
    for i, b in enumerate(beats):           # باب الدار غير كي يهدر الشيخ على الدار، العائلة أو الرجوع
        if b.get("meaning") != "doorway": continue
        k0 = pos(b.get("at", ""), 0)[0] or 0; k1 = pos(beats[i + 1].get("at", ""), k0 + 1)[0] if i + 1 < len(beats) else len(NW)
        if not any(HOMEW.search(w) for w in NW[max(0, k0 - 3):(k1 or len(NW))]): E.append(f"beat {i}: 'doorway' only where the words speak of home, family or returning; pick another picture here")
    arc = sb.get("arc") or {}
    try: ai, aj, ak = int(arc.get("start")), int(arc.get("change")), int(arc.get("end"))
    except Exception: ai = aj = ak = None
    if ai is None or not (0 <= ai < aj < ak < len(beats)) or ak < len(beats) - 2:
        E.append("give 'arc' {start, change, end}: the indexes of the beats where the same two people's small story begins, changes and ends (end = one of the last 2 beats)")
    elif any(ALIASES.get(beats[x].get("subject"), beats[x].get("subject")) not in ("a", "b") for x in (ai, aj, ak)):
        E.append("the arc's start, change and end beats must have subject a or b (the same people carry the story)")
    if beats and sum(1 for b in beats if ALIASES.get(b.get("subject"), b.get("subject")) in ("a", "b")) < .6 * len(beats):
        E.append("at least 60% of beats must have subject a or b: the same people carry the story, not separate ideas")
    if len({GROUP.get(b.get("meaning")) for b in beats if b.get("meaning") in GROUP}) < 3:
        E.append("show at least 3 clearly different pictures: mix meanings from different groups (people, inside the heart, society, growth, and the stations: path_split, scale, door, lamp, wall, rain, chain_break, mirror, crowd_spread, each a different place)")
    if len({b.get("meaning") for b in beats}) < 6: E.append("use at least 6 different meanings so the picture keeps changing")
    from collections import Counter
    for m_, n_ in Counter(b.get("meaning") for b in beats).items():
        if n_ > 3: E.append(f"'{m_}' is used {n_} times: at most 3, so the picture keeps changing")
    for i in range(1, len(beats)):
        if beats[i].get("meaning") == beats[i - 1].get("meaning"): E.append(f"beat {i}: same meaning as the beat before ('{beats[i].get('meaning')}'): change the picture")
    kw = sb.get("keywords") or []
    if not 3 <= len(kw) <= 12: E.append("give 3 to 12 keywords")
    for w in kw:
        def _st(x): return re.sub(r"^(وال|بال|فال|كال|ال|و|ب|ف|ل)", "", x)
        def _in(p_): q = _st(norm(p_)); return any(sim(norm(p_), x) >= .85 or (len(q) >= 3 and (q in _st(x) or _st(x) in q) and len(_st(x)) >= 3) for x in NW)
        if not all(_in(p_) for p_ in str(w).split() if norm(p_)): E.append(f"keyword '{w}' is not in the quote (copy it as written)")
    if not str(sb.get("idea", "")).strip(): E.append("'idea' is empty")
    sig = signature({**sb, "beats": [b for b in beats if b.get("meaning") in MEANINGS]})
    for old in IDEAS[-6:]:
        a, c = set(sig["meanings"]), set(old.get("meanings", []))
        jac = len(a & c) / max(1, len(a | c))
        if old.get("cast") == sig["cast"] and old.get("distraction", "phones") == sig["distraction"] and jac >= .6:
            E.append(f"too close to a recent video ({old.get('idea', '')[:90]}...): choose a different central image (other cast, other pull, other meanings)")
    if BASELINE and beats:          # الصورة الرئيسية لآخر فيديو ما تتعاودش إلا إذا الكلام يناديها
        mains = set(BASELINE.get("main", []))
        for i, b in enumerate(beats):
            m = b.get("meaning")
            if m not in mains or m not in MAIN_OF: continue
            if m == "distract" and sb.get("distraction", "phones") != BASELINE.get("distraction", "phones"): continue
            k0 = pos(b.get("at", ""), 0)[0] or 0; k1 = pos(beats[i + 1].get("at", ""), k0 + 1)[0] if i + 1 < len(beats) else len(NW)
            if not any(MAIN_TRIG[MAIN_OF[m]].search(w) for w in NW[max(0, k0 - 4):(k1 or len(NW)) + 2]):
                E.append(f"beat {i}: '{m}' is the main image of the last published video and the words here don't call for it: pick another picture from these words")
    if BASELINE and beats:          # التنويع مع آخر فيديو منشور
        mine = {b.get("meaning") for b in beats}; theirs = set(BASELINE.get("meanings", []))
        if beats[0].get("meaning") == BASELINE.get("opening"): E.append(f"the opening meaning '{BASELINE.get('opening')}' repeats the last published video: open with another meaning")
        if mine and len(mine & theirs) / len(mine) > .5: E.append(f"more than half of the meanings repeat the last published video ({', '.join(sorted(mine & theirs))}): use other scenes for some beats")
    return E


acts = "\n".join(f"- {k}: {v[0]}" + (" (needs target)" if v[1] else "") for k, v in MEANINGS.items())
recent = "\n".join(f"- {i.get('idea')} [cast {i.get('cast')}, pull: {i.get('distraction')}]" for i in IDEAS[-6:]) or "- none"
_BP = os.path.join(ROOT, "state", "baseline", "baseline.json")
BASELINE = json.load(open(_BP)) if os.path.exists(_BP) and not os.environ.get("SB_IGNORE_IDEAS") else {}
if BASELINE:            # قاعدة سامي: كل فيديو خير من اللي قبلو، وبطريقة جديدة حتى المتابعين ما يملوش
    recent += ("\n- The last published video's main image: " + BASELINE.get("_main_en", "a parent pulled away by phones, a thread of light between parent and child, families linked heart to heart") +
               ". Do not reuse it unless the sheikh's words here name it.")
    recent += (f"\n- The last published video opened with '{BASELINE.get('opening')}' and used: {', '.join(sorted(set(BASELINE.get('meanings', []))))}. "
               "Open with a different meaning, and make at least half of your meanings ones it did not use.")
prophet = bool(PROPHET.search(norm_text(quote)))
SYS = f"""You write the storyboard of a 30-45 s vertical cinematic motion video for an Islamic reminder. The sheikh's recorded words play as audio and appear as captions.
The world: deep green space, human figures made of light (faceless, ordinary people of today), each heart a faceted golden gem; threads of light link people.

RULE ONE (the owner's rule, above all others): for every phrase the sheikh says, the picture at that moment must show what those words mean, so that a viewer with no sound understands the meaning from the picture. The engine draws EXACTLY the plain picture described for each meaning below, nothing more: no extra symbols, objects, text, books or shards. So pick, for each phrase, the meaning whose plain picture already shows it. In "why", say in one line why that plain picture fits these words.

Other rules:
- Use ONLY these meanings (motions the engine can draw):
{acts}
- Cast: "a" (the main person, drawn on the left) and optionally "b" (a second person, on the right). Roles: {", ".join(ROLES)}. Use "b": null for a lesson about one person and their own heart.
- "distraction" (what pulls a person away, used by 'distract'): {", ".join(DISTRACTIONS)}. phones = screens and distractions, coins = money and the world, shadows = desires and heedlessness.
- With a solo cast ("b": null) you may NOT use {", ".join(sorted(TARGET))} (they need two people).
- The stations ({", ".join(STATIONS)}) are each a DIFFERENT PLACE in space; the camera travels there and back. Use them to give each part of the lesson its own picture. The video must show at least 3 clearly different pictures (different place, scale or subject).
- When the sheikh FORBIDS something (لا يجوز، لا يحل، حرام، نهى...), show it being PREVENTED (guard, wall, break_free, chain_break, door_close on the wrong), never happening.
- 'dive' goes into the heart of b (or of a when alone). While inside, only {", ".join(sorted(INSIDE_OK))} are visible; leave with pull_out, guard or hold.
- Each beat starts at a phrase: "at" = its first 2-3 words copied exactly from the quote, in order (4-5 words when those 2-3 words repeat in the quote). The first beat starts at the first word. A new beat every 5 to 10 words. Never more than 14 words without one; count the words.
- ONE small story carried by the SAME two people (cast a and b) from start to end, like a short film: a beginning (who they are, what is wrong or missing), a change (the turning point), and an ending (what changed in them). Not separate scenes with different people. Give in "arc" the beat indexes {{"start": i, "change": j, "end": k}}; most beats have subject a or b. Give in "contrast" the indexes of the 2 beats that carry the main contrast (before / after).
- Tell it mostly with the everyday scenes (meal, circle, read, dua, pray, phone_scene, dawn, doorway, imitate, tell, tongue, show) and the home scenes of the two people (appear, connect, distract, thin, dim, break_free, approach, dive, ignite, grow, hold). At most 2 symbolic scenes (path_split, scale, door_open, door_close, lamp, wall, rain, chain_break, mirror, crowd_spread). 'clock' only where the words speak of time, 'doorway' only where they speak of home, family or returning.
- End on the warmest moment of the two people, started a few words before the end so it stays on screen: hold, guard, ignite, grow, imitate, circle, doorway, dua, lamp, or pray with subject b (the child now does it alone).
- Never depict the Prophet (peace be upon him), a Companion, a prophet or an angel. The figures are ordinary people of today. Nobody speaks.
- keywords: 3 to 12 words from the quote that glow in the captions (the key words of the meaning).
- Choose the central image from THIS lesson's words. Do not reuse the central image of a recent video:
{recent}

What earlier reviews taught us (methods, not stock scenes):
{LESSONS}
Return JSON only."""


GLOSS = (', "gloss": [{"phrase": "a phrase of the quote, copied", "msa": "the same phrase in Modern Standard Arabic", "meaning_en": "its meaning in English"}]'
         ' (cover the whole quote, phrase by phrase; this shows how well you understood the Algerian dialect)') if os.environ.get("SB_GLOSS") else ""
MECH = re.compile(r"keyword '|'doorway' only where|appears more than once from here|main image of the last published|use 8 to 18 beats|same meaning as the beat before|is used \d+ times|'at' must|leave the end of the quote empty|more than 14 words without|subject must be|give 3 to 12 keywords|'why' is empty|repeats the last published video|repeat the last published video|starts too late to be seen|use at most 2 symbolic|'clock' only where|give 'arc'|arc's start|at least 60% of beats")
def mechanical(errs): return bool(errs) and len(errs) <= 2 and all(MECH.search(e) for e in errs)


def repair(prev, errs):
    """إصلاح فقط: نفس السيناريو، تُصلح الأخطاء الآلية المذكورة وحدها (قواعد المعنى ومنع التصوير لا تُصلح هكذا)."""
    return f"""Quote (Arabic, the sheikh's words): {quote}
Your storyboard below is almost right. Fix ONLY these mechanical problems and return the whole storyboard as JSON, changing nothing else:
{chr(10).join("- " + e for e in errs)}
Storyboard: {prev}"""


SB_FIX = os.environ.get("SB_FIX", ""); SB_PREV = os.environ.get("SB_PREV", "")
def user(prev="", errs=None):
    return f"""Quote (Arabic, the sheikh's words): {quote}
Meaning of the benefit: {meaning}
What the viewer should do or change today: {CH.get("action_today", "")}
{("A silent viewer watched stills of your previous storyboard and could not get the meaning. Their notes: " + SB_FIX + chr(10) + "Make every picture show what the words mean, plainly. Previous storyboard: " + SB_PREV[:5000]) if SB_FIX and not errs else ""}
{"Note: the quote mentions the Prophet or Companions: show ordinary people of today applying the lesson, never them." if prophet else ""}
{("Your previous storyboard was rejected for these reasons. Fix them and keep what was right:" + chr(10) + chr(10).join("- " + e for e in errs) + chr(10) + "Previous: " + prev) if errs else ""}
JSON format:
{{"idea": "the central visual image in one English sentence", "idea_ar": "نفس الفكرة بجملة عربية", "silent_expect": "what a silent viewer should understand, one English sentence",
 "cast": {{"a": "<role>", "b": "<role or null>"}}, "distraction": "<one of {", ".join(DISTRACTIONS)}>",
 "beats": [{{"at": "first words of phrase", "meaning": "appear", "subject": "a", "target": "", "why": "why this plain picture fits these words"}}],
 "keywords": ["..."], "contrast": [2, 7], "arc": {{"start": 0, "change": 5, "end": 10}}{GLOSS}}}"""


def review(sb):
    """مراجعة السيناريو كاملًا بنموذج خفيف، بحدود دنيا: البداية والمقابلة الرئيسية والنهاية لازم تُقرأ من الصورة البسيطة،
    و60% على الأقل من المعاني تحمل كلماتها، ولا معنى يناقض كلماته. ومعها: هل الفكرة نفس فكرة فيديو قريب؟"""
    if os.environ.get("SB_NO_REVIEW"): return []
    bs = sb.get("beats", []); ks = [pos(b.get("at", ""))[0] or 0 for b in bs] + [len(NW)]
    lines = [f"{i}. words: «{' '.join(WORDS[w]['w'] for w in range(ks[i], max(ks[i] + 1, ks[i + 1])))}» → picture: {MEANINGS.get(b.get('meaning'), ('?',))[0]}"
             for i, b in enumerate(bs)]
    rec = "\n".join("- " + str(x.get("idea", "")) for x in IDEAS[-6:]) or "- none"
    r, _ = ask_json("You check storyboards for viewers with no sound. Be fair: a picture carries the words when a normal viewer would connect them. Return JSON only.",
                    "For each numbered line: does this plain picture carry the meaning of these Arabic words (Algerian dialect)? "
                    "Answer ok true/false, and contradicts true if the picture shows the opposite of the words.\n" + "\n".join(lines) +
                    f"\n\nIs this storyboard's central idea essentially the same as one of these recent videos (same central image or contrast)? New idea: {sb.get('idea')}\nRecent:\n{rec}\n"
                    f"\nDo the same two people (a: {(sb.get('cast') or {}).get('a')}, b: {(sb.get('cast') or {}).get('b')}) carry ONE small story across the beats, with a beginning, a change and an ending, as in a short film? Or is it a row of separate scenes? Answer one_story true/false.\n"
                    'JSON: {"carry": [{"i": 0, "ok": true, "contradicts": false, "reason": ""}], "same_as_recent": false, "which": "", "one_story": true, "story_reason": ""}', tier="lite", tries=2)
    if not r: return []                                  # المراجعة ما ردتش: الفحص بلا صوت على اللقطات يجي بعد
    C = {int(c.get("i", -1)): c for c in r.get("carry", []) if str(c.get("i", "")).lstrip("-").isdigit()}
    E, n = [], len(bs)
    key = {0, n - 1} | {int(x) for x in (sb.get("contrast") or []) if str(x).isdigit() and int(x) < n}
    for i in sorted(key):
        if C.get(i, {}).get("ok") is False: E.append(f"beat {i} ({'opening' if i == 0 else 'closing' if i == n - 1 else 'main contrast'}) must read clearly from its plain picture: {str(C[i].get('reason', ''))[:110]}")
    for i, c in C.items():
        if c.get("contradicts"): E.append(f"beat {i}: the picture shows the opposite of its words ({str(c.get('reason', ''))[:100]})")
    ok = sum(1 for c in C.values() if c.get("ok")); 
    if C and ok / max(1, n) < .6: E.append(f"only {ok} of {n} beats carry their words (need 60%): pick meanings whose plain picture shows the words, such as the everyday scenes")
    if r.get("one_story") is False: E.append(f"not one story: the same two people must carry a beginning, a change and an ending ({str(r.get('story_reason', ''))[:100]})")
    if r.get("same_as_recent"): E.append(f"too close to a recent video ({str(r.get('which', ''))[:100]}): choose a different central image")
    return E


calls, t0, best, errs, prev = 0, time.time(), None, None, ""; per_try = []; repairs = 0; passed_by_repair = False; unshow = 0
UNSHOWABLE = re.compile(r"beats carry their words|must read clearly from its plain picture|the picture shows the opposite")
for k in range(TRIES):
    rep_mode = mechanical(errs) if errs is not None else False
    if rep_mode: repairs += 1
    res, who = ask_json(SYS, repair(prev, errs) if rep_mode else user(prev, errs), tier="best", provider=os.environ.get("SB_PROVIDER") or None); calls += 1
    for _w in range(int(os.environ.get("OVERLOAD_WAITS", "3"))):      # Gemini مضغوط (503 برك): نصبر 15 دقيقة ونعاود في نفس التشغيل، بدل ما نأجل لغدوة
        if who != "OVERLOADED": break
        print("Gemini مضغوط: ننتظر 15 دقيقة ونعاود", flush=True); time.sleep(int(os.environ.get("OVERLOAD_SLEEP", "900")))
        res, who = ask_json(SYS, repair(prev, errs) if rep_mode else user(prev, errs), tier="best", provider=os.environ.get("SB_PROVIDER") or None); calls += 1
    if who == "OVERLOADED": who = "QUOTA_OUT"
    if who == "QUOTA_OUT":       # الحصة اليومية للنموذج الجيد انتهت: الدرس يستنى الغد، لا نكتب بنموذج أضعف
        json.dump({"queued": True, "reason": "best model daily quota used up; resets at midnight Pacific", "calls": calls}, open(os.path.join(work, "queued.json"), "w"))
        sys.exit(5)
    if not res: print(f"محاولة {k + 1}: النموذج لم يرد", flush=True); time.sleep(20); continue
    errs = validate(res); prev = json.dumps(res, ensure_ascii=False)[:6000]
    print(f"محاولة {k + 1}: {len(errs)} ملاحظة", flush=True); per_try.append(len(errs))
    for e in errs[:8]: print("   -", e, flush=True)
    if best is None or len(errs) < best[0]: best = (len(errs), res)
    if not errs:
        errs = review(res); per_try[-1] = len(errs)
        for e in errs[:6]: print("   - مراجعة:", e, flush=True)
        if best[1] is res: best = (len(errs), res)
        if any(UNSHOWABLE.search(e) for e in errs): unshow += 1
        if unshow >= 2:            # مرتين المراجعة تقول الموضوع نفسه ما يتصورش: ما نخسروش محاولات أخرى، نروحو لفائدة أخرى
            print("الموضوع نفسه ما يتصورش (مرتين): نتركو هذي الفائدة", flush=True); break
    if not errs: passed_by_repair = rep_mode; break
rep = {"calls": calls, "sec": round(time.time() - t0), "errors": errs, "per_try": per_try, "repairs": repairs, "passed_by_repair": passed_by_repair, "log": LOG[-8:]}
if not best or best[0]:
    json.dump({"ok": False, **rep, "best": best[1] if best else None}, open(os.path.join(work, os.environ.get("SB_OUT", "storyboard.json").replace(".json", "_failed.json")), "w"), ensure_ascii=False, indent=1)
    sys.exit("لا سيناريو يمر من المدقق: لا فيديو (سُجّل الفشل)")
sb = best[1]
for b in sb["beats"]:
    for k_ in ("subject", "target"):
        if b.get(k_) in ALIASES: b[k_] = ALIASES[b[k_]]
# اللقطات الثابتة والمقطع القصير يختارهما الكود: 6 لحظات موزعة على المعاني، بعد بداية كل معنى بقليل
tb, k_ = [], -1
for b in sb["beats"]: k_ = pos(b["at"], k_ + 1)[0]; b["word"] = k_; tb.append(WORDS[k_]["t"] / 1000.)   # مكان كل معنى يُحفظ للرسام
pick = [round(len(tb) * f) for f in (0, .17, .34, .5, .67, .84)]
sb["stills"] = [round(tb[min(i, len(tb) - 1)] + (1.2 if i else .1), 2) for i in pick]
sb["stills_beats"] = [min(i, len(tb) - 1) for i in pick]          # كل لقطة ثابتة لأي معنى (للبلوك: معنى ما يبانش في الفحصين)
for b in sb["beats"]: b["shows"] = MEANINGS[b["meaning"]][0] + (" — " + b["why"] if b.get("why") else "")   # ما يُرسم فعلًا
sb["stills_expect"] = ["the words «" + " ".join(WORDS[w]["w"] for w in range(sb["beats"][min(i, len(tb) - 1)]["word"], min(len(WORDS), sb["beats"][min(i, len(tb) - 1)]["word"] + 8))) + "» shown as: " + MEANINGS[sb["beats"][min(i, len(tb) - 1)]["meaning"]][0] for i in pick]
sb["clip"] = [round(max(0, tb[1] - .5), 2), round(min(tb[1] + 11.5, WORDS[-1]["e"] / 1000.), 2)] if len(tb) > 1 else [0, 12]
sb["writer"] = {"provider": who, **rep}
json.dump(sb, open(os.path.join(work, os.environ.get("SB_OUT", "storyboard.json")), "w"), ensure_ascii=False, indent=1)
json.dump({"meaning": meaning, "silent_expect": sb.get("silent_expect", "")}, open(os.path.join(work, "scenario.json"), "w"), ensure_ascii=False)
print("السيناريو:", sb.get("idea_ar") or sb.get("idea"), "|", len(sb["beats"]), "معنى |", calls, "نداء |", rep["sec"], "ث")

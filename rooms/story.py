"""غرفة القصة (طريق الشخصيات): تختار فائدة واحدة من الدرس فيها فعل يُرى، ثم يكتب Gemini سيناريو قصة لناس عاديين من اليوم
تشرح الفائدة بالصورة، بالأفعال والأماكن والأدوات الموجودة في المكتبة فقط. مدقق بالكود يرفض كل ما ليس فيها ويعيد الطلب.
الكتابة على الشاشة كلام الشيخ وحده؛ القصة المرسومة شرح بالصورة ولا تُنسب للشيخ.
python3 rooms/story.py work            → work/choice.json و work/scenario.json
python3 rooms/story.py work --fix "…"  → يعيد كتابة السيناريو بملاحظة (من فحص القصة بلا صوت)"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "cast"))
from common import norm, sim, PROPHET
from llm import ask_json, LOG
from actions import ACTIONS, TARGET_ANCHORS, DISTRACT_ACTS, SAD_ACTS, TURN_ACTS, PAYOFF_ACTS
from rig import ROLES, PROPS
from stage import PLACES, TIMES

work = sys.argv[1]; FIX = sys.argv[sys.argv.index("--fix") + 1] if "--fix" in sys.argv else ""
L = json.load(open(os.path.join(work, "lesson.json"))); segs = L["segments"]


def find(quote, ids):
    text = " ".join(segs[i]["text"] for i in ids).split()
    Q = [norm(x) for x in quote.split() if norm(x)]; T = [norm(x) for x in text]
    if len(Q) < 5: return None
    best, at = 0, 0
    for k in range(0, max(1, len(T) - len(Q) + 1)):
        sc = sum(sim(a, b) for a, b in zip(Q, T[k:k + len(Q)])) / len(Q)
        if sc > best: best, at = sc, k
    return (text[at:at + len(Q)], best) if best >= .72 else None


# ── ١) اختيار الفائدة (أو إعادة استعمال الاختيار عند إصلاح السيناريو) ──
cpath = os.path.join(work, "choice.json")
if FIX and os.path.exists(cpath):
    CH = json.load(open(cpath)); words = CH["sentences"][0]["words"]; meaning = CH["sentences"][0]["meaning"]
else:
    timed = [b for b in L["benefits"] if b.get("s") is not None and b.get("e") is not None]
    if L["itemId"] != "auto": timed = [b for b in timed if b["id"] == L["itemId"]] or timed
    cands = []
    for b in timed[:40]:
        ids = [s["i"] for s in segs if s["e"] > b["s"] - 15000 and s["s"] < b["e"] + 15000]
        if ids: cands.append({"id": b["id"], "benefit": b["text"], "segs": ids,
                              "text": " ".join(f"[{i} | {round((segs[i]['e'] - segs[i]['s']) / 1000)}s] {segs[i]['text']}" for i in ids)})
    budget = 7000; listing = []
    for cnd in cands:
        block = f"### فائدة {cnd['id']}: {cnd['benefit']}\n{cnd['text']}"
        if sum(len(x.split()) for x in listing) + len(block.split()) > budget: break
        listing.append(block)
    SYS = """أنت مخرج فيديو دعوي قصير (30 إلى 45 ثانية) يرسم قصة بشخصيات مسطحة بلا وجوه تشرح فائدة واحدة من كلام الشيخ.
اختر فائدة واحدة يمكن رسم معناها بأفعال يومية تُرى بين أشخاص (برّ الوالدين، تربية الأبناء، العطاء، مساعدة محتاج، زيارة، صلة الرحم، ندم وتوبة...).
رتّب الفوائد بهذا الميزان واختر الأعلى: (١) فيها أشخاص يتعاملون مع بعض، (٢) فيها قبل وبعد واضح يُرى، (٣) لا تقوم على مجرد معنى زمني أو حكم أو اسم.
تجنب الفوائد التي معناها مواسم أو أشهر أو أوقات، أو أحكام فقهية مجردة، أو أسانيد وتراجم.
المقطع المنقول يجب أن يقول الفائدة نفسها بكلام الشيخ، ويكون داخل وقت الفائدة؛ لا تنقل إعلانات ولا مواعيد ولا أسماء أشخاص حاضرين ولا شكرًا ولا كلامًا تنظيميًا.
ثم انقل من التفريغ مقطعًا متصلًا من كلام الشيخ يشرح هذه الفائدة، حرفيًا كما هو، مدته بين 32 و45 ثانية (مدة كل مقطع مكتوبة بجانب رقمه: [رقم | ثوانٍ]).
تجنب ما لا يُرسم إلا بتصوير النبي ﷺ أو الصحابة أو الأنبياء أو الملائكة، وتجنب ما لا يُرى (أحكام مجردة، أسماء، أسانيد).
أعد JSON فقط."""
    USER = ("الدرس: " + L["title"] + "\n" + "\n\n".join(listing) + """

الصيغة:
{"benefit_id": "...", "seg_from": 0, "seg_to": 0, "quote": "المقطع حرفيًا", "meaning": "معنى الفائدة في سطر بالعربية",
 "why_visual": "لماذا تُرسم بأفعال (سطر)"}""")
    res, who = ask_json(SYS, USER)
    if not res: json.dump({"provider": None, "log": LOG[-20:]}, open(cpath, "w"), ensure_ascii=False); sys.exit("الاختيار مؤجل: Gemini لم يرد")
    a, b = sorted((int(res.get("seg_from", 0)), int(res.get("seg_to", 0))))
    ben = next((x for x in timed if x["id"] == res.get("benefit_id")), None) or (timed[0] if L["itemId"] != "auto" and timed else None)
    if ben:   # المقطع لازم يكون في وقت الفائدة نفسها (لا قبلها ولا بعدها)
        inside = sum(max(0, min(segs[i]["e"], ben["e"] + 4000) - max(segs[i]["s"], ben["s"] - 4000)) for i in range(a, b + 1))
        total = sum(segs[i]["e"] - segs[i]["s"] for i in range(a, b + 1)) or 1
        if inside / total < .6:
            ids_b = [s_["i"] for s_ in segs if s_["e"] > ben["s"] - 2000 and s_["s"] < ben["e"] + 2000]
            print(f"المقطع خارج وقت الفائدة ({round(100 * inside / total)}%): نأخذ مقاطع الفائدة نفسها", flush=True)
            a, b = ids_b[0], ids_b[-1]
            res["quote"] = " ".join(segs[i]["text"] for i in range(a, b + 1))
    ids = list(range(max(0, a - 1), min(len(segs) - 1, b + 1) + 1))
    loc = find(str(res.get("quote", "")), ids)
    if not loc: sys.exit("المقطع غير موجود حرفيًا في التفريغ")
    words, score = loc; meaning = str(res.get("meaning", ""))[:200]
    span = (segs[ids[-1]]["e"] - segs[ids[0]]["s"]) / 1000; nw = sum(len(segs[i]["text"].split()) for i in ids)
    rate = nw / max(1, span); est = len(words) / rate                      # كلمات في الثانية عند هذا الشيخ
    if est > 47:      # أطول من اللازم: نقص عند علامة وقف قرب 44 ثانية
        lim = int(44 * rate); cut = max([k for k in range(int(lim * .7), lim + 1) if re.search(r"[.!؟?،]$", words[k - 1])] or [lim]); words = words[:cut]
    if len(words) / rate < 25:     # قصير: نوسّعه بمقاطع كاملة متصلة من نفس الفائدة، بلا إعلانات
        NOISE = re.compile(r"الامر|موعدنا|الليله|اجتماع|المحاضره|اعلان|جزاه الله|بارك الله فيكم")
        lo = ben["s"] - 12000 if ben else segs[a]["s"] - 12000; hi = ben["e"] + 12000 if ben else segs[b]["e"] + 12000
        while (segs[b]["e"] - segs[a]["s"]) / 1000 < 34:
            nb = b + 1 if b + 1 < len(segs) and segs[b + 1]["s"] < hi and not NOISE.search(norm(segs[b + 1]["text"])) else None
            na = a - 1 if a > 0 and segs[a - 1]["e"] > lo and not NOISE.search(norm(segs[a - 1]["text"])) else None
            if nb is not None: b = nb
            elif na is not None: a = na
            else: break
        ids = list(range(a, b + 1)); words = " ".join(segs[i]["text"] for i in ids).split(); score = 1.
        print(f"وسّعنا المقطع إلى المقاطع {a}-{b}", flush=True)
    print(f"المدة المتوقعة: {round(len(words) / rate)} ث", flush=True)
    if len(words) / rate < 20: sys.exit(f"المقطع قصير ({round(len(words) / rate)} ث)")
    CH = {"provider": who, "title": meaning, "sentences": [{"segIds": ids, "words": words, "match": round(score, 3), "role": "story",
          "meaning": meaning, "metaphor": "", "prompt": "", "motion": "push_in", "sfx": "none", "shots": []}],
          "benefitId": res.get("benefit_id"), "log": LOG[-10:]}
    json.dump(CH, open(cpath, "w"), ensure_ascii=False, indent=1)
    print("الفائدة:", meaning, "|", len(words), "كلمة")

quote = " ".join(words)
PREV = ""
if FIX and os.path.exists(os.path.join(work, "scenario.json")):
    _p = json.load(open(os.path.join(work, "scenario.json")))
    if _p.get("scenes"): PREV = re.sub(r',\s*"_w":\s*\d+', "", json.dumps({k: _p[k] for k in ("story_ar", "silent_expect", "cast", "scenes", "turn") if k in _p}, ensure_ascii=False))
prophet = bool(PROPHET.search(norm(quote)))

# ── ٢) السيناريو ──
acts = "\n".join(f"- {k}: {v[4]}" + (" (target required)" if v[1] else "") + (" (prop required)" if v[2] else "") for k, v in ACTIONS.items())
SYS2 = f"""You are a storyboard writer for a 30-45 s vertical Islamic reminder video. The sheikh's recorded words play as audio and appear as captions.
You draw a SIMPLE VISUAL STORY of ordinary people of today that illustrates the meaning, with flat faceless characters.
Hard rules:
- Never depict the Prophet (peace be upon him), any Companion, prophet or angel, even faceless. Characters are ordinary people of today.
- The story is a visual illustration only: no character speaks, no invented words are attributed to the sheikh.
- Use ONLY these roles: {", ".join(ROLES)}; places: {", ".join(PLACES)}; times: {", ".join(TIMES)}; props: {", ".join(PROPS)}.
- Use ONLY these actions:
{acts}
- "target" is a cast id, or for walk_to/carry one of: {", ".join(TARGET_ANCHORS)}.
- 3 to 6 scenes, 2 or 3 characters per scene. Each beat starts at a phrase of the quote ("at": the first 2-3 words of that phrase, copied exactly from the quote, in order). The first beat of the first scene starts at the first word.
- RHYTHM: a new beat every 5 to 9 words of the quote (about every 2 to 4 seconds). Never leave more than 10 words without a new beat. Nobody just stands there.
- STORY WITH TENSION, like a short film people enjoy watching:
  1. Setup: show the CAUSE the sheikh names (if he names distractions, show the phone or the television; if he names neglect, show it).
  2. Try and fail: the one in need tries (show, tug, greet, walk_to) and gets no answer; then shows disappointment (let_down, sit_alone, regret).
  3. Turning point: ONE clear moment where things change (notice, put_down the distraction, walk_to, help_up, open_door...). Name it in "turn".
  4. Payoff that answers the opening: the same people, now close (sit_beside, teach, read, hug, pat_head, rejoice, dua, heart_light).
- If the quote contrasts two things (for example "only food and drink" against "reforming the heart"), show that contrast visually: first the empty version (the parent gives or put_down a meal in front of the CHILD, the child eats but stays sad), then the real one (hug, heart_light on the child).
- END on the warmest moment (hug, then heart_light on the one who was neglected), as the LAST beats, held to the end. Nothing after it.
- "home" is the inside of a family living room (sofa, rug, window, television, door). Use evening or night for family scenes at home when it fits.
- Each beat must visibly explain the words being said at that moment.
- Prefer concrete props a viewer recognizes at once (phone = distraction, meal = a plate of food, book = the Quran or a school book, gift, cane).
- When a character sits, keep them seated for the following beats (read, teach, dua, hug, nod) unless they stand up on purpose.
- Pick roles that show the relationship at a glance: a son or daughter under 12 is "child", a parent is "man" or "mother", an old parent is "elder" or "grandmother".
- At least two characters must interact in at least two scenes; a story of one person alone is not clear without sound.
Return JSON only."""
USER2 = f"""Quote (Arabic, the sheikh's words): {quote}
Meaning: {meaning}
{"Note: the quote mentions the Prophet or Companions: the story must show ordinary people of today applying the lesson, never them." if prophet else ""}
{("A reviewer watched the previous version. Keep everything that worked and change only what they point out: " + FIX) if FIX else ""}
{("Previous storyboard to revise: " + PREV) if PREV else ""}
JSON format:
{{"story_ar": "the drawn story in one Arabic sentence", "silent_expect": "what a silent viewer should understand, one English sentence",
 "cast": [{{"id": "A", "role": "young", "label_ar": "الابن"}}],
 "scenes": [{{"at": "first words", "place": "home", "time": "day", "shot": "wide|medium|close",
   "setup": [{{"actor": "A", "x": 0.2, "facing": "right", "pose": "stand|sit|fallen", "prop": ""}}],
   "beats": [{{"at": "first words of phrase", "actor": "A", "action": "walk_to", "target": "B", "prop": ""}}]}}],
 "turn": {{"scene": 1, "beat": 0}}}}"""


def validate(sc):
    err = []
    cast = {c.get("id"): c.get("role") for c in sc.get("cast", [])}
    for cid, r in cast.items():
        if r not in ROLES: err.append(f"role '{r}' is not allowed")
    Wq = [norm(x) for x in words]
    def pos(ph):
        P = [norm(x) for x in str(ph).split() if norm(x)][:3]
        if not P: return None
        best, at = 0, None
        for k in range(len(Wq)):
            s_ = sum(sim(a, b) for a, b in zip(P, Wq[k:k + len(P)])) / len(P)
            if s_ > best: best, at = s_, k
        return at if best >= .7 else None
    scenes = sc.get("scenes", [])
    if not 2 <= len(scenes) <= 7: err.append("use 3 to 6 scenes")
    last = -1
    for i, s in enumerate(scenes):
        if s.get("place") not in PLACES: err.append(f"scene {i}: place '{s.get('place')}' not allowed")
        if s.get("time", "day") not in TIMES: err.append(f"scene {i}: time not allowed")
        ids = set()
        for st in s.get("setup", []):
            if st.get("actor") not in cast: err.append(f"scene {i}: setup actor '{st.get('actor')}' not in cast")
            if st.get("prop") and st["prop"] not in PROPS: err.append(f"scene {i}: prop '{st['prop']}' not allowed")
            try: float(st.get("x", .5))
            except Exception: err.append(f"scene {i}: x must be a number 0..1")
            ids.add(st.get("actor"))
        if not s.get("beats"): err.append(f"scene {i}: no beats")
        for j, b in enumerate(s.get("beats", [])):
            a = b.get("action")
            if a not in ACTIONS: err.append(f"scene {i} beat {j}: action '{a}' does not exist"); continue
            if b.get("actor") not in ids: err.append(f"scene {i} beat {j}: actor '{b.get('actor')}' not set up in this scene")
            tg = b.get("target")
            if ACTIONS[a][1] and not (tg in ids or (a in ("walk_to", "carry") and tg in TARGET_ANCHORS)):
                err.append(f"scene {i} beat {j}: action '{a}' needs a target present in the scene")
            if ACTIONS[a][2] and b.get("prop") not in PROPS: err.append(f"scene {i} beat {j}: action '{a}' needs a prop from the list")
            p = pos(b.get("at", ""))
            if p is None: err.append(f"scene {i} beat {j}: 'at' phrase '{b.get('at')}' not found in the quote")
            elif p < last: err.append(f"scene {i} beat {j}: beats must follow the quote order")
            else: b["_w"] = p; last = p
    flat = [b for s in scenes for b in s.get("beats", [])]
    if flat and flat[0].get("_w", 1) > 2: err.append("the first beat must start at the first words")
    # الإيقاع: لا أكثر من 10 كلمات بلا فعل جديد
    ws = sorted(b["_w"] for b in flat if "_w" in b) + [len(words)]
    gaps = [(a, b) for a, b in zip(ws, ws[1:]) if b - a > 11]
    for a, b in gaps[:4]:      # نقترح عليه عبارات بعينها يبدأ منها أفعالًا جديدة
        sug = [" ".join(words[k:k + 3]) for k in range(a + 6, b - 3, 7)]
        err.append(f"GAP: no new beat between \"{' '.join(words[a:a + 3])}\" and \"{' '.join(words[b:b + 3]) or 'the end'}\". Add beats (with any fitting action, e.g. a reaction of the other person) starting at: " + " | ".join(f'\"{x}\"' for x in sug))
    # التشويق: محاولة/خيبة قبل التحول، والتحول قبل الأثر
    tr = sc.get("turn") or {}; tb = None
    try: tb = scenes[int(tr["scene"])]["beats"][int(tr["beat"])]
    except Exception: pass
    sad0 = next((k for k, b in enumerate(flat) if b.get("action") in SAD_ACTS), None)
    first_notice = next((b for k, b in enumerate(flat) if b.get("action") == "notice" and (sad0 is None or k > sad0)), None)
    if first_notice is not None and tb is not first_notice and (tb is None or tb not in flat or flat.index(tb) > flat.index(first_notice)):
        tb = None                                            # التحول الحقيقي هو أول التفاتة بعد الخيبة
    if tb is None or tb.get("action") not in TURN_ACTS:     # المؤشر غالط: نأخذ أول فعل تحوّل بعد الخيبة
        sad = next((k for k, b in enumerate(flat) if b.get("action") in SAD_ACTS), None)
        cand = [k for k, b in enumerate(flat) if b.get("action") in TURN_ACTS and (sad is None or k > sad)]
        pref = [k for k in cand if flat[k].get("action") in ("notice", "put_down")] or cand
        if pref:
            tb = flat[pref[0]]
            for si, s_ in enumerate(scenes):
                if tb in s_.get("beats", []): sc["turn"] = {"scene": si, "beat": s_["beats"].index(tb)}
        else: err.append("add ONE clear turning-point beat (" + ", ".join(sorted(TURN_ACTS)) + ") after the disappointment, and point \"turn\" to it")
    ti = flat.index(tb) if tb is not None else None
    if tb is not None:
        if tb.get("action") not in TURN_ACTS: err.append(f"the turn beat must be one of: {', '.join(sorted(TURN_ACTS))}")
        before, after = flat[:ti], flat[ti + 1:]
        if not any(b.get("action") in SAD_ACTS for b in before): err.append("before the turn, show disappointment or need (" + ", ".join(sorted(SAD_ACTS)) + ")")
        if not any(b.get("action") in DISTRACT_ACTS | {"show", "tug", "greet"} | SAD_ACTS for b in before[:max(1, len(before) // 2 + 1)]): err.append("open with the cause or the problem (a distraction, neglect or need)")
        if not any(b.get("action") in PAYOFF_ACTS for b in after): err.append("after the turn, end with a payoff that answers the opening (" + ", ".join(sorted(PAYOFF_ACTS)) + ")")
        if ti < 2: err.append("the turn comes too early: first show the cause and a failed try")
    if flat and flat[-1].get("action") not in ("hug", "heart_light", "rejoice", "kiss_head"): err.append("the LAST beat must be the warm payoff (hug or heart_light), held to the end")
    return err


sc, tries, errs, best = None, 4, [], None
for k in range(tries):
    u2 = USER2
    if errs and sc:     # نرجّع له سيناريوه السابق ليصلح الأخطاء فقط، بدل ما يبدأ من الصفر
        prev = json.dumps({kk: v for kk, v in sc.items() if kk not in ("_gaps",)}, ensure_ascii=False)
        prev = re.sub(r',\s*"_w":\s*\d+', "", prev)
        u2 += "\nYour previous JSON:\n" + prev + "\nKeep it and fix ONLY these errors (return the whole corrected JSON):\n- " + "\n- ".join(errs[:15])
    new_sc, who_ = ask_json(SYS2, u2)
    if not new_sc: continue
    sc, who = new_sc, who_
    errs = validate(sc)
    hard = [e for e in errs if not e.startswith("GAP:")]
    if best is None or (len(hard), len(errs)) < (len(best[1]), len(best[2])): best = (json.loads(json.dumps(sc)), hard, errs, who)
    print(f"السيناريو {k + 1}: {'سليم' if not errs else str(len(errs)) + ' أخطاء'}", flush=True)
    if not errs: break
if best and errs:       # نحتفظ بأحسن محاولة
    sc, _, errs, who = best; errs = validate(sc)
if sc and errs and all(e.startswith("GAP:") for e in errs):     # الإيقاع وحده: المخرج يغطيه بتبديل اللقطات
    print("ملاحظة: بقيت فجوات بلا فعل جديد، تغطيها اللقطات:", len(errs), flush=True); sc["_gaps"] = errs; errs = []
if not sc or errs:
    json.dump({"errors": errs, "last": sc, "log": LOG[-20:]}, open(os.path.join(work, "scenario.json"), "w"), ensure_ascii=False, indent=1)
    sys.exit("السيناريو لم يمر على المدقق")
sc["provider"] = who; sc["quote"] = quote; sc["meaning"] = meaning
json.dump(sc, open(os.path.join(work, "scenario.json"), "w"), ensure_ascii=False, indent=1)
print("القصة:", sc.get("story_ar"))
for i, s in enumerate(sc["scenes"]):
    print(f"  مشهد {i + 1} [{s['place']}/{s.get('time', 'day')}]:", "؛ ".join(f"{b['actor']}:{b['action']}" + (f"→{b.get('target')}" if b.get("target") else "") + f" «{b['at']}»" for b in s["beats"]))

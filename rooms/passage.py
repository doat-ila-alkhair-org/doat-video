"""اختيار المقطع: فائدة واحدة من الدرس ومقطع متصل من كلام الشيخ يشرحها (حرفيًا، داخل وقت الفائدة، 25-47 ث).
مشترك بين طريق الشخصيات وطريق الموشن؛ كل طريق يعطي ميزانه للاختيار."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import norm, norm_text, sim
from llm import ask_json, LOG

STORY_SYS = """أنت مخرج فيديو دعوي قصير (30 إلى 45 ثانية) يرسم قصة بشخصيات مسطحة بلا وجوه تشرح فائدة واحدة من كلام الشيخ.
اختر فائدة واحدة يمكن رسم معناها بأفعال يومية تُرى بين أشخاص (برّ الوالدين، تربية الأبناء، العطاء، مساعدة محتاج، زيارة، صلة الرحم، ندم وتوبة...).
رتّب الفوائد بهذا الميزان واختر الأعلى: (١) فيها أشخاص يتعاملون مع بعض، (٢) فيها قبل وبعد واضح يُرى، (٣) لا تقوم على مجرد معنى زمني أو حكم أو اسم.
تجنب الفوائد التي معناها مواسم أو أشهر أو أوقات، أو أحكام فقهية مجردة، أو أسانيد وتراجم.
المقطع المنقول يجب أن يقول الفائدة نفسها بكلام الشيخ، ويكون داخل وقت الفائدة؛ لا تنقل إعلانات ولا مواعيد ولا أسماء أشخاص حاضرين ولا شكرًا ولا كلامًا تنظيميًا.
ثم انقل من التفريغ مقطعًا متصلًا من كلام الشيخ يشرح هذه الفائدة، حرفيًا كما هو، مدته بين 32 و45 ثانية (مدة كل مقطع مكتوبة بجانب رقمه: [رقم | ثوانٍ]).
تجنب ما لا يُرسم إلا بتصوير النبي ﷺ أو الصحابة أو الأنبياء أو الملائكة، وتجنب ما لا يُرى (أحكام مجردة، أسماء، أسانيد).
أعد JSON فقط."""


# ── فلتر الفوائد (بلا نموذج): ما يتحوّلش لقصة تُرى ──
def _words(*stems): return re.compile(r"(?:^|\s)(?:و|ف|ب|ل|ك)?(?:ال)?(?:" + "|".join(stems) + r")(?:ه|ي|يه|ها|هم|ات|ين)?(?=\s|$)")      # كلمة كاملة (بسوابقها ولواحقها)، ماشي وسط كلمة («البر» ماشي «البرزخ»)
GRAMMAR = _words("دلاله", "حرف", "اعراب", "اعرابي", "نحو", "صرف", "اشتقاق", "مشتق", "لغه", "لغوي", "بلاغه", "بياني", "تعقيب", "صيغه", "ضمير", "لفظ", "لفظي", "تنكير", "تعريف", "بالضاد", "بالظاء", "المشاله")
UNSEEN = _words("جنه", "نار", "جهنم", "برزخ", "قبر", "اخره", "قيامه", "رويه الله", "وجه الله", "ملايكه", "عرش", "كرسي", "صراط", "ميزان يوم", "حساب", "حوض", "جن ", "غيب", "صفات", "اسماء والصفات", "حور", "نعيم")
STRONG = _words("يجب", "ينبغي", "احرص", "عليك", "عليكم", "اعمل", "احذر", "اجتنب", "علي المسلم", "على المسلم", "لازم", "فلنحرص")
DEED = _words("اداء", "محافظه", "بر", "صله", "صدقه", "توبه", "صلاه", "صيام", "ذكر", "قراءه", "تعلم", "ترك", "حفظ", "تربيه", "فرايض", "نوافل",
              "تقرب", "طاعه", "دعاء", "استغفار", "اخلاق", "صبر", "شكر", "تواضع", "صدق", "امانه", "جار", "والدين", "اولاد", "ابناء", "زوج", "معاصي", "قدوه", "عمل")
def benefit_ok(text):
    """يرجع (True, "") إذا الفائدة تصلح لقصة تُرى، أو (False, السبب): مسألة لغوية أو نحوية، أو غيب بلا عمل لليوم."""
    t = " " + norm_text(text or "") + " "
    if GRAMMAR.search(t): return False, "مسألة لغوية أو نحوية"
    if UNSEEN.search(t) and not (STRONG.search(t) or DEED.search(t)): return False, "غيب بلا عمل لليوم"
    return True, ""


def choose(work, L, sys_prompt, avoid=(), prefer_not=None):
    """avoid: فوائد استُعملت من قبل (لا نعيدها). prefer_not: نمط فوائد نتركها إن وُجد غيرها (قصص النبي ﷺ والصحابة: لا تُرسم)."""
    segs = L["segments"]; cpath = os.path.join(work, "choice.json")
    def find(quote, ids): return find_in(segs, quote, ids)
    timed = [b for b in L["benefits"] if b.get("s") is not None and b.get("e") is not None and b["id"] not in avoid]
    if L["itemId"] != "auto": timed = [b for b in timed if b["id"] == L["itemId"]] or timed
    elif prefer_not is not None: timed = [b for b in timed if not prefer_not.search(norm_text(b.get("text", "")))] or timed
    if L["itemId"] == "auto":       # فلتر بلا نموذج قبل ما نسقسيو Gemini، والفوائد اللي فيها عمل لليوم في الأول
        kept = []
        for b in timed:
            ok_, why_ = benefit_ok(b.get("text", ""))
            if ok_: kept.append(b)
            else: print(f"  فائدة متروكة ({why_}): {b.get('text', '')[:80]}", flush=True)
        if not kept: sys.exit("لا فائدة تصلح لقصة تُرى في هذا الدرس (بعد الفلتر)")
        timed = sorted(kept, key=lambda b: 0 if (DEED.search(" " + norm_text(b.get("text", "")) + " ") or STRONG.search(" " + norm_text(b.get("text", "")) + " ")) else 1)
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
    SYS = sys_prompt
    USER = ("الدرس: " + L["title"] + "\n" + "\n\n".join(listing) + """

    الصيغة:
    {"benefit_id": "...", "seg_from": 0, "seg_to": 0, "quote": "المقطع حرفيًا", "meaning": "معنى الفائدة في سطر بالعربية",
     "why_visual": "لماذا تُرسم بأفعال (سطر)",
 "action_today": "ما يفعله المستمع اليوم أو يغيّره في نفسه بعد هذا المقطع (سطر). اتركه فارغًا إذا كان المقطع خبرًا تاريخيًا أو مسألة نظرية",
 "kind": "explanation | hadith_text | story_of_prophet_or_companions (هل المقطع شرح الشيخ بكلامه، أم نص حديث يقوله النبي ﷺ، أم حكاية عن النبي ﷺ أو صحابي)"}""")
    res, who = ask_json(SYS, USER, tier="lite")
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
    narrow = None
    if len(words) / rate < 25:     # قصير: نوسّعه بمقاطع كاملة متصلة من نفس الفائدة، بلا إعلانات
        NOISE = re.compile(r"الامر|موعدنا|الليله|اجتماع|المحاضره|اعلان|جزاه الله|بارك الله فيكم")
        lo = ben["s"] - 12000 if ben else segs[a]["s"] - 12000; hi = ben["e"] + 12000 if ben else segs[b]["e"] + 12000
        while (segs[b]["e"] - segs[a]["s"]) / 1000 < 34:
            nb = b + 1 if b + 1 < len(segs) and segs[b + 1]["s"] < hi and not NOISE.search(norm(segs[b + 1]["text"])) else None
            na = a - 1 if a > 0 and segs[a - 1]["e"] > lo and not NOISE.search(norm(segs[a - 1]["text"])) else None
            if nb is not None: b = nb
            elif na is not None: a = na
            else: break
        narrow = {"segIds": ids, "words": words}                 # المقطع قبل التوسيع: السيناريو يرجعلو إذا الصوت ما وافقش الموسّع
        ids = list(range(a, b + 1)); words = " ".join(segs[i]["text"] for i in ids).split(); score = 1.
        print(f"وسّعنا المقطع إلى المقاطع {a}-{b}", flush=True)
    print(f"المدة المتوقعة: {round(len(words) / rate)} ث", flush=True)
    if len(words) / rate < 20: sys.exit(f"المقطع قصير ({round(len(words) / rate)} ث)")
    kind = str(res.get("kind", "explanation")).strip().split()[0] if res.get("kind") else "explanation"
    CH = {"provider": who, "title": meaning, "kind": kind, "action_today": str(res.get("action_today", "")).strip(), "sentences": [{"segIds": ids, "words": words, "match": round(score, 3), "role": "story",
          "meaning": meaning, "metaphor": "", "prompt": "", "motion": "push_in", "sfx": "none", "shots": [], **({"narrow": narrow} if narrow else {})}],
          "benefitId": res.get("benefit_id"), "log": LOG[-10:]}
    json.dump(CH, open(cpath, "w"), ensure_ascii=False, indent=1)
    print("الفائدة:", meaning, "|", len(words), "كلمة")


    return CH


def find_in(segs, quote, ids):
    text = " ".join(segs[i]["text"] for i in ids).split()
    Q = [norm(x) for x in quote.split() if norm(x)]; T = [norm(x) for x in text]
    if len(Q) < 5: return None
    best, at = 0, 0
    for k in range(0, max(1, len(T) - len(Q) + 1)):
        sc = sum(sim(a, b) for a, b in zip(Q, T[k:k + len(Q)])) / len(Q)
        if sc > best: best, at = sc, k
    return (text[at:at + len(Q)], best) if best >= .72 else None



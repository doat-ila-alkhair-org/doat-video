"""غرفة ٢ — الاختيار: أقوى جمل الشيخ من الدرس الحقيقي، ولكل جملة استعارة بصرية من معناها هي (لا مشهد عام).
نموذج مجاني (Gemini أو GitHub Models أو Pollinations). يُتحقق أن كل جملة منقولة حرفيًا من التفريغ، وإلا تُرمى.
python3 rooms/choose.py work   → work/choice.json"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import norm, sim
from llm import ask_json, CFG, LOG

work = sys.argv[1]
L = json.load(open(os.path.join(work, "lesson.json")))
segs, bens = L["segments"], L["benefits"]
C = CFG["choose"]
budget = C["promptWords"]["gemini" if os.environ.get("GEMINI_API_KEY") else "github"]

# ── مجموعة المرشحين: حول الفوائد (الموقع استخرجها من الدرس)، وإن طلب الشيخ فائدة بعينها فحولها وحدها ──
timed = [b for b in bens if b.get("s") is not None and b.get("e") is not None]
if L["itemId"] != "auto":
    timed = [b for b in timed if b["id"] == L["itemId"]] or timed
    pad = 90000
else:
    pad = 35000
def near(s, b): return s["e"] > b["s"] - pad and s["s"] < b["e"] + pad
pool_ids, total = [], 0
def add(ids):
    global total
    for i in ids:
        if i in pool_ids: continue
        n = len(segs[i]["text"].split())
        if total + n > budget: return False
        pool_ids.append(i); total += n
    return True
if timed:
    order = sorted(timed, key=lambda b: b["s"])
    # فوائد موزعة على الدرس كله بالتناوب من الوسط والأطراف، حتى يتسع لها حد الكلمات
    step = max(1, len(order) // 10)
    for b in order[::step] + order:
        if not add([s["i"] for s in segs if near(s, b)]): break
if not pool_ids:
    mid = len(segs) // 2; add(sorted(range(len(segs)), key=lambda i: abs(i - mid)))
pool = [segs[i] for i in sorted(pool_ids)]
listing = "\n".join(f"[{s['i']}] {s['text']}" for s in pool)

SYSTEM = """أنت مخرج فيديو دعوي قصير (عمودي، أقل من دقيقة) يبني الفيديو من كلام الشيخ الحقيقي فقط.
المطلوب: اختر من التفريغ المرقّم أقوى الجمل (أوضحها معنى وأكثرها تأثيرًا، كاملة المعنى وحدها)، ورتّبها: خطاف يشد (hook)، ثم القصة/الفكرة (story)، ثم خاتمة تترك أثرًا (close).
لكل جملة: استعارة بصرية خيالية مأخوذة من معنى تلك الجملة بالذات (لا مشهد عام يصلح لكل جملة، ولا تكرار لنفس الاستعارة).
قواعد ثابتة لا تُكسر:
- انسخ الجملة حرفيًا من التفريغ كما هي (quote)، كلمات متتالية من المقاطع seg_from إلى seg_to. لا تؤلف ولا تصحح ولا تضف.
- لا بشر في الصور أبدًا: لا وجوه ولا أيدٍ ولا أجساد ولا ظلال أشخاص ولا شخصيات. ممنوع تصوير النبي ﷺ أو الصحابة أو الأنبياء أو الملائكة بأي شكل. استعمل الأشياء والطبيعة والضوء والعمارة والرموز.
- لا كتابة ولا حروف داخل الصور، ولا رموز دينية لأديان أخرى، ولا موسيقى.
- الصورة تصف مشهدًا واحدًا واضحًا قابلًا للرسم، سينمائي، إضاءة ذهبية دافئة أو زمردية، بأسلوب لوحة رقمية ثلاثية الأبعاد ناعمة.
أعد JSON فقط."""

USER = f"""الدرس: {L['title']}
اختر من {C['sentences'][0]} إلى {C['sentences'][1]} جمل، كل جملة بين {C['wordsPerSentence'][0]} و{C['wordsPerSentence'][1]} كلمة، ومجموع الكلمات لا يتجاوز {C['maxWords']}.
الصيغة:
{{"title": "عنوان قصير من كلام الشيخ", "sentences": [{{"seg_from": 0, "seg_to": 0, "quote": "...", "role": "hook|story|close",
"meaning": "معنى الجملة في سطر", "metaphor_ar": "الاستعارة بالعربية في سطر", "image_prompt": "English, one concrete cinematic scene of objects/nature/light, no people",
"motion": "push_in|pull_out|pan|rise|drift", "sfx": "wind|water|whoosh|chime|heartbeat|fire|rain|none"}}]}}

التفريغ:
{listing}"""


def locate(q, ids):
    """يجد الجملة حرفيًا (تقريبًا) داخل المقاطع، ويعيد كلماتها من التفريغ نفسه."""
    text = " ".join(segs[i]["text"] for i in ids).split()
    Q = [norm(x) for x in q.split() if norm(x)]; T = [norm(x) for x in text]
    if len(Q) < 3: return None
    best, at = 0, -1
    for k in range(0, max(1, len(T) - len(Q) + 1)):
        sc = sum(sim(a, b) for a, b in zip(Q, T[k:k + len(Q)])) / len(Q)
        if sc > best: best, at = sc, k
    if best < .72: return None
    return text[at:at + len(Q)], best


def fallback():
    """بلا نموذج: جمل الفوائد نفسها، واستعارة عامة هادئة (المراجعة تعلّم عليها)."""
    out = []
    for b in (timed or [{"s": segs[0]["s"], "e": segs[-1]["e"], "text": L["title"]}]):
        for sg in [s for s in segs if s["e"] > b["s"] and s["s"] < b["e"]]:
            ws = sg["text"].split()[:24]
            if len(ws) < C["wordsPerSentence"][0] or len(out) >= 4: continue
            out.append({"seg_from": sg["i"], "seg_to": sg["i"], "quote": " ".join(ws), "role": "story", "meaning": b["text"][:80],
                        "metaphor_ar": "نور يشق الظلمة", "image_prompt": "a single warm golden light rising over a calm emerald valley at dawn, soft mist",
                        "motion": "drift", "sfx": "wind"})
    if out: out[0]["role"] = "hook"; out[-1]["role"] = "close"
    return {"title": L["title"], "sentences": out}


from llm import probe
print("المزوّدون:", json.dumps(probe(), ensure_ascii=False))
res, who = ask_json(SYSTEM, USER)
if not res and not os.environ.get("GEMINI_API_KEY"):
    # Pollinations يقبل نصًا أقصر: نعيد بمجموعة أصغر
    small = "\n".join(f"[{s['i']}] {s['text']}" for s in pool[:max(8, len(pool) * C["promptWords"]["pollinations"] // max(1, budget))])
    res, who = ask_json(SYSTEM, USER.replace(listing, small), tries=1)
if not res or not res.get("sentences"):
    print("النموذج لم يرد:", LOG[-3:]); res, who = fallback(), "fallback"

chosen, seen = [], set()
for s in res["sentences"]:
    try: a, b = int(s["seg_from"]), int(s["seg_to"])
    except Exception: continue
    if a > b: a, b = b, a
    a, b = max(0, a - 1), min(len(segs) - 1, b + 1)       # هامش مقطع للأمان
    ids = list(range(a, b + 1))
    if len(ids) > 6 or any(i in seen for i in ids if a < i < b): continue
    loc = locate(str(s.get("quote", "")), ids)
    if not loc: print("جملة غير موجودة حرفيًا، تُرمى:", str(s.get("quote", ""))[:60]); continue
    ws, score = loc
    n = len(ws)
    if not C["wordsPerSentence"][0] <= n <= C["wordsPerSentence"][1] + 6: continue
    prompt = re.sub(r"\s+", " ", str(s.get("image_prompt", ""))).strip()[:600]
    chosen.append({"segIds": ids, "words": ws, "match": round(score, 3), "role": s.get("role", "story"),
                   "meaning": s.get("meaning", ""), "metaphor": s.get("metaphor_ar", ""), "prompt": prompt,
                   "motion": s.get("motion", "drift"), "sfx": s.get("sfx", "none")})
    seen.update(ids)
while chosen and sum(len(c["words"]) for c in chosen) > C["maxWords"] + 15: chosen.pop(-2 if len(chosen) > 2 else -1)
if len(chosen) < 2: sys.exit("الاختيار فشل: أقل من جملتين صالحتين")
json.dump({"provider": who, "title": res.get("title") or L["title"], "sentences": chosen, "log": LOG[-30:]},
          open(os.path.join(work, "choice.json"), "w"), ensure_ascii=False, indent=1)
print("الاختيار:", who, "—", len(chosen), "جمل:")
for c in chosen: print(" ", c["role"], "|", " ".join(c["words"]), "→", c["metaphor"])

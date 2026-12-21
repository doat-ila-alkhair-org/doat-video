"""محرّك التنويع (سامي 21 ديسمبر: «كل فيديو ديرو متميز على أخوه»). بلا Claude: قواعد فقط.

يختار لكل فيديو تركيبة (افتتاح، كتابة، انتقال، ألوان، خلفية، خاتمة، حركة كاميرا) أبعد ما تكون
عن آخر الفيديوهات المحفوظة في state/styles.json، ولا يكرر افتتاح ولا طريقة كتابة الفيديو الذي قبله.
كل خيار فكرة مأخوذة من أسلوب المقاطع الدعوية الناجحة ومحوّلة إلى رسم خاص بنا (انظر IDEAS.md).

python3 style.py story.json state/styles.json [seed]   ← يكتب "style" داخل القصة
"""
import itertools, json, random, sys

DIMS = {
    "hook": ["slam", "typewriter", "reveal"],
    "caption": ["pill", "karaoke", "center"],
    "trans": ["diamond", "girih", "iris", "sweep", "push"],
    "palette": ["emerald", "night", "dawn"],
    "backdrop": ["scenes", "pattern"],
    "ending": ["payoff", "loop"],
    "camera": ["drift", "push"],
}
KEYS = list(DIMS)
RECENT = 6
MIN_DIFF_LAST = 4      # يختلف عن الفيديو الذي قبله في 4 أشياء على الأقل
MUST_CHANGE = ("hook", "caption", "backdrop")   # الخلفية تتبدل كل فيديو حتى يبان الفرق من أول نظرة


def dist(a, b): return sum(a.get(k) != b.get(k) for k in KEYS)


def ok_after(c, last):
    return not last or (dist(c, last) >= MIN_DIFF_LAST and all(c[k] != last.get(k) for k in MUST_CHANGE))


def pick(history, seed="", no_people=False):
    recent = history[-RECENT:]; last = recent[-1] if recent else None
    rnd = random.Random(seed)
    age = {}                                   # كم فيديو مضى منذ استُعمل كل خيار
    for k in KEYS:
        for v in DIMS[k]:
            age[(k, v)] = next((i for i, h in enumerate(reversed(history)) if h.get(k) == v), len(history) + 5)
    best, best_score = None, None
    for vals in itertools.product(*(DIMS[k] for k in KEYS)):
        c = dict(zip(KEYS, vals))
        if not ok_after(c, last): continue
        md = min((dist(c, h) for h in recent), default=len(KEYS))
        fresh = sum(min(age[(k, c[k])], 10) for k in KEYS)
        score = (md, fresh, rnd.random())
        if best_score is None or score > best_score: best, best_score = c, score
    return best


if __name__ == "__main__":
    story_path, hist_path = sys.argv[1], sys.argv[2]
    seed = sys.argv[3] if len(sys.argv) > 3 else ""
    story = json.load(open(story_path))
    try: history = json.load(open(hist_path))
    except FileNotFoundError: history = []
    story["style"] = pick(history, seed, bool(story.get("noPeople")))
    json.dump(story, open(story_path, "w"), ensure_ascii=False, indent=1)
    print("التركيبة:", json.dumps(story["style"], ensure_ascii=False))

"""البلوك (0 أو 1 من 2 في الفحصين = ما تبانش): لقطة يقولو عليها الفحصين (اللقطات الثابتة والفيديو الكامل) ما تبيّنش معناها = الفيديو ما يمرّش، وذاك المعنى يرجع للكاتب.
python3 rooms/motion/unclear.py expect WORK VIDEO OUTDIR   → OUTDIR/expect.json (ما يجب أن تبيّنه كل لقطة من الـ 14)
python3 rooms/motion/unclear.py check WORK OUT             → OUT/unclear.json  {"stills": [...], "video": [...], "both": [...], "note": "..."}"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meanings import MEANINGS


def load(work):
    sb = json.load(open(os.path.join(work, "storyboard.json"))); st = json.load(open(os.path.join(work, "story.json")))
    W = [w for s in st["sentences"] for w in s["words"]]
    tb = [W[b["word"]]["t"] / 1000. for b in sb["beats"]]
    return sb, W, tb


def words_of(sb, W, i):
    k0 = sb["beats"][i]["word"]; k1 = sb["beats"][i + 1]["word"] if i + 1 < len(sb["beats"]) else len(W)
    return " ".join(w["w"] for w in W[k0:min(k1, k0 + 8)])


def beat_at(tb, W, t):
    if t > W[-1]["e"] / 1000. + .6: return None                       # بطاقة الختام
    return max([i for i, x in enumerate(tb) if x <= t] or [0])


if __name__ == "__main__":
    cmd, work = sys.argv[1], sys.argv[2]
    sb, W, tb = load(work)
    if cmd == "expect":
        video, outd = sys.argv[3], sys.argv[4]
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip())
        ts = [(dur - .3) * (k + .5) / 14 for k in range(14)]
        bs = [beat_at(tb, W, t) for t in ts]
        exp = [("the closing card" if b is None else "the words «" + words_of(sb, W, b) + "» shown as: " + MEANINGS[sb["beats"][b]["meaning"]][0]) for b in bs]
        json.dump({"expect": exp, "beats": bs}, open(os.path.join(outd, "expect.json"), "w"), ensure_ascii=False, indent=1)
    else:
        out = sys.argv[3]
        def j(p):
            try: return json.load(open(p))
            except Exception: return {}
        s, v, e = j(os.path.join(out, "silent_check_stills.json")), j(os.path.join(out, "vcheck", "silent_check.json")), j(os.path.join(out, "vcheck", "expect.json"))
        sbeats = sb.get("stills_beats") or []
        bad_s = sorted({sbeats[i] for i, x in enumerate(s.get("per_frame") or []) if i < len(sbeats) and isinstance(x, (int, float)) and x <= 1})
        vb = e.get("beats") or []
        bad_v = sorted({vb[i] for i, x in enumerate(v.get("per_frame") or []) if i < len(vb) and vb[i] is not None and isinstance(x, (int, float)) and x <= 1})
        both = sorted(set(bad_s) & set(bad_v))
        note = "; ".join(f"beat {i} ('{sb['beats'][i]['meaning']}' on «{words_of(sb, W, i)}»): a silent viewer could not tell these words from this picture, in the stills and in the full video. Pick a picture that shows these words plainly." for i in both)
        json.dump({"stills": bad_s, "video": bad_v, "both": both, "note": note}, open(os.path.join(out, "unclear.json"), "w"), ensure_ascii=False, indent=1)
        print("لقطات ما بيّنتش معناها: الثابتة", bad_s, "| الفيديو", bad_v, "| الزوج", both)

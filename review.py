"""مكتب المراجعة الآلية (سامي 21 ديسمبر): قبل أن يصل الفيديو للشيخ. بلا Claude: قواعد وقياسات فقط.

يفحص: الكتابة (خارج الشاشة، كلمات متلاصقة، كتابة فوق كتابة)، الصوت (مقطوع في أوله أو آخره، صمت طويل، تشبع)،
الكلام مطابق للتفريغ، الحجم (أقل من 18 ميغا)، المدة، شاشة سوداء، لا شخصيات حين يُذكر النبي ﷺ أو الصحابة،
والتنويع (لا يشبه آخر الفيديوهات). يكتب review.json فيه النتيجة والإصلاحات التي يطبقها make.py.

python3 review.py work/out work/story.json state/styles.json
"""
import json, os, re, subprocess, sys
from style import dist, ok_after, RECENT

out, story_path, hist_path = sys.argv[1], sys.argv[2], sys.argv[3]
st = json.load(open(story_path)); lay = json.load(open(os.path.join(out, "layout.json")))
try: history = json.load(open(hist_path))
except FileNotFoundError: history = []
video = os.path.join(out, "video.mp4")
fails, fixes, notes = [], {}, []
fix = dict(st.get("fix", {}))

def ff(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args, "-f", "null", "-"], capture_output=True, text=True).stderr

# 1) الكتابة
kinds = {}
for i in lay.get("issues", []): kinds[i["kind"]] = kinds.get(i["kind"], 0) + 1
if lay.get("issueCount", 0):
    fails.append(f"الكتابة: {kinds}")
    fixes["textScale"] = round(fix.get("textScale", 1) * .88, 3)
    if kinds.get("text_overlap"): fixes["keyY"] = fix.get("keyY", 0) - 90

# 2) الشخصيات
if st.get("noPeople") and lay.get("persons", 0) > 0:
    fails.append("ظهرت شخصيات في كلام عن النبي ﷺ أو الصحابة"); fixes["backdrop"] = "pattern"

# 3) الصوت
ck = st.get("check", {}); mn = st["main"]
# القص يُقاس على صوت الشيخ نفسه (Whisper غير دقيق في الحواف): إن كان الصوت عاليًا عند الحد فالكلمة مقطوعة،
# والإصلاح ينقل الحد إلى أهدأ لحظة قريبة (بين كلمتين).
import numpy as np
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", st["voice"], "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
x = np.frombuffer(pcm, np.float32)
if len(x):
    fr_ = 160; env_ = np.sqrt(np.convolve(x * x, np.ones(fr_) / fr_, "same"))[::fr_]   # كل 10 ms
    at = lambda ms: env_[max(0, min(len(env_) - 1, int(ms / 10)))]
    win = env_[int(mn["fromMs"] / 10): int(mn["toMs"] / 10)]
    speech = float(np.percentile(win, 75)) if len(win) else 0.; floor = float(np.percentile(win, 10)) if len(win) else 0.
    def loud(a, b):                                   # نسبة من مستوى الكلام فوق ضجيج المكان
        seg = env_[max(0, int(a / 10)): max(int(a / 10) + 1, int(b / 10))]
        return (float(seg.mean()) - floor) / max(1e-6, speech - floor) if len(seg) else 0.
    def quiet(a, b):
        a, b = max(0, int(a / 10)), min(len(env_) - 1, int(b / 10))
        if b <= a: return None
        sm = np.convolve(env_[a:b + 1], np.ones(5) / 5, "same"); return int((a + int(np.argmin(sm))) * 10)
    if speech > 0:
        if loud(mn["toMs"] - 60, mn["toMs"]) > .5:
            fails.append("الصوت مقطوع في آخره"); q = quiet(mn["toMs"] - 200, mn["toMs"] + 600)
            if q: fixes["toMs"] = q + 60
        if loud(mn["fromMs"], mn["fromMs"] + 60) > .5:
            fails.append("الصوت مقطوع في أوله"); q = quiet(mn["fromMs"] - 600, mn["fromMs"] + 200)
            if q is not None: fixes["fromMs"] = max(0, q - 40)
if ck:
    tot = ck.get("total", 0)
    if tot and ck.get("matched", tot) / tot < .6:
        fails.append(f"الكلام لا يطابق التفريغ ({ck.get('matched')}/{tot})"); fixes["fatal"] = True
vd = ff("-i", video, "-af", "volumedetect", "-vn")
m = re.search(r"max_volume: (-?[\d.]+) dB", vd)
if m and float(m.group(1)) > -0.2: fails.append("الصوت مشبع (تشويش)"); fixes["fatal"] = True
sd = ff("-i", video, "-af", "silencedetect=n=-42dB:d=2.2", "-vn")
long_sil = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", sd)]
if any(d > 2.2 for d in long_sil): fails.append("صمت طويل وسط الفيديو"); fixes["fatal"] = True

# 4) الصورة: شاشة سوداء
bd = ff("-i", video, "-vf", "blackdetect=d=0.6:pix_th=0.06", "-an")
if "black_start" in bd: fails.append("شاشة سوداء"); fixes["fatal"] = True

# 5) الحجم والمدة
size = os.path.getsize(video)
if size > 18 * 1024 * 1024: fails.append(f"الحجم {round(size / 1048576, 1)} ميغا"); fixes["crf"] = fix.get("crf", 18) + 4
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip() or 0)
if not 12 <= dur <= 62: fails.append(f"المدة {round(dur, 1)} ث"); fixes["fatal"] = True

# 6) التنويع
style = st.get("style", {}); last = history[-1] if history else None
if not ok_after(style, last) or any(dist(style, h) < 3 for h in history[-3:]):
    fails.append("يشبه فيديو قريبًا"); fixes["restyle"] = True

res = {"ok": not fails, "fails": fails, "fixes": fixes if fails else {}, "sizeMB": round(size / 1048576, 2), "seconds": round(dur, 1),
       "style": style, "layoutIssues": kinds, "persons": lay.get("persons", 0)}
json.dump(res, open(os.path.join(out, "review.json"), "w"), ensure_ascii=False, indent=1)
print("المراجعة:", "سليم" if res["ok"] else "؛ ".join(fails))
sys.exit(0 if res["ok"] else 1)

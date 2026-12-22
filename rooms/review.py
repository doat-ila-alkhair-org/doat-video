"""غرفة ٦ — المراجعة الآلية قبل أن يصل الفيديو للشيخ (بلا Claude: قياسات فقط).
يفحص: الحجم (يضغط إن لزم)، المدة، شاشة سوداء، صمت طويل، تشبع الصوت، مطابقة كلام الشيخ للتفريغ في كل جملة،
القص في وسط كلمة، المشاهد (لا بشر، وكم مشهد رُسم بالبديل)، وتنوع الاستعارات. يكتب review.json.
python3 rooms/review.py work out   (يخرج بـ 1 إن وُجد خلل يمنع الإرسال)"""
import json, os, re, subprocess, sys, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm import CFG

work, out = sys.argv[1], sys.argv[2]
st = json.load(open(os.path.join(work, "story.json")))
sc = json.load(open(os.path.join(work, "scenes.json"))) if os.path.exists(os.path.join(work, "scenes.json")) else {"scenes": [], "shots": []}
video = os.path.join(out, "video.mp4"); V = CFG["video"]
fails, warns = [], []
def ff(*a): return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *a, "-f", "null", "-"], capture_output=True, text=True).stderr

# الحجم: يضغط مرة إن تجاوز الحد
limit = V["maxMB"] * 1024 * 1024
if os.path.getsize(video) > limit:
    small = os.path.join(out, "small.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-maxrate", "2000k",
                    "-bufsize", "4000k", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", small], check=True)
    os.replace(small, video); warns.append("ضُغط الفيديو ليبقى تحت الحد")
size = os.path.getsize(video)
if size > 18 * 1024 * 1024: fails.append(f"الحجم {round(size / 1048576, 1)} ميغا")
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip() or 0)
if not V["minSec"] - 3 <= dur <= V["maxSec"] + 3: fails.append(f"المدة {round(dur, 1)} ث")
if "black_start" in ff("-i", video, "-vf", "blackdetect=d=0.7:pix_th=0.05", "-an"): fails.append("شاشة سوداء")
sd = ff("-i", video, "-af", "silencedetect=n=-45dB:d=2.0", "-vn")
if any(float(x) > 2.0 for x in re.findall(r"silence_duration: ([\d.]+)", sd)[:-1] or []): fails.append("صمت طويل وسط الفيديو")
m = re.search(r"max_volume: (-?[\d.]+) dB", ff("-i", video, "-af", "volumedetect", "-vn"))
if m and float(m.group(1)) > -0.1: fails.append("الصوت مشبع")

# كلام الشيخ: المطابقة والقص
with wave.open(st["voice"]) as w: x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
env = np.sqrt(np.convolve(x * x, np.ones(480) / 480, "same"))[::480]          # كل 10 ms
speech = float(np.percentile(env[env > 1e-4], 75)) if (env > 1e-4).any() else 1.
per = []
for i, s in enumerate(st["sentences"]):
    a, b = int(s["startMs"] / 10), int(s["endMs"] / 10)
    edge = max(float(env[a:a + 4].mean()), float(env[max(a, b - 4):b].mean())) / max(1e-6, speech)
    per.append({"i": i, "role": s["role"], "match": s["match"], "edge": round(edge, 2), "metaphor": s["metaphor"],
                "text": " ".join(w["w"] for w in s["words"])})
    if s["match"] < .5: fails.append(f"الجملة {i + 1}: الكلام لا يطابق التفريغ ({s['match']})")
    elif s["match"] < .7: warns.append(f"الجملة {i + 1}: مطابقة ضعيفة ({s['match']})")
    if edge > .6: warns.append(f"الجملة {i + 1}: قد تكون كلمة مقطوعة في الطرف")

# المشاهد
shots = [m for m in sc.get("shots", sc["scenes"]) if m]
drawn = [f"{m['i'] + 1}.{m.get('j', 0) + 1}" for m in shots if m["provider"] == "drawn"]
if drawn: warns.append(f"لقطات رُسمت بالبديل (لا صورة من النموذج): {drawn}")
if shots and len(drawn) == len(shots): fails.append("كل اللقطات بديلة: نموذج الصور لم يعمل")
weak = [f"{m['i'] + 1}.{m.get('j', 0) + 1}" for m in shots if m["provider"] != "drawn" and m.get("score", 10) < 3]
if weak: warns.append(f"لقطات بعيدة عن معناها حسب الحَكَم: {weak}")
if shots and len(weak) > len(shots) / 2: fails.append("أغلب اللقطات لا تعبّر عن كلام الشيخ")
chk = os.path.join(out, "silent_check.json")
if os.path.exists(chk):          # طريق الشخصيات: هل تُفهم القصة بلا صوت ولا كتابة؟
    sv = json.load(open(chk)).get("score")
    if sv is not None and float(sv) < 5: fails.append(f"القصة بلا صوت لا تُفهم (درجة {sv})")
    elif sv is not None and float(sv) < 6.5: warns.append(f"القصة بلا صوت ضعيفة (درجة {sv})")
mets = [s["metaphor"] for s in st["sentences"] if s.get("metaphor")]
if len(set(mets)) < len(mets): warns.append("استعارة مكررة")

res = {"ok": not fails, "fails": fails, "warns": warns, "sizeMB": round(size / 1048576, 2), "seconds": round(dur, 1),
       "style": st["style"], "provider": st.get("provider"), "images": [m["provider"] for m in shots], "shots": [{k: m.get(k) for k in ("i", "j", "provider", "score", "subject")} for m in shots],
       "sentences": per}
json.dump(res, open(os.path.join(out, "review.json"), "w"), ensure_ascii=False, indent=1)
print("المراجعة:", "سليم" if res["ok"] else "؛ ".join(fails), ("| تنبيهات: " + "؛ ".join(warns)) if warns else "")
sys.exit(0 if res["ok"] else 1)

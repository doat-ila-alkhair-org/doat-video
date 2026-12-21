"""يجلب صوت الدرس العام من مجموعة Hugging Face العامة (دروس المسجد فقط) ويقص النافذة المطلوبة.
python3 fetch_audio.py story.json work"""
import json, os, subprocess, sys, urllib.request
story = json.load(open(sys.argv[1])); work = sys.argv[2]; os.makedirs(work, exist_ok=True)
src = story["source"]
url = f"https://huggingface.co/datasets/{src['dataset']}/resolve/main/{src['path']}"
mp3 = os.path.join(work, "lesson.mp3")
with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "doat-video"}), timeout=300) as r, open(mp3, "wb") as f:
    f.write(r.read())
raw = os.path.join(work, "raw.wav"); out = story["voice"]
s0, d = src["windowStartMs"] / 1000, src["windowMs"] / 1000
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s0:.3f}", "-t", f"{d:.3f}", "-i", mp3, "-ac", "1", "-ar", "48000", raw], check=True)
df = os.environ.get("DOAT_DEEP_FILTER", "")
if df:   # تنظيف خفيف (اختيار سامي 15 ديسمبر)، وإلا يبقى الصوت كما هو
    try:
        subprocess.run([df, "-a", "18", "-o", os.path.join(work, "df"), raw], check=True, timeout=300, capture_output=True)
        os.replace(os.path.join(work, "df", "raw.wav"), out)
    except Exception as e:
        print("DeepFilterNet:", type(e).__name__); os.replace(raw, out)
else:
    os.replace(raw, out)
os.remove(mp3)
print("audio ok")

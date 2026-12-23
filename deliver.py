# يجهّز ملفات الإصدار للموقع: meta.json (العنوان، النص، المدة، الحجم، غلاف صغير) — لا مفاتيح هنا.
import base64, json, os, subprocess, sys
rid, out, story_path = sys.argv[1], sys.argv[2], sys.argv[3]
st = json.load(open(story_path))
video = os.path.join(out, "video.mp4")
LIMIT = int(19.5 * 1024 * 1024)   # البوت يقرأ حتى 20 ميغابايت
if os.path.getsize(video) > LIMIT:
    small = os.path.join(out, "small.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-maxrate", "3500k", "-bufsize", "7000k",
                    "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", small], check=True)
    os.replace(small, video)
size = os.path.getsize(video)
if size > LIMIT: sys.exit(f"الفيديو {size} بايت، أكبر من الحد")
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], capture_output=True, text=True, check=True).stdout.strip())
cover = ""
for q in (5, 9, 14):
    c = os.path.join(out, "c.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(out, "cover.jpg"), "-vf", "scale=360:-2", "-q:v", str(q), c], check=True)
    if os.path.getsize(c) <= 58 * 1024:
        cover = base64.b64encode(open(c, "rb").read()).decode(); break
import re
def drop_cut(t):
    """القاعدة (مثل الكتابة على الفيديو): الكلمة المقطوعة (تنتهي بـ ـ) تُحذف من العنوان والنص، ولا يتبدل شيء آخر من كلام الشيخ."""
    t = re.sub(r"(^|\s)\S*ـ[،,.؟!]*(?=\s|$)", r"\1", t)
    return re.sub(r"\s{2,}", " ", t).strip()
benefit = drop_cut((st.get("benefit") or "").strip())
title = benefit if len(benefit) <= 140 else benefit[:137].rsplit(" ", 1)[0] + "…"
meta = {
    "requestId": rid, "contentId": st["contentId"], "itemId": st["itemId"], "title": title or "فيديو فائدة",
    "postText": f"{benefit}\n\nمن درس: {st.get('lesson', '')}\n#دعاة_إلى_الخير".strip(),
    "durationMs": round(dur * 1000), "bytes": size, "cover": cover,
}
json.dump(meta, open(os.path.join(out, "meta.json"), "w"), ensure_ascii=False)
print("جاهز:", round(size / 1048576, 1), "ميغابايت،", round(dur, 1), "ث")

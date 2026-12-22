"""غرفة المراقبة الأسبوعية (بلا Claude): تبحث في Hugging Face وGitHub عن نماذج وأدوات مجانية جديدة لكل غرفة،
وتكتب تقريرًا قصيرًا في watch/REPORT.md. لا يتبدل أي شيء وحده: التبديل في rooms/config.json بعد المراجعة وموافقة سامي.
python3 rooms/watch.py"""
import datetime, json, os, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm import CFG

OPEN = {"apache-2.0", "mit", "openrail", "openrail++", "creativeml-openrail-m", "bsd-3-clause", "cc-by-4.0", "flux-1-dev-non-commercial-license"}
ROOMS = {
    "المشاهد (صور من نص)": {"tag": "text-to-image", "used": f'{CFG["image"].get("local_model", "")} داخل GitHub، و{CFG["image"].get("hf_model", "")}'},
    "الحركة (صورة إلى فيديو)": {"tag": "image-to-video", "used": CFG["motion"]["engine"]},
    "العمق (للحركة بالطبقات)": {"tag": "depth-estimation", "used": CFG["image"].get("depth_model", "")},
    "الحَكَم (صورة ونص)": {"tag": "zero-shot-image-classification", "used": "Gemini + CLIP"},
    "توقيت الكلمات (كلام إلى نص عربي)": {"tag": "automatic-speech-recognition", "lang": "ar", "used": "faster-whisper " + CFG["asr"]["model"]},
    "الاختيار (نماذج لغة صغيرة)": {"tag": "text-generation", "lang": "ar", "used": CFG["text"].get("gemini_model", "")},
    "المؤثرات الصوتية (نص إلى صوت)": {"tag": "text-to-audio", "used": "مرسومة بالكود"},
}
GH = ["topic:text-to-video stars:>300", "arabic forced alignment stars:>50", "topic:motion-graphics stars:>300"]
since = (datetime.date.today() - datetime.timedelta(days=21)).isoformat()


def get(url, headers=None):
    h = {"user-agent": "doat-video-watch"}; h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r: return json.load(r)


lines = [f"# تقرير المراقبة — {datetime.date.today().isoformat()}", "",
         "للمراجعة فقط: لا شيء يتبدل وحده. النموذج المقترح يُجرَّب على عينة، ثم يُبدَّل في `rooms/config.json` بعد موافقة سامي.", ""]
for room, q in ROOMS.items():
    lines += [f"## {room}", f"المستعمل الآن: `{q['used']}`", ""]
    url = f"https://huggingface.co/api/models?pipeline_tag={q['tag']}&sort=trendingScore&direction=-1&limit=12&full=false"
    if q.get("lang"): url += f"&language={q['lang']}"
    try: models = get(url)
    except Exception as e: lines += [f"- تعذّر الوصول: {type(e).__name__}", ""]; continue
    n = 0
    for m in models:
        mid = m.get("id") or m.get("modelId"); tags = m.get("tags", [])
        lic = next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), "?")
        free = "مفتوح" if lic in OPEN else f"رخصة: {lic}"
        lines.append(f"- [{mid}](https://huggingface.co/{mid}) — إعجابات {m.get('likes', 0)}، تنزيلات {m.get('downloads', 0)}، {free}")
        n += 1
        if n >= 6: break
    lines.append("")
lines += ["## أدوات جديدة في GitHub (آخر 3 أسابيع)", ""]
tok = os.environ.get("GITHUB_TOKEN")
for q in GH:
    try:
        d = get("https://api.github.com/search/repositories?" + urllib.parse.urlencode({"q": f"{q} pushed:>{since}", "sort": "stars", "per_page": 5}),
                {"authorization": f"Bearer {tok}"} if tok else None)
        for r in d.get("items", []):
            lic = (r.get("license") or {}).get("spdx_id") or "?"
            lines.append(f"- [{r['full_name']}]({r['html_url']}) — ⭐ {r['stargazers_count']}، رخصة {lic}: {(r.get('description') or '')[:110]}")
    except Exception as e:
        lines.append(f"- تعذّر البحث «{q}»: {type(e).__name__}")
lines += ["", "> قاعدة: مجاني فقط، صوت الشيخ وحده، لا بشر في الصور، لا نسخ لأي فيديو، الشيخ يوافق قبل النشر."]
os.makedirs("watch", exist_ok=True)
open("watch/REPORT.md", "w").write("\n".join(lines) + "\n")
print("\n".join(lines[:40]))

"""حَكَم الصور (مجاني): يقارن كل صورة مرشّحة بما يجب أن تُظهره اللقطة، ويكشف العيوب (بشر، كتابة، أشياء معلّقة أو مشوّهة).
Gemini يرى الصور (مفتاح مجاني) ← وإلا CLIP مفتوح يخدم داخل GitHub. يعيد درجة 0..10 لكل صورة."""
import base64, io, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm import LOG, _gemini_models, _json_from, _post

_CLIP = None


def _small_jpeg(img_bgr, side=384):
    import cv2
    h, w = img_bgr.shape[:2]; k = side / max(h, w)
    ok, b = cv2.imencode(".jpg", cv2.resize(img_bgr, (int(w * k), int(h * k))), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return b.tobytes()


def gemini_judge(must_show, meaning, images):
    key = os.environ.get("GEMINI_API_KEY")
    if not key: raise RuntimeError("لا مفتاح Gemini")
    parts = [{"text": (
        "You are a strict art director checking candidate images for one shot of a short Islamic reminder video.\n"
        f"The shot must clearly show: {must_show}\nMeaning it should convey: {meaning}\n"
        "For each image (in order, index from 0) give: meaning (0-10; 7 or more when the required subject is clearly visible and fits the mood, "
        "even if the metaphor is simple; 3 or less only when the subject is missing or wrong), "
        "defects (0-10, 10 = severe: floating or cut objects, melted shapes, broken anatomy of objects, clutter, watermark), "
        "people (true if any human, face, hand, silhouette, angel or figure appears), text (true if letters appear), "
        "and fix: a better short English prompt (8-18 words) for a small image model if meaning < 7.\n"
        'Return JSON: {"images": [{"i": 0, "meaning": 0, "defects": 0, "people": false, "text": false, "fix": ""}]}')}]
    for im in images:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(_small_jpeg(im)).decode()}})
    last = None
    models = [m for m in [os.environ.get("GEMINI_JUDGE_MODEL", "")] + list(reversed(_gemini_models(key))) + ["gemini-flash-lite-latest"] if m]
    for model in models[:3]:                      # lite أولًا للحكم: أخف وحصته أكبر
        for k in range(1):
            try:
                body, _ = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                {"contents": [{"role": "user", "parts": parts}],
                                 "generationConfig": {"temperature": .2, "responseMimeType": "application/json"}},
                                {"x-goog-api-key": key}, timeout=180)
                d = json.loads(body)
                text = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought"))
                res = _json_from(text)["images"]
                out = [None] * len(images)
                for r in res:
                    i = int(r.get("i", -1))
                    if 0 <= i < len(images):
                        bad = bool(r.get("people")) or bool(r.get("text"))
                        out[i] = {"score": -1 if bad else float(r.get("meaning", 0)) - .25 * float(r.get("defects", 0)),
                                  "meaning": r.get("meaning"), "defects": r.get("defects"), "people": r.get("people"),
                                  "text": r.get("text"), "fix": str(r.get("fix", ""))[:200], "by": f"gemini:{model}"}
                if any(o is None for o in out): raise RuntimeError("حكم ناقص")
                return out
            except Exception as e:
                last = e; LOG.append(f"judge {model}: {type(e).__name__} {str(e)[:200]}")
                time.sleep(8 if "503" in str(e)[:12] else 2)
    raise RuntimeError(f"Gemini لم يحكم: {last}")


def clip_judge(must_show, images):
    """بديل مفتوح: تشابه CLIP بين النص والصورة، محوّل تقريبًا إلى 0..10."""
    global _CLIP
    import torch
    from PIL import Image
    from transformers import CLIPModel, CLIPProcessor
    if _CLIP is None:
        _CLIP = (CLIPModel.from_pretrained("openai/clip-vit-base-patch32"), CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32"))
    m, p = _CLIP
    pil = [Image.fromarray(im[:, :, ::-1]) for im in images]
    with torch.no_grad():
        x = p(text=[must_show], images=pil, return_tensors="pt", padding=True, truncation=True)
        sims = m(**x).logits_per_image[:, 0].tolist()          # تقريبًا 15..35
    return [{"score": max(0., min(10., (s - 18) / 1.4)), "meaning": None, "by": "clip"} for s in sims]


def judge(must_show, meaning, images):
    try:
        return gemini_judge(must_show, meaning, images)
    except Exception as e:
        LOG.append(f"judge → clip: {str(e)[:160]}")
        try: return clip_judge(must_show, images)
        except Exception as e2:
            LOG.append(f"clip: {type(e2).__name__} {str(e2)[:160]}")
            return [{"score": 5., "by": "none"} for _ in images]

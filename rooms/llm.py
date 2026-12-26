"""مزوّدون مجانيون فقط، بالترتيب، وكل مفتاح من أسرار GitHub (متغيرات البيئة) لا من الكود.
النص: Gemini (GEMINI_API_KEY) ← GitHub Models (GITHUB_TOKEN، مجاني) ← Pollinations (بلا مفتاح).
الصور: Gemini (إن سمح المجاني) ← Hugging Face FLUX (HF_TOKEN) ← Pollinations FLUX (بلا مفتاح).
إن فشل الكل يرجع None، والغرف عندها بديل مرسوم بالكود.  لا Claude هنا."""
import base64, json, os, re, time, urllib.error, urllib.parse, urllib.request

LOG = []
CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")))


def _post(url, payload, headers, timeout=180):
    h = {"content-type": "application/json", "user-agent": "doat-video"}; h.update(headers)
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=h, method="POST")
    import time as _t; t0 = _t.time(); ok = False; code = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ok = True; data = r.read()
            try:
                j_ = json.loads(data); u_ = j_.get("usageMetadata") or j_.get("usage") or {}
                os.environ["LAST_TOKENS"] = str(u_.get("totalTokenCount") or u_.get("total_tokens") or "")
            except Exception: pass
            return data, r.headers.get("content-type", "")
    except urllib.error.HTTPError as e:
        code = e.code; body = e.read()
        if code == 429:      # الحد المجاني كما يقوله المزوّد نفسه في رده
            import re as _re
            q = _re.findall(rb'"quotaId":\s*"([^"]+)"|"quotaValue":\s*"([^"]+)"', body)
            os.environ["LAST_QUOTA"] = ";".join((a or b).decode() for a, b in q)[:300]
        raise RuntimeError(f"HTTP {e.code}: {body[:220]!r}")
    finally:       # عدّاد الاستهلاك: كل نداء لنموذج مجاني يُسجَّل (لقياس الحصة اليومية)
        u = os.environ.get("USAGE_LOG")
        if u:
            try:
                host = url.split("/")[2]; model = url.split("/models/")[1].split(":")[0] if "/models/" in url else ""
                open(u, "a").write(json.dumps({"host": host, "model": model, "ok": ok, "code": code, "sec": round(_t.time() - t0, 1), **({"quota": os.environ.pop("LAST_QUOTA", "")} if code == 429 else {}), **({"tokens": int(os.environ.pop("LAST_TOKENS"))} if os.environ.get("LAST_TOKENS", "").isdigit() else {})}) + "\n")
            except Exception: pass


def _json_from(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m: text = m.group(1)
    a, b = text.find("{"), text.rfind("}")
    return json.loads(text[a:b + 1])


_GMODELS = None
def _gemini_models(key):
    """النماذج المتاحة فعلًا لهذا المفتاح (Google يبدّل الأسماء): flash الأحدث أولًا، بعد ما في الإعدادات."""
    global _GMODELS
    if _GMODELS is None:
        try:
            req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=60) as r: ms = json.load(r).get("models", [])
            names = [m["name"].split("/", 1)[1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
            flash = [n for n in names if "flash" in n and not any(x in n for x in ("image", "tts", "audio", "live", "preview", "exp"))]
            full = sorted([n for n in flash if "lite" not in n], key=lambda n: [int(x) for x in re.findall(r"\d+", n)], reverse=True)[:2]
            lite = sorted([n for n in flash if "lite" in n], key=lambda n: [int(x) for x in re.findall(r"\d+", n)], reverse=True)[:2]
            _GMODELS = full + lite      # الكامل أولًا، ثم lite (أخف ضغطًا وحصته أكبر)
        except Exception as e:
            LOG.append(f"قائمة Gemini: {type(e).__name__}"); _GMODELS = []
    return _GMODELS


REQ = {"n": 0, "cap": 0, "codes": []}
def _gemini_text(system, user, tier="any"):
    """tier: best = نماذج Flash الكاملة فقط (لكتابة السيناريو)؛ lite = Flash-Lite أولًا (للاختيار والفحص، لنوفّر حصة الكامل)."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key: raise RuntimeError("لا مفتاح Gemini")
    seen = set(); order = [os.environ.get("GEMINI_MODEL", ""), CFG["text"].get("gemini_model", ""), "gemini-flash-latest"] + _gemini_models(key)
    if tier == "best": order = [m for m in order if m and "lite" not in m]
    if tier == "lite": order = [m for m in order if m and "lite" in m] + [m for m in order if m and "lite" not in m]
    codes = []
    for model in order:
        if not model or model in seen: continue
        if REQ["cap"] and REQ["n"] >= REQ["cap"]: raise RuntimeError("REQ_CAP: سقف الطلبات لهذه المرحلة")
        seen.add(model); REQ["n"] += 1
        try:
            body, _ = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                            {"systemInstruction": {"parts": [{"text": system}]},
                             "contents": [{"role": "user", "parts": [{"text": user}]}],
                             "generationConfig": {"temperature": .7, "responseMimeType": "application/json"}},
                            {"x-goog-api-key": key}, timeout=420)
            d = json.loads(body)
            cand = d["candidates"][0]
            text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
            if not text.strip(): raise RuntimeError(f"رد فارغ: {cand.get('finishReason')} {str(d.get('promptFeedback', ''))[:120]}")
            return text, f"gemini:{model}"
        except Exception as e:
            codes.append(429 if "HTTP 429" in str(e) else 503 if ("HTTP 503" in str(e) or "timed out" in str(e)) else 0)
            REQ["codes"].append(codes[-1])
            if codes[-1] == 503: time.sleep(int(os.environ.get("WAIT_503", "40")))     # ضغط على Gemini: نصبر قبل النموذج اللي بعده (كل طلب ينقص من الحصة)
            LOG.append(f"gemini {model}: {type(e).__name__} {str(e)[:300]}"); print("Gemini:", LOG[-1][:160], flush=True)
    if codes and all(x == 429 for x in codes): raise RuntimeError("QUOTA_OUT: الحصة اليومية انتهت لهذه النماذج (تتجدد منتصف الليل بتوقيت المحيط الهادئ)")
    raise RuntimeError("Gemini لم يرد")


def _github_text(system, user):
    tok = os.environ.get("GITHUB_TOKEN")
    if not tok: raise RuntimeError("لا GITHUB_TOKEN")
    for model in [os.environ.get("GH_MODEL", ""), CFG["text"].get("github_model", ""), "openai/gpt-4.1-mini", "openai/gpt-4o-mini"]:
        if not model: continue
        try:
            body, _ = _post("https://models.github.ai/inference/chat/completions",
                            {"model": model, "temperature": .7, "response_format": {"type": "json_object"},
                             "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
                            {"authorization": f"Bearer {tok}", "accept": "application/json"})
            try: return json.loads(body)["choices"][0]["message"]["content"], f"github:{model}"
            except Exception: raise RuntimeError(f"رد غير مفهوم: {body[:200]!r}")
        except Exception as e:
            LOG.append(f"github {model}: {type(e).__name__} {str(e)[:120]}")
    raise RuntimeError("GitHub Models لم يرد")


_GROQ_T = []
def _groq_text(system, user, model="openai/gpt-oss-120b"):
    """Groq (مجاني، تجريبي): لا يُستعمل إلا إذا وُجد GROQ_API_KEY وطُلب صراحة (مقارنة). حدوده: 10 طلبات/د، 8000 رمز/د، 100 طلب/يوم لكل نموذج.
    نترك بين النداءات ما يكفي حتى لا نتجاوز 8000 رمز في الدقيقة."""
    key = os.environ.get("GROQ_API_KEY")
    if not key: raise RuntimeError("لا مفتاح Groq")
    now = time.time(); used = sum(n for t_, n in _GROQ_T if now - t_ < 60)
    est = (len(system) + len(user)) // 2 + 2500                     # تقدير تقريبي للرموز (العربية أثقل)
    if used + est > 7600 and _GROQ_T: time.sleep(max(1, 61 - (now - max(t_ for t_, _ in _GROQ_T))))
    if "qwen" in model and _GROQ_T: time.sleep(max(0, 66 - (time.time() - max(t_ for t_, _ in _GROQ_T))))   # qwen: 1000 رمز خروج في الدقيقة (من رد Groq نفسه)
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    try:
        body, _ = _post("https://api.groq.com/openai/v1/chat/completions",
                        {"model": model, "temperature": .7, "response_format": {"type": "json_object"}, "messages": msgs},
                        {"authorization": f"Bearer {key}"}, timeout=240)
    except RuntimeError as e:
        if "json_validate_failed" not in str(e): raise
        _GROQ_T.append((time.time(), est)); time.sleep(8)            # وضع JSON رفض المخرج: نعاود بلا قيد ونقرأ JSON من النص
        body, _ = _post("https://api.groq.com/openai/v1/chat/completions", {"model": model, "temperature": .5, "messages": msgs},
                        {"authorization": f"Bearer {key}"}, timeout=240)
    d = json.loads(body); _GROQ_T.append((time.time(), int((d.get("usage") or {}).get("total_tokens") or est)))
    return d["choices"][0]["message"]["content"], f"groq:{model}"


def _pollinations_text(system, user):
    body, _ = _post("https://text.pollinations.ai/openai",
                    {"model": "openai", "temperature": .7, "response_format": {"type": "json_object"},
                     "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}, {})
    try: return json.loads(body)["choices"][0]["message"]["content"], "pollinations"
    except Exception: raise RuntimeError(f"رد غير مفهوم: {body[:200]!r}")


def probe():
    """فحص سريع لكل مزوّد (للسجل فقط)."""
    rep = {}
    for name, fn in (("gemini", _gemini_text), ("github", _github_text), ("pollinations", _pollinations_text)):
        try: t, who = fn("Reply with JSON only.", 'Return {"ok": true}'); rep[name] = f"يعمل ({who}): {t[:60]}"
        except Exception as e: rep[name] = f"لا: {str(e)[:200]}"
    return rep


def ask_json(system, user, tries=None, tier="any", provider=None):
    """يعيد (dict، اسم المزوّد) أو (None، None). عند ضغط Gemini (503) نصبر عليه: جولات بانتظار متزايد.
    tier="best": Gemini Flash الكامل وحده؛ إذا انتهت حصته اليوم يعيد (None، "QUOTA_OUT") والدرس يستنى الغد (لا كتابة أضعف)."""
    if provider and provider.startswith("groq:"):       # مقارنة فقط: Groq ليس بديلًا للكتابة قبل موافقة سامي
        for k in range(tries or 2):
            try:
                text, who = _groq_text(system, user, provider[5:]); return _json_from(text), who
            except Exception as e:
                LOG.append(f"groq#{k}: {str(e)[:300]}"); print("Groq:", LOG[-1][:200], flush=True); time.sleep(30)
        return None, None
    table = {"gemini": _gemini_text, "github": _github_text, "pollinations": _pollinations_text}
    for fn in [table[n] for n in CFG["text"]["order"] if n in table]:
        if tier == "best" and fn is not _gemini_text: continue
        rounds = tries or (CFG["text"].get("geminiRounds", 4) if fn is _gemini_text else 2)
        REQ["n"] = 0; REQ["codes"] = []; REQ["cap"] = int(os.environ.get("LLM_MAX_REQ", "5"))      # سقف الطلبات لكل سؤال (المحاولات بعد الضغط تنقص من الحصة)
        for k in range(rounds):
            if k and fn is _gemini_text: time.sleep(CFG["text"].get("geminiWait", 60) * k * 2)
            try:
                text, who = fn(system, user, tier) if fn is _gemini_text else fn(system, user)
                return _json_from(text), who
            except Exception as e:
                if "REQ_CAP" in str(e):
                    LOG.append(str(e)[:120])
                    if tier == "best" and REQ["codes"] and all(c == 503 for c in REQ["codes"]): return None, "OVERLOADED"     # ضغط على Gemini، ماشي نهاية الحصة
                    return (None, "QUOTA_OUT") if tier == "best" else (None, None)
                if "QUOTA_OUT" in str(e):
                    LOG.append(str(e)[:200])
                    if tier == "best": return None, "QUOTA_OUT"
                    break
                LOG.append(f"{fn.__name__}#{k}: {type(e).__name__} {str(e)[:300]}")
                print("المزوّد:", LOG[-1][:300], flush=True)
                if "لا " in str(e)[:4]: break
                time.sleep(50 if "FREE_LIMIT" in str(e) else 3)
    return None, None


# ───────── الصور ─────────
def _gemini_image(prompt, w, h):
    key = os.environ.get("GEMINI_API_KEY")
    if not key: raise RuntimeError("لا مفتاح Gemini")
    model = os.environ.get("GEMINI_IMAGE_MODEL", CFG["image"].get("gemini_model", "gemini-2.5-flash-image"))
    body, _ = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    {"contents": [{"parts": [{"text": prompt + " Vertical 9:16 composition."}]}],
                     "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}},
                    {"x-goog-api-key": key}, timeout=240)
    for p in json.loads(body)["candidates"][0]["content"]["parts"]:
        if "inlineData" in p: return base64.b64decode(p["inlineData"]["data"])
    raise RuntimeError("Gemini بلا صورة")


def _hf_image(prompt, w, h):
    tok = os.environ.get("HF_TOKEN")
    if not tok: raise RuntimeError("لا HF_TOKEN")
    body, ct = _post(f"https://router.huggingface.co/hf-inference/models/{CFG['image'].get('hf_model', 'black-forest-labs/FLUX.1-schnell')}",
                     {"inputs": prompt, "parameters": {"width": w, "height": h, "num_inference_steps": 4}},
                     {"authorization": f"Bearer {tok}", "accept": "image/jpeg"}, timeout=240)
    if not ct.startswith("image/"): raise RuntimeError(f"HF: {body[:120]}")
    return body


def _pollinations_image(prompt, w, h, seed=0):
    q = urllib.parse.quote(prompt[:900])
    url = f"https://image.pollinations.ai/prompt/{q}?width={w}&height={h}&model=flux&nologo=true&safe=true&seed={seed}"
    req = urllib.request.Request(url, headers={"user-agent": "doat-video"})
    with urllib.request.urlopen(req, timeout=240) as r:
        if not r.headers.get("content-type", "").startswith("image/"): raise RuntimeError("Pollinations بلا صورة")
        return r.read()


_PIPE = None
def _local_image(prompt, w, h, seed=0):
    """نموذج صور مفتوح يخدم داخل GitHub نفسه (CPU)، بلا مفتاح ولا حد: لا يحبس النظام إن تقفلت خدمة."""
    global _PIPE
    import io, torch
    from diffusers import AutoPipelineForText2Image
    if _PIPE is None:
        torch.set_num_threads(os.cpu_count() or 4)
        _PIPE = AutoPipelineForText2Image.from_pretrained(CFG["image"].get("local_model", "stabilityai/sd-turbo"), torch_dtype=torch.float32)
        _PIPE.set_progress_bar_config(disable=True)
    lw, lh = 512, 896
    g = torch.Generator().manual_seed(seed)
    img = _PIPE(prompt=prompt[:300], num_inference_steps=CFG["image"].get("local_steps", 3), guidance_scale=0.0,
                width=lw, height=lh, generator=g).images[0]
    img = img.resize((w, h), 1)            # LANCZOS
    b = io.BytesIO(); img.save(b, "JPEG", quality=93); return b.getvalue()


def make_image(prompt, w=768, h=1344, seed=0):
    """يعيد (bytes، اسم المزوّد) أو (None، None)."""
    table = {"gemini": _gemini_image, "huggingface": _hf_image, "local": lambda p, a, b: _local_image(p, a, b, seed),
             "pollinations": lambda p, a, b: _pollinations_image(p, a, b, seed)}
    for name in [n for n in CFG["image"]["order"] if n in table]:
        fn = table[name]
        for k in range(2):
            try:
                data = fn(prompt, w, h)
                if data and len(data) > 8000: return data, name
                raise RuntimeError("صورة صغيرة")
            except Exception as e:
                LOG.append(f"image {name}#{k}: {type(e).__name__} {str(e)[:160]}")
                if "لا " in str(e)[:4] or name == "local" or "402" in str(e): break
                time.sleep(4)
    return None, None

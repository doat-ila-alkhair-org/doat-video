"""أدوات مشتركة لغرف «فيديو المعنى»: قراءة الموقع (العامة فقط)، صوت الدرس، Whisper، المحاذاة، أهدأ لحظة.
لا مفاتيح هنا. كل ما يُقرأ هو ما يراه أي زائر للموقع."""
import shutil, json, os, re, subprocess, urllib.request
import numpy as np

SITE = os.environ.get("DOAT_SITE", "https://doat-ila-alkhair.pages.dev").rstrip("/")
DATASET = "Samibenhamadi/doat-ila-alkhair-audio"
PART = 6 * 3600 * 1000
ID = re.compile(r"^[A-Za-z0-9_-]{6,40}$")


def get(url, binary=False, timeout=300, headers=None, data=None, method=None):
    h = {"user-agent": "doat-video"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, data=data, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
    return body if binary else json.loads(body)


def norm(w):
    w = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]", "", w)
    w = re.sub(r"[إأآٱ]", "ا", w).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"[^\u0621-\u064A0-9]", "", w)


def norm_text(t):
    """تطبيع نص كامل كلمة كلمة (norm وحدها تحذف الفراغات، فلا تصلح للبحث بعبارات من عدة كلمات)."""
    return " ".join(x for x in (norm(w) for w in str(t).split()) if x)


def sim(a, b):
    if not a or not b: return 0.
    if a == b: return 1.
    m_, n_ = len(a), len(b); d = list(range(n_ + 1))
    for i in range(1, m_ + 1):
        prev, d[0] = d[0], i
        for j in range(1, n_ + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] != b[j - 1])); prev, d[j] = d[j], cur
    return 1 - d[n_] / max(m_, n_)


def part_audio(cid, part, work):
    """صوت جزء الدرس (6 ساعات لكل جزء) من Hugging Face ثم Archive.org، مرة واحدة لكل جزء."""
    mp3 = os.path.join(work, f"part-{part}.mp3")
    if os.path.exists(mp3): return mp3
    try:
        data = get(f"https://huggingface.co/datasets/{DATASET}/resolve/main/doat-ila-alkhair-{cid}/part-{part}.mp3", True)
    except Exception as e:
        print("Hugging Face:", type(e).__name__, "→ Archive.org")
        data = get(f"https://archive.org/download/doat-ila-alkhair-{cid}/part-{part}.mp3", True)
    open(mp3, "wb").write(data)
    return mp3


def raw_path(out_wav): return out_wav[:-4] + "_raw.wav" if out_wav.endswith(".wav") else out_wav + "_raw.wav"


def cut_clean(mp3, s_ms, e_ms, out_wav):
    """يقص نافذة ويمرّرها على DeepFilterNet (تنظيف خفيف، اختيار سامي 15 ديسمبر) إن وُجد."""
    raw = out_wav + ".raw.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s_ms/1000:.3f}", "-t", f"{(e_ms-s_ms)/1000:.3f}", "-i", mp3,
                    "-ac", "1", "-ar", "48000", raw], check=True)
    shutil.copyfile(raw, raw_path(out_wav))          # نسخة بلا تنظيف: Whisper يسمعها أحسن (التنظيف خلاه يطلع 14/84 على مقطع)
    df = os.environ.get("DOAT_DEEP_FILTER", "")
    try:
        if not df: raise RuntimeError("no deep-filter")
        d = out_wav + ".df"; os.makedirs(d, exist_ok=True)
        subprocess.run([df, "-a", "18", "-o", d, raw], check=True, timeout=300, capture_output=True)
        os.replace(os.path.join(d, os.path.basename(raw)), out_wav)
    except Exception as e:
        print("DeepFilterNet:", type(e).__name__); os.replace(raw, out_wav)
    tmp = out_wav + ".s16.wav"      # صيغة واحدة ثابتة للغرف بعدها
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out_wav, "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", tmp], check=True)
    os.replace(tmp, out_wav)


def pcm16k(wav):
    return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                                        capture_output=True, check=True).stdout, np.float32)


_MODEL = None
def whisper_words(wav, alt=False):
    """alt: محاولة ثانية أبطأ وأثبت (beam 5، تصفية الصمت، حرارة متدرجة) كي الأولى تطلع فارغة أو مخربطة على نافذة."""
    global _MODEL
    from faster_whisper import WhisperModel
    if _MODEL is None:
        _MODEL = WhisperModel(os.environ.get("ASR_MODEL", "medium"), device="cpu", compute_type="int8")
    if alt:
        segs, _ = _MODEL.transcribe(pcm16k(wav), language="ar", vad_filter=True, beam_size=5, temperature=[0.0, 0.2, 0.4],
                                    condition_on_previous_text=False, word_timestamps=True)
    else:
        segs, _ = _MODEL.transcribe(pcm16k(wav), language="ar", vad_filter=False, beam_size=1,
                                    condition_on_previous_text=False, word_timestamps=True)
    return [{"t": int(w.start * 1000), "e": int(w.end * 1000), "w": w.word.strip()} for s in segs for w in (s.words or []) if w.word.strip()]


def align(text, asr):
    """نص الموقع (أدق) + توقيت Whisper. يعيد [{w, t, e}] لكل كلمة من النص، ومن طابق."""
    if not text or not asr: return [], 0
    A = [norm(x) for x in text]; B = [norm(x["w"]) for x in asr]; m_, n_ = len(A), len(B)
    GT, GA = .75, .6
    S = np.zeros((m_ + 1, n_ + 1)); P = np.zeros((m_ + 1, n_ + 1), np.int8)
    for j in range(1, n_ + 1): S[0, j] = S[0, j - 1] + GA; P[0, j] = 2
    for i in range(1, m_ + 1):
        S[i, 0] = S[i - 1, 0] + GT; P[i, 0] = 1
        for j in range(1, n_ + 1):
            s_ = sim(A[i - 1], B[j - 1]); dg = S[i - 1, j - 1] + (1 - s_ if s_ >= .5 else 1.2)
            up, lf = S[i - 1, j] + GT, S[i, j - 1] + GA
            if dg <= up and dg <= lf: S[i, j], P[i, j] = dg, 0
            elif up <= lf: S[i, j], P[i, j] = up, 1
            else: S[i, j], P[i, j] = lf, 2
    match = [None] * m_; i, j = m_, n_
    while i > 0 and j > 0:
        p = P[i, j]
        if p == 0:
            if sim(A[i - 1], B[j - 1]) >= .5: match[i - 1] = j - 1
            i -= 1; j -= 1
        elif p == 1: i -= 1
        else: j -= 1
    matched = sum(1 for x in match if x is not None)
    out = [{"w": text[k], "t": asr[match[k]]["t"] if match[k] is not None else None,
            "e": asr[match[k]]["e"] if match[k] is not None else None} for k in range(m_)]
    known = [k for k in range(m_) if out[k]["t"] is not None]
    if not known: return [], 0
    for k in range(m_):                       # كلمات بلا توقيت: بين جارتيها
        if out[k]["t"] is not None: continue
        a = max([q for q in known if q < k], default=None); b = min([q for q in known if q > k], default=None)
        if a is None: out[k]["t"] = max(0, out[b]["t"] - 320 * (b - k))
        elif b is None: out[k]["t"] = out[a]["e"] + 320 * (k - a - 1)
        else: out[k]["t"] = int(out[a]["e"] + (out[b]["t"] - out[a]["e"]) * (k - a) / (b - a))
        out[k]["e"] = out[k]["t"] + 280
    for k in range(1, m_):
        if out[k]["t"] < out[k - 1]["t"] + 60: out[k]["t"] = out[k - 1]["t"] + 60
        if out[k]["e"] < out[k]["t"] + 80: out[k]["e"] = out[k]["t"] + 80
    return out, matched


def envelope(wav):
    x = pcm16k(wav)
    if not len(x): return np.zeros(1)
    fr = 160
    return np.sqrt(np.convolve(x * x, np.ones(fr) / fr, "same"))[::fr]      # كل 10 ms


def quiet_near(env, ms, before, after):
    """أهدأ لحظة قرب ms (بين كلمتين)، حتى لا تُقطع كلمة الشيخ."""
    a, b = max(0, int((ms - before) / 10)), min(len(env) - 1, int((ms + after) / 10))
    if b <= a: return ms
    sm = np.convolve(env[a:b + 1], np.ones(5) / 5, "same")
    return int((a + int(np.argmin(sm))) * 10)


PROPHET = re.compile(r"النبي|الرسول|رسول الله|صلى الله عليه|الصحابه|الصحابي|رضي الله|نبينا|عليه السلام")

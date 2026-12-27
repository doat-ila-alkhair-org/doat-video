#!/usr/bin/env bash
# «فيديو الموشن»: فائدة واحدة من كلام الشيخ تُشرح بفضاء من نور: أشخاص من نور وقلوب جواهر، كاميرا تغوص وتبتعد. مجاني، بلا Claude.
#   ./make_motion.sh <contentId|auto> <itemId|auto> <work> <out> [keyframes|full|stills]
# كل شيء آلي: اختيار الدرس (auto) والفائدة والمقطع (Gemini)، توقيت الكلمات، السيناريو (Gemini + مدقق)، الرسم، الفحص بلا صوت.
# إذا ما نجح أي سيناريو: لا فيديو، ويُسجَّل الفشل. لا رجوع لأي أسلوب قديم.
set -euo pipefail
CID="$1"; IID="$2"; WORK="$3"; OUT="$4"; MODE="${5:-full}"
mkdir -p "$WORK" "$OUT"; export USAGE_LOG="$PWD/$WORK/usage.jsonl"; [ -n "${UNCLEAR_DONE:-}" ] || : > "$USAGE_LOG"     # إعادة البلوك: نحسبو كل النداءات
T0=$(date +%s); lap(){ echo "$1 $(( $(date +%s) - T0 ))" >> "$WORK/times.txt"; }
RESUME=$(ls -d state/resume/*/ 2>/dev/null | head -1 || true)
if [ "$CID" = "auto" ] && [ -n "$RESUME" ]; then                 # درس بقي في الانتظار: نكمّلوه من آخر مرحلة تمّت (ما نعاودوش اللي خلص)
  CANDS=$(basename "$RESUME"); cp "$RESUME"*.json "$WORK"/ 2>/dev/null || true; echo "نكمّل الدرس المنتظر: $CANDS"
elif [ "$CID" = "auto" ]; then CANDS=$(python3 rooms/discover.py "$WORK"); else CANDS="$CID"; fi
save_resume(){ mkdir -p "state/resume/$CID"; for f in choice.json storyboard.json; do [ -f "$WORK/$f" ] && cp "$WORK/$f" "state/resume/$CID/"; done; true; }
stills_ok(){ python3 - "$OUT/silent_check_stills.json" <<'PY'
import json, sys
try: d = json.load(open(sys.argv[1]))
except Exception: sys.exit(2)
if d.get("score") is None: sys.exit(2)                       # لا مراجعة
ms = d.get("meaning_shown")
sys.exit(0 if float(d["score"]) >= 6 and (ms is None or ms >= .6) else 1)
PY
}
PT=0; OK_STILLS=""
while :; do                                                      # حتى 3 فوائد، ولكل وحدة حتى 3 سيناريوهات
  PT=$((PT+1)); OKL=""
  for CID in $CANDS; do                                          # درس ما يصلحش (صوت ناقص، لا فائدة): نجرب اللي بعده
    echo "الدرس: $CID"
    python3 rooms/listen.py "$CID" "$IID" "$WORK" || continue; lap listen
    for TB in 1 2 3; do                                          # الصوت ما وافقش التفريغ: نجربو فائدة أخرى من نفس الدرس (حتى 3)
      [ -f "$WORK/choice.json" ] || python3 rooms/motion/storyboard.py "$WORK" choose || { rm -f "$WORK/choice.json"; break; }; lap choose
      if python3 rooms/script.py "$WORK"; then OKL=1; lap timing; break; fi   # توقيت كل كلمة من choice.json
      [ "$IID" != "auto" ] && break
      BID=$(python3 -c "import json;print(json.load(open('$WORK/choice.json')).get('benefitId') or '')" 2>/dev/null || true)
      echo "الصوت ما وافقش: نجرب فائدة أخرى (تركنا $BID)"; export CHOOSE_AVOID="${CHOOSE_AVOID:-},$BID"; rm -f "$WORK/choice.json" "$WORK/story.json"
    done
    [ -n "$OKL" ] && break
    [ "$CANDS" = "$CID" ] && break; rm -f "$WORK/choice.json"
  done
  [ -n "$OKL" ] || { lap no_lesson; echo "لا درس صالح: لا فيديو"; exit 3; }
  SEEDED=""; [ -f "$WORK/storyboard.json" ] && SEEDED=1
  export SB_FIX="${SB_FIX_INIT:-}" SB_PREV="${SB_PREV_INIT:-}"; unset SB_FIX_INIT SB_PREV_INIT
  for SBT in 1 2 3; do
    if [ ! -f "$WORK/storyboard.json" ]; then
      set +e; python3 rooms/motion/storyboard.py "$WORK" write; RC=$?; set -e
      if [ $RC -eq 5 ]; then lap queued; save_resume; echo "حصة النموذج الجيد انتهت (أو Gemini مضغوط): الدرس يستنى، ونكمّل من هنا"; exit 5; fi
      if [ $RC -ne 0 ]; then lap storyboard_failed; break; fi
    fi
    lap storyboard
    python3 rooms/motion/render.py "$WORK" "$OUT" --stills; lap stills   # 6 لقطات + فحص التخطيط (تغطية رأس، خروج من الصورة)
    if ! python3 -c "import json,sys;sys.exit(0 if json.load(open('$OUT/layout_qa.json'))['ok'] else 1)"; then
      lap layout_failed; echo "فحص التخطيط فشل"; [ -n "$SEEDED" ] && exit 4
      export SB_FIX="layout: $(python3 -c "import json;print('; '.join(json.load(open('$OUT/layout_qa.json'))['errors'])[:400])")"
      export SB_PREV="$(cat "$WORK/storyboard.json")"; rm -f "$WORK/storyboard.json"; continue
    fi
    python3 rooms/story_check.py "$WORK" "$OUT" || true; lap check_stills  # قاعدة سامي أولًا: هل كل لقطة تبيّن معناها؟
    cp "$OUT/silent_check.json" "$OUT/silent_check_stills.json" 2>/dev/null || true
    set +e; stills_ok; SR=$?; set -e
    if [ $SR -eq 0 ] || [ -n "$SEEDED" ]; then OK_STILLS=1; break; fi
    if [ $SR -eq 2 ]; then echo "الفاحص ما ردّش: لا حكم"; break; fi
    echo "اللقطات ما بيّنتش المعنى: نعاود كتابة السيناريو بملاحظات الفاحص ($SBT)"
    export SB_FIX="$(python3 rooms/motion/clean_notes.py "$OUT/silent_check_stills.json")"     # ملاحظات الفاحص بلا أي طلب لرسم شخص تاريخي أو ديني
    export SB_PREV="$(cat "$WORK/storyboard.json")"; cp "$WORK/storyboard.json" "$WORK/storyboard_rejected_${PT}_${SBT}.json"; rm -f "$WORK/storyboard.json"
  done
  if [ -n "$OK_STILLS" ] || [ -n "$SEEDED" ] || [ $PT -ge 3 ] || [ "$IID" != "auto" ]; then break; fi      # حتى 3 فوائد من نفس الدرس
  BID=$(python3 -c "import json;print(json.load(open('$WORK/choice.json')).get('benefitId') or '')")
  echo "نجرب فائدة أخرى من نفس الدرس (تركنا $BID)"; export CHOOSE_AVOID="${CHOOSE_AVOID:-},$BID"
  rm -f "$WORK/choice.json" "$WORK/story.json" "$WORK/storyboard.json"; CANDS="$CID"
done
if [ -z "$OK_STILLS" ]; then export STILLS_FAILED=1; echo "اللقطات ما نجحتش في الفحص: لا فيديو كامل"; MODE_RUN="none"; else MODE_RUN="$MODE"; fi
if [ "$MODE_RUN" = "stills" ] || [ "$MODE_RUN" = "none" ]; then V=""
elif [ "$MODE_RUN" = "keyframes" ]; then
  A=$(python3 -c "import json;print(json.load(open('$WORK/storyboard.json')).get('clip',[2.5,14.5])[0])")
  B=$(python3 -c "import json;print(json.load(open('$WORK/storyboard.json')).get('clip',[2.5,14.5])[1])")
  python3 rooms/motion/render.py "$WORK" "$OUT" --clip "$A" "$B"; V="$OUT/clip.mp4"
else
  python3 rooms/motion/render.py "$WORK" "$OUT"; V="$OUT/video.mp4"
fi
lap render
if [ -n "$V" ]; then
  DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$V")
  mkdir -p "$OUT/vcheck"; for k in $(seq 0 13); do ffmpeg -v error -y -ss $(python3 -c "print(round(($DUR-.3)*($k+.5)/14,2))") -i "$V" -frames:v 1 "$OUT/vcheck/key_$(printf %02d $k).jpg"; done
  python3 rooms/motion/unclear.py expect "$WORK" "$V" "$OUT/vcheck" || true
  python3 rooms/story_check.py "$WORK" "$OUT/vcheck" || true; lap check_video
  BOTH=""; if [ "$MODE_RUN" = "full" ]; then python3 rooms/motion/unclear.py check "$WORK" "$OUT" || true
    BOTH=$(python3 -c "import json;print(json.load(open('$OUT/unclear.json')).get('note',''))" 2>/dev/null || true); fi
  if [ -n "$BOTH" ] && [ -z "${UNCLEAR_DONE:-}" ]; then      # معنى ما يبانش في الفحصين: إعادة كتابة وحدة في هذا التشغيل، وما يترفع والو
    echo "البلوك: $BOTH"; rm -rf "$OUT/first_try"; mkdir -p "$OUT/first_try"; cp -r "$OUT/vcheck" "$OUT"/silent_check_stills.json "$OUT"/unclear.json "$OUT/first_try/" 2>/dev/null || true
    cp "$WORK/storyboard.json" "$WORK/storyboard_unclear.json"; rm -f "$V" "$WORK/storyboard.json"; lap unclear_rewrite
    exec env UNCLEAR_DONE=1 SB_FIX_INIT="$BOTH" SB_PREV_INIT="$(cat "$WORK/storyboard_unclear.json")" "$0" "$CID" "$IID" "$WORK" "$OUT" "$MODE"
  fi
  if [ -n "$BOTH" ]; then echo "البلوك مرة ثانية: الفيديو ما يمرّش"; fi
  if [ "$MODE_RUN" = "full" ] && [ -z "$BOTH" ] && python3 -c "import json,sys; d=json.load(open('$OUT/vcheck/silent_check.json')); sys.exit(0 if float(d.get('score') or 0) >= 7 else 1)" 2>/dev/null; then
    python3 rooms/motion/baseline.py compare "$WORK" "$OUT" || true; lap compare_baseline      # البوابة الثانية: خير من آخر فيديو مقبول؟
  fi
fi
OUT_DIR="$OUT" python3 - "$WORK" "$CID" "$MODE" <<'P'
import json, os, sys
w, cid, mode = sys.argv[1:4]
u = [json.loads(l) for l in open(os.path.join(w, "usage.jsonl")) if l.strip()]
t = dict(l.split() for l in open(os.path.join(w, "times.txt")))
m = {"contentId": cid, "mode": mode, "model_calls": len(u), "model_calls_ok": sum(1 for x in u if x["ok"]),
     "by_host": {h: sum(1 for x in u if x["host"] == h) for h in {x["host"] for x in u}}, "model_sec": round(sum(x["sec"] for x in u)),
     "codes": sorted({x["code"] for x in u if x["code"]}), "times_sec": {k: int(v) for k, v in t.items()}}
def j(p):
    try: return json.load(open(p))
    except Exception: return {}
out = os.environ.get("OUT_DIR", "")
vs = j(os.path.join(out, "silent_check_stills.json")); vv = j(os.path.join(out, "vcheck", "silent_check.json")) if mode == "full" else vs
lay = j(os.path.join(out, "layout_qa.json"))
score = vv.get("score") if vs.get("score") is not None else None          # لا مراجعة على اللقطات = لا حكم
dp = max(vv.get("distinct_pictures") or 0, vs.get("distinct_pictures") or 0)
if os.environ.get("STILLS_FAILED"): score = None
m["verdict"] = {"judge": score, "reason": "stills failed the silent check after rewrites; no full video" if os.environ.get("STILLS_FAILED") else "", "judge_stills": vs.get("score"), "distinct_pictures": dp, "meaning_shown": vs.get("meaning_shown"), "layout_ok": lay.get("ok"),
                "pass": bool(score is not None and float(score) >= 7 and dp >= 3 and lay.get("ok"))}
bc = j(os.path.join(out, "baseline_compare.json"))
gate2 = bc.get("better") is True or bc.get("reason") == "no baseline yet"          # قاعدة سامي: ما يتنشر غير إذا ماشي أضعف من آخر فيديو مقبول
m["verdict"].update({"baseline": {k: bc.get(k) for k in ("total_a", "total_b", "a", "b", "repeats_a", "verdict", "why", "better", "reason", "baseline")}, "better_than_last": gate2})
if m["verdict"]["pass"] and not gate2: m["verdict"]["pass"] = False; m["verdict"]["reason"] = "weaker than the last approved video, or the comparison could not run"
uc = j(os.path.join(out, "unclear.json")); m["verdict"]["unclear_both"] = uc.get("both", []); m["verdict"]["unclear_rewrite"] = bool(os.environ.get("UNCLEAR_DONE"))
if uc.get("both"): m["verdict"]["pass"] = False; m["verdict"]["reason"] = "a beat is unclear in both the stills check and the video check (after one rewrite)"
json.dump(m, open(os.path.join(w, "metrics.json"), "w"), indent=1); print("الأرقام:", json.dumps(m, ensure_ascii=False))
sb = json.load(open(os.path.join(w, "storyboard.json"))); ch = json.load(open(os.path.join(w, "choice.json")))
rec = {"contentId": cid, "benefitId": ch.get("benefitId"), "benefit": ch.get("title", ""), "idea": sb.get("idea", ""), "cast": sb.get("cast"),
       "distraction": sb.get("distraction", "phones"), "meanings": sorted({b["meaning"] for b in sb["beats"]})}
p = "state/ideas.json"; I = json.load(open(p)) if os.path.exists(p) else []
import shutil
if m["verdict"].get("pass"): shutil.rmtree(os.path.join("state", "resume", cid), ignore_errors=True)      # الدرس يبقى في الانتظار حتى يخرج منه فيديو ناجح
if mode == "full" and m["verdict"].get("pass"): I.append(rec); json.dump(I, open(p, "w"), ensure_ascii=False, indent=1)     # سجل الأفكار: غير الفيديوهات اللي نجحت (الفاشلة ما تمنعش نعاودو نفس الدرس)
json.dump(rec, open(os.path.join(w, "idea.json"), "w"), ensure_ascii=False, indent=1)
P

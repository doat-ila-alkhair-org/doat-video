#!/usr/bin/env bash
# «فيديو القصة»: فائدة واحدة من كلام الشيخ تُشرح بقصة شخصيات مسطحة بلا وجوه، كل فعل في وقت كلمته. مجاني، بلا Claude.
#   ./make_story.sh <contentId> <itemId|auto> <work> <out> [keyframes]
set -euo pipefail
CID="$1"; IID="$2"; WORK="$3"; OUT="$4"; MODE="${5:-full}"
mkdir -p "$WORK" "$OUT"
python3 rooms/listen.py  "$CID" "$IID" "$WORK"          # ١ الاستماع
python3 rooms/story.py   "$WORK"                         # ٢ الفائدة والسيناريو (مدقق بالكود)
python3 rooms/script.py  "$WORK"                         # ٣ توقيت كل كلمة
python3 rooms/animate.py "$WORK" "$OUT" --keyframes      # لقطات ثابتة
if ! python3 rooms/story_check.py "$WORK" "$OUT"; then   # ٤ القصة بلا صوت: إن لم تُفهم يُعاد السيناريو مرة بملاحظة النموذج
  FIX=$(python3 -c "import json;d=json.load(open('$OUT/silent_check.json'));print((d.get('fix') or '')+' | confusing: '+'; '.join(d.get('confusing') or []))")
  cp "$OUT/silent_check.json" "$OUT/silent_check_1.json"; cp "$WORK/scenario.json" "$WORK/scenario_1.json"
  python3 rooms/story.py "$WORK" --fix "$FIX"
  python3 rooms/animate.py "$WORK" "$OUT" --keyframes
  python3 rooms/story_check.py "$WORK" "$OUT" || true
  # نحتفظ بالأحسن من الزوج (الإصلاح قد يخرج أضعف)
  if python3 -c "import json,sys;a=json.load(open('$OUT/silent_check_1.json')).get('score') or 0;b=json.load(open('$OUT/silent_check.json')).get('score') or 0;sys.exit(0 if float(a)>float(b) else 1)"; then
    echo "السيناريو الأول أوضح: نرجع له"
    cp "$WORK/scenario_1.json" "$WORK/scenario.json"; cp "$OUT/silent_check_1.json" "$OUT/silent_check.json"
    rm -f "$OUT"/key_*.jpg "$OUT"/still_*.jpg; python3 rooms/animate.py "$WORK" "$OUT" --keyframes
  fi
fi
if [ "$MODE" = "keyframes" ]; then
  python3 rooms/animate.py "$WORK" "$OUT" --clip auto    # مقطع قصير: الملهي حتى لحظة التحول
  exit 0
fi
python3 rooms/animate.py "$WORK" "$OUT"                  # ٥ التركيب
python3 rooms/review.py  "$WORK" "$OUT"                  # ٦ المراجعة

#!/usr/bin/env bash
# «فيديو الموشن»: فائدة واحدة من كلام الشيخ تُشرح بفضاء من نور: أشخاص من نور وقلوب جواهر، كاميرا تغوص وتبتعد. مجاني، بلا Claude.
#   ./make_motion.sh <contentId> <itemId|auto> <work> <out> [keyframes|full]
set -euo pipefail
CID="$1"; IID="$2"; WORK="$3"; OUT="$4"; MODE="${5:-full}"
mkdir -p "$WORK" "$OUT"
python3 rooms/listen.py  "$CID" "$IID" "$WORK"
python3 rooms/script.py  "$WORK"                                   # توقيت كل كلمة من choice.json
python3 rooms/motion/render.py "$WORK" "$OUT" --stills             # 6 لقطات
python3 rooms/story_check.py "$WORK" "$OUT" || true                # فحص بلا صوت على اللقطات
cp "$OUT/silent_check.json" "$OUT/silent_check_stills.json" 2>/dev/null || true
if [ "$MODE" = "keyframes" ]; then
  A=$(python3 -c "import json;print(json.load(open('$WORK/storyboard.json')).get('clip',[2.5,14.5])[0])")
  B=$(python3 -c "import json;print(json.load(open('$WORK/storyboard.json')).get('clip',[2.5,14.5])[1])")
  S=$(date +%s); python3 rooms/motion/render.py "$WORK" "$OUT" --clip "$A" "$B"; echo "وقت رسم المقطع: $(( $(date +%s) - S )) ث"
  V="$OUT/clip.mp4"
else
  S=$(date +%s); python3 rooms/motion/render.py "$WORK" "$OUT"; echo "وقت رسم الفيديو: $(( $(date +%s) - S )) ث"
  V="$OUT/video.mp4"
fi
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$V")
mkdir -p "$OUT/vcheck"; for k in $(seq 0 13); do ffmpeg -v error -y -ss $(python3 -c "print(round(($DUR-.3)*($k+.5)/14,2))") -i "$V" -frames:v 1 "$OUT/vcheck/key_$(printf %02d $k).jpg"; done
python3 rooms/story_check.py "$WORK" "$OUT/vcheck" || true          # فحص بلا صوت على المقطع نفسه

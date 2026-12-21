#!/usr/bin/env bash
# «فيديو المعنى»: كل جملة قوية من كلام الشيخ تصير مشهدًا من معناها. ست غرف، كلها مجانية، بلا Claude.
#   ./make_meaning.sh <contentId> <itemId|auto> <work> <out>
# النتيجة: out/video.mp4 و out/cover.jpg و out/still_*.jpg و out/review.json (والمراجعة تمنع الإرسال إن وجدت خللًا)
set -euo pipefail
CID="$1"; IID="$2"; WORK="$3"; OUT="$4"
mkdir -p "$WORK" "$OUT"
python3 rooms/listen.py   "$CID" "$IID" "$WORK"     # ١ الاستماع
python3 rooms/choose.py   "$WORK"                   # ٢ الاختيار (الجمل والاستعارات)
python3 rooms/script.py   "$WORK"                   # ٣ السيناريو (توقيت الكلمات، القص، الترتيب)
python3 rooms/scenes.py   "$WORK"                   # ٤ المشاهد
python3 rooms/assemble.py "$WORK" "$OUT" --stills   # صور المعاينة أولًا
python3 rooms/assemble.py "$WORK" "$OUT"            # ٥ التركيب
python3 rooms/review.py   "$WORK" "$OUT"            # ٦ المراجعة

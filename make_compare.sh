#!/usr/bin/env bash
# مقارنة كتّاب السيناريو على نفس المقطع من كلام الشيخ: Gemini (أحسن Flash) و Groq (نموذجين). للمراجعة فقط، لا فيديو.
#   ./make_compare.sh <contentId> <itemId> <work> <out>     (work فيه choice.json من البذرة)
set -uo pipefail
CID="$1"; IID="$2"; WORK="$3"; OUT="$4"; mkdir -p "$WORK" "$OUT"
python3 rooms/listen.py "$CID" "$IID" "$WORK" || exit 1
[ -f "$WORK/choice.json" ] || python3 rooms/motion/storyboard.py "$WORK" choose || exit 1
python3 rooms/script.py "$WORK" || exit 1
rm -f "$WORK/storyboard.json"
for P in ${COMPARE_WRITERS:-gemini groq:openai/gpt-oss-120b groq:qwen/qwen3.8-27b}; do
  N=$(echo "$P" | tr ':/' '__'); echo "=== الكاتب: $P ==="
  if [ "$P" != "gemini" ] && [ -z "${GROQ_API_KEY:-}" ]; then echo "لا مفتاح Groq: نتجاوز"; continue; fi
  PROV=""; [ "$P" != "gemini" ] && PROV="$P"
  USAGE_LOG="$PWD/$WORK/usage_$N.jsonl" SB_OUT="sb_$N.json" SB_IGNORE_IDEAS=1 SB_NO_REVIEW=1 SB_PROVIDER="$PROV" SB_TRIES=4 \
    python3 rooms/motion/storyboard.py "$WORK" write; echo "رمز الخروج: $?"
  USAGE_LOG="$PWD/$WORK/usage_$N.jsonl" python3 rooms/motion/gloss.py "$WORK" "$P" "gloss_$N.json" || true
done
python3 rooms/motion/compare.py "$WORK" "$OUT"

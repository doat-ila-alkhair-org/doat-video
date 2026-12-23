"""فهم الدارجة: نفس النموذج يعيد كتابة كلام الشيخ عبارة عبارة بالفصحى وبالإنجليزية (نداء منفصل عن كتابة السيناريو)، ليراجعه إنسان.
python3 rooms/motion/gloss.py <work> <provider: gemini | groq:model> <out.json>"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from llm import ask_json
work, prov, outp = sys.argv[1:4]
st = json.load(open(os.path.join(work, "story.json"))); quote = " ".join(w["w"] for s in st["sentences"] for w in s["words"])
SYS = "You are an expert in Algerian Arabic (Darija) and Modern Standard Arabic. Return JSON only."
USER = f"""These are a sheikh's spoken words in Algerian Arabic: {quote}
Split them into short phrases in order, covering everything. For each phrase give the same meaning in Modern Standard Arabic and in English.
JSON: {{"gloss": [{{"phrase": "copied exactly", "msa": "...", "meaning_en": "..."}}]}}"""
res, who = ask_json(SYS, USER, tier="best", provider=None if prov == "gemini" else prov)
json.dump({"provider": who, "gloss": (res or {}).get("gloss", [])}, open(os.path.join(work, outp), "w"), ensure_ascii=False, indent=1)
print("الشرح:", who, len((res or {}).get("gloss", [])), "عبارة")

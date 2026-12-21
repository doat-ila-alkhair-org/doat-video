"""مكتب الصنع: يختار التركيبة، يرسم، يراجع، ويصلح ويعيد الرسم مرتين على الأكثر. لا يصل الشيخ إلا السليم.

python3 make.py work/story.json work/out state/styles.json SEED
"""
import json, os, shutil, subprocess, sys
from style import pick

story_path, out, hist_path, seed = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
try: history = json.load(open(hist_path))
except FileNotFoundError: history = []
st = json.load(open(story_path))
st["style"] = pick(history, seed, bool(st.get("noPeople")))
for attempt in range(3):
    json.dump(st, open(story_path, "w"), ensure_ascii=False, indent=1)
    print(f"— الرسم {attempt + 1}:", json.dumps(st["style"], ensure_ascii=False), json.dumps(st.get("fix", {})))
    if os.path.isdir(out): shutil.rmtree(out)
    env = dict(os.environ, X264_CRF=str(st.get("fix", {}).get("crf", 18)))
    subprocess.run([sys.executable, "render.py", story_path, out], check=True, env=env)
    r = subprocess.run([sys.executable, "review.py", out, story_path, hist_path])
    rv = json.load(open(os.path.join(out, "review.json")))
    if r.returncode == 0: print("سليم، يُرسل"); sys.exit(0)
    fx = rv["fixes"]
    if fx.get("fatal"): break
    st.setdefault("fix", {})
    for k in ("textScale", "keyY", "crf"):
        if k in fx: st["fix"][k] = fx[k]
    if "toMs" in fx: st["main"]["toMs"] = fx["toMs"]
    if "fromMs" in fx: st["main"]["fromMs"] = fx["fromMs"]
    if "backdrop" in fx: st["style"]["backdrop"] = fx["backdrop"]
    if fx.get("restyle"): st["style"] = pick(history, seed + "x" + str(attempt), bool(st.get("noPeople")))
print("لم ينجح الفيديو في المراجعة: لا يُرسل للشيخ"); sys.exit(1)

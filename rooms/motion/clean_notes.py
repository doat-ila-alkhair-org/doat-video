"""ينظف ملاحظات الفاحص قبل ما توصل لكاتب السيناريو: كل جملة تطلب رسم شخص تاريخي أو ديني، أو ملامح، أو رموز من التاريخ، تُحذف.
منع تصوير النبي ﷺ والصحابة والأنبياء والملائكة والشخصيات التاريخية يغلب أي ملاحظة."""
import json, re, sys
BAN = re.compile(r"histor|pharaoh|nimrod|prophet|companion|messenger|moses|abraham|ibrahim|musa|jesus|angel|religious figure|king|ruler|crown|throne|"
                 r"silhouette.*(distinguish|specific|character)|depict|portray|face|facial|costume|robe|turban|era|ancient|egypt|"
                 r"فرعون|النمرود|نبي|رسول|صحاب|ملك|ملائك|تاريخ", re.I)
d = json.load(open(sys.argv[1]))
txt = " ".join([str(d.get("weakest", "")), str(d.get("fix", ""))] + [str(x) for x in d.get("confusing") or []])
keep = [x.strip() for x in re.split(r"(?<=[.!?؛])\s+", txt) if x.strip() and not BAN.search(x)]
print((" ".join(keep)[:600] + " Never depict a historical or religious person; figures are ordinary people of today, and every picture comes only from the motion library.").strip())

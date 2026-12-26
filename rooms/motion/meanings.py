"""مكتبة معاني الحركة (طريق الموشن): كل معنى في كلام الشيخ له حركة تُرى. السيناريو لا يستعمل إلا ما هنا.
العالم: فضاء أخضر عميق، والنقطة الذهبية (المعيّن) هي الفكرة. لا أشخاص مرسومين؛ «الأشخاص» أنوار.
كل معنى: (الشرح للنموذج، يحتاج هدفًا؟)"""
MEANINGS = {
    "appear":     ("a light appears out of the dark (subject: child|parent|idea)", False),
    "connect":    ("a golden thread links two lights (subject→target)", True),
    "distract":   ("cold sparks (screens) swarm around a light and pull it away", False),
    "thin":       ("the thread between two lights stretches, thins and flickers", True),
    "break_free": ("a light shakes off what surrounds it; the sparks scatter outward", False),
    "approach":   ("a light travels to another light and stays close", True),
    "pulse":      ("light travels along the thread from subject to target (giving, helping)", True),
    "dive":       ("the camera dives toward a light", False),
    "pull_out":   ("the camera pulls far out: many pairs of lights, some threads lit, many dim (society, 'many people')", False),
    "dim":        ("a light dims and shrinks (neglect, sadness)", False),
    "feed_shell": ("grains fill only the OUTER shell of a light while its core stays dark (only the outward needs)", False),
    "ignite":     ("the core of a light ignites from inside, rays burst (the heart is reformed)", False),
    "guard":      ("dark specks (trials) circle, and a ring of light keeps them out", False),
    "hold":       ("everything settles and glows (ending)", False),
    "plant":      ("a seed of light is planted in the ground of light (a deed, a word, a start)", False),
    "grow":       ("the seed grows into a tree of light with golden leaves (reward, growth, lasting good)", False),
    "wither":     ("the tree dims and its leaves fall (a deed spoiled, neglect, sin)", False),
    # ── محطات: كل واحدة مكان آخر في الفضاء، والكاميرا تسافر لها (صورة مختلفة) ──
    "path_split": ("a road of light forks; a small figure walks up and takes the lit road while the dark one fades (choice, guidance, the right way)", False),
    "scale":      ("a balance: grains of light fall into one pan and it tips down (deeds weighed, justice, reward)", False),
    "door_open":  ("a tall door of light opens and warm light floods out onto a small figure walking in (repentance accepted, mercy, opportunity)", False),
    "door_close": ("a door of light closes and its light narrows to nothing (a missed chance, a deadline, too late)", False),
    "lamp":       ("one figure carries a small flame and passes it to another, whose heart lights (teaching, passing on knowledge, advice)", False),
    "wall":       ("golden bricks rise one by one into a wall that shields a small figure from dark specks (building habits, patience, protection)", False),
    "rain":       ("rain falls on dry cracked ground; the cracks heal and sprouts of light rise (mercy, revival, the Quran reviving hearts)", False),
    "chain_break":("a figure is bound by a chain; the links crack and fall, and the figure stands straight and lights (freedom from a sin or a habit)", False),
    "mirror":     ("a figure faces a mirror; the reflection shows its heart, dim at first, then lit (self-reflection, self-accounting, sincerity)", False),
    "crowd_spread": ("a crowd of dim figures; one lights, and the light spreads from person to person (good example, influence, calling others to good)", False),
    # ── أشياء يومية (ناس عاديين من اليوم، بلا ملامح، بلا كتابة مقروءة) ──
    "meal":        ("two people sit on the floor around a plate of food and two cups and reach to eat (food and drink, provision, hospitality)", False),
    "circle":      ("people sit in a circle on the floor; a soft light in the middle grows and reaches them (a study circle, gathering for knowledge or remembrance, family sitting together)", False),
    "read":        ("a person sits reading an open book with blank pages; light rises from the book to the heart (learning, reading, knowledge)", False),
    "dua":         ("a person stands and raises both hands in supplication; light comes down from above to the heart (dua, asking Allah)", False),
    "pray":        ("a person prays on a prayer mat, moving through standing, bowing, prostrating and sitting (salah, worship); with subject b the child prays alone, with subject a and a child in the cast the child prays beside and copies", False),
    "phone_scene": ("a person sits with head bent over a glowing phone while notifications pile up (screens, distraction, wasted time)", False),
    "clock":       ("a big clock whose hands spin fast while a small person waits below (time passing, the years going, a deadline)", False),
    "dawn":        ("a bedroom before dawn: the window slowly brightens and a person gets up from bed and stands (waking for fajr, a new start, rising early)", False),
    "doorway":     ("a family house: the door opens, warm light comes out, and a person walks home (ONLY when the words speak of home, the house, family or returning)", False),
    "imitate":     ("an adult and a child pray side by side on prayer mats; the child copies each movement a moment later (children imitate parents, setting an example)", False),
    "tongue":      ("people sit at home; one starts talking about someone absent and dark specks rise from him; the adult answers with good words, light spreads from his heart, the specks fade, and the child watching lights up (guarding the tongue, no backbiting, clean speech, not speaking ill of people)", False),
    "show":        ("an adult waters a small plant while a child watches beside him; then the child waters his own plant the same way and both plants grow (doing it in front of them, teaching by doing, act and the child follows)", False),
    "tell":        ("an adult talks to a child: arcs of words go out from the adult and fade before they reach him; the child stays the same, heart dim (telling without doing, words alone, advice that changes nothing)", False),
}
STATIONS = ["meal", "circle", "read", "dua", "pray", "phone_scene", "clock", "dawn", "doorway", "imitate", "tell", "tongue", "show", "path_split", "scale", "door_open", "door_close", "lamp", "wall", "rain", "chain_break", "mirror", "crowd_spread"]
STATION_OF = {m: ("door" if m in ("door_open", "door_close") else m) for m in STATIONS}
# مجموعات الصورة: الفيديو لازم يمر على 3 مجموعات مختلفة على الأقل (مكان أو حجم أو موضوع مختلف)
GROUP = {**{m: "people" for m in ("appear", "connect", "distract", "thin", "break_free", "approach", "pulse", "dim", "guard", "hold")},
         **{m: "inside" for m in ("dive", "feed_shell", "ignite")}, "pull_out": "society",
         **{m: "growth" for m in ("plant", "grow", "wither")}, **{m: "st_" + STATION_OF[m] for m in STATIONS}}
# الشخصان: a (الكبير، على اليسار) و b (الأصغر، على اليمين). أدوارهما تختار الطول والشكل.
SUBJECTS = ["a", "b", "idea"]
ALIASES = {"parent": "a", "child": "b"}
ROLES = {"adult": 640, "elder": 600, "woman": 600, "youth": 540, "child": 400}
DISTRACTIONS = ["phones", "coins", "shadows"]      # ما يجرّ الشخص: هواتف، مال، ظلال (شهوات، غفلة)

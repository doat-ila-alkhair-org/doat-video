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
}
SUBJECTS = ["child", "parent", "idea"]

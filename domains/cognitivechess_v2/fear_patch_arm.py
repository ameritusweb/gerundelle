"""The lived_n arm (fear_patch.py's third part, split out): lived_b plus world.question_fears."""
p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
assert '"lived_n"' not in s
i = s.index('    "lived_b": {')
j = s.index("},", i)
body = s[i + len('    "lived_b": '):j + 1]
assert body.endswith('"world.blame_read": True}')
new = ('    "lived_n": ' + body[:-1] + ', "world.question_fears": True},'
       '   # (+ a predicted loss of its own piece questioned: the user, 2026-11-21, "ok")\n')
k = s.index("\n", j) + 1
while s[k:].startswith("    #"):
    k = s.index("\n", k) + 1
s = s[:k] + new + s[k:]
open(p, "w", encoding="utf-8").write(s)
print("arm added")

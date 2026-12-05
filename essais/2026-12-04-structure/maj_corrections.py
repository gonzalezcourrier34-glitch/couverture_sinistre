import json
import sys

S = sys.argv[1] + "/structure/"
corr = json.load(open(S + "correspondance.json", encoding="utf-8"))
m1 = json.load(open(S + "m1.json", encoding="utf-8"))["blocs"]
c = json.load(open(S + "corrections.json", encoding="utf-8"))
n18 = len(m1[corr["Page 18 · Lecture A"]["page"]])
n21 = len(m1[corr["Page 21 · Lecture A"]["page"]])
c["ordre"]["Page 18 · Lecture A"] = " ".join(map(str, [2, 1] + list(range(3, n18 + 1))))
c["ordre"]["Page 20 · Lecture A"] = "juste"
c["ordre"]["Page 21 · Lecture A"] = " ".join(map(str, [2, 1] + list(range(3, n21 + 1))))
c["ordre"]["Page 22 · Lecture A"] = "juste"
c["notes"]["Page 18 · Lecture A"] = "« le 2 devrait être en haut toujours » : ordre 2, 1, 3…"
c["notes"]["Page 17 · Lecture A (ordre)"] = "presque aucun numéro dans l'ordre : S2 calculé sans elle puis au pire (accord de Stéphane)."
json.dump(c, open(S + "corrections.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(n18, n21)

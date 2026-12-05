import json, sys
from collections import Counter
liste = {b["id"]: b for b in json.load(open(sys.argv[1], encoding="utf-8"))}
v = json.load(open(sys.argv[2], encoding="utf-8"))
print("clés de l'export :", list(v))
j = v["jugements"]
print("jugés :", len(j), "sur", len(liste), "; non jugés :", sorted(set(liste) - set(j)))
c = Counter((("déclenché " + liste[i]["declenche"]) if liste[i]["declenche"] else "non déclenché", r) for i, r in j.items())
for k in sorted(c):
    print(" ", k, c[k])
abimes = sorted((i, liste[i]["lettre"], liste[i]["page"], liste[i]["declenche"]) for i, r in j.items() if r == "abime")
print("abîmés :", abimes)

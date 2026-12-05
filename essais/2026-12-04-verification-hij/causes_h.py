"""Causes de P3 dans H : suites de caractères comptées, par forme, selon le jugement. Codes seulement."""
import json, sys, unicodedata
from collections import Counter
import pymupdf


def illisible(ch):
    return ch == "�" or (unicodedata.category(ch) in ("Co", "Cc") and not ch.isspace())


def forme(ch):
    if illisible(ch):
        return f"U+{ord(ch):04X}"
    if ch.isspace():
        return "_"
    return unicodedata.category(ch)[0]


liste = {b["id"]: b for b in json.load(open(sys.argv[2], encoding="utf-8"))}
jug = json.load(open(sys.argv[3], encoding="utf-8"))["jugements"]
doc = pymupdf.open(sys.argv[1])
par_jugement = {"propre": Counter(), "abime": Counter()}
codes = Counter()
for i, b in liste.items():
    if b["declenche"] != "P3":
        continue
    page = doc[b["page"] - 1]
    bloc = next(x for x in page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
                if x["type"] == 0 and x["number"] == b["numero"])
    texte = " ".join("".join(ch["c"] for s in li["spans"] for ch in s["chars"]) for li in bloc["lines"])
    k = 0
    while k < len(texte):
        if not illisible(texte[k]):
            k += 1
            continue
        j = k
        while j < len(texte) and illisible(texte[j]):
            j += 1
        av = texte[k - 1] if k else " "
        ap = texte[j] if j < len(texte) else " "
        if j - k >= 3 or (not av.isspace() and not ap.isspace()):
            motif = f"{forme(av)} [{' '.join(forme(c) for c in texte[k:j])}] {forme(ap)}"
            par_jugement[jug[i]][motif] += 1
            for c in texte[k:j]:
                codes[f"U+{ord(c):04X} {unicodedata.category(c)}"] += 1
        k = j
print("codes comptés :", codes.most_common(6))
for r, c in par_jugement.items():
    print(f"{r} : {c.most_common(6)}")

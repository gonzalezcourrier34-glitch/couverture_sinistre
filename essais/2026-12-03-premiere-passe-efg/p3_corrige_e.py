"""P3 corrigé, mis au point sur E seulement : un caractère illisible compte s'il est dans une suite d'au moins 2
caractères illisibles, ou au milieu d'un mot (entre deux caractères lisibles qui ne sont pas des espaces).
Comptes seulement."""
import sys, unicodedata
from collections import Counter
import pymupdf


def illisible(ch):
    return ch == "�" or unicodedata.category(ch) in ("Co", "Cc") and not ch.isspace()


def compte(texte):
    n, i = 0, 0
    while i < len(texte):
        if not illisible(texte[i]):
            i += 1
            continue
        j = i
        while j < len(texte) and illisible(texte[j]):
            j += 1
        av = texte[i - 1] if i else " "
        ap = texte[j] if j < len(texte) else " "
        if j - i >= 3 or (not av.isspace() and not ap.isspace()):
            n += j - i
        else:
            n += sum(1 for ch in texte[i:j] if ch == "�")   # U+FFFD : toujours un échec de décodage
        i = j
    return n


doc = pymupdf.open(sys.argv[1])
avant = apres = blocs = 0
restants = Counter()
for page in doc:
    for b in page.get_text("rawdict")["blocks"]:
        if b["type"]:
            continue
        texte = " ".join("".join(c["c"] for s in l["spans"] for c in s["chars"]) for l in b["lines"])
        vis = sum(1 for ch in texte if not ch.isspace())
        if not vis:
            continue
        blocs += 1
        tous = sum(1 for ch in texte if illisible(ch))
        comptes = compte(texte)
        avant += tous / vis > 0.01
        apres += comptes / vis > 0.01
        if comptes:
            restants["blocs avec au moins un caractère compté"] += 1
print(f"E : {blocs} blocs ; P3 actuel : {avant} blocs déclenchés ; P3 corrigé : {apres} ; {dict(restants)}")
# Contrôle de la règle sur des textes fabriqués (pas de CG) :
essais = {"puce seule": " \x07les dommages", "mot entièrement illisible": "les  sont",
          "illisible au milieu d'un mot": "dommges", "remplacement isolé": "les � sont",
          "espacement collé à la puce": "\x07 \x07les", "mot de 2 caractères illisibles": "les  sont"}
for nom, t in essais.items():
    print(f"  {nom} : {compte(t)} caractère(s) compté(s)")

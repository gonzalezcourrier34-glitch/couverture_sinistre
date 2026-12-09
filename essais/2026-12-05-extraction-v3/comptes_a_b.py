"""Étape 2 (faisabilité) : quatre comptes sur les CG de A et B (tableaux, montants, renvois, définitions).
N'affiche que des nombres. Lit les PDF (non versionnés) et data/base.sqlite (lecture seule, découpage de la v4).
Usage, depuis la racine du dépôt : uv run --no-project --python 3.12 --with pymupdf==2.2 python -X utf8 essais/2026-12-05-extraction-v3/comptes_a_b.py"""

import collections
import re
import sqlite3
import unicodedata

import pymupdf


def sans_accent(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


EURO = re.compile(r"\d[\d  .,]*\s?(€|euros?\b|EUR\b)", re.IGNORECASE)
PCT = re.compile(r"\d[\d,.]*\s?%")
RENV = {
    "article / art.": r"\b(articles?|art\.)\s*\d",
    "chapitre / paragraphe / §": r"\b(chapitres?|paragraphes?|§)\s*\d",
    "voir / cf. / ci-dessus / ci-après": r"\b(voir|cf\.|ci-dessus|ci-apres|ci-dessous)\b",
    "tableau": r"\btableaux?\b",
    "lexique / définitions": r"\b(lexique|definitions?|au sens du)\b",
    "conditions particulières": r"conditions particulieres",
    "annexe": r"\bannexes?\b",
}
db = sqlite3.connect("file:data/base.sqlite?mode=ro", uri=True)
for lettre, cid, pdf in (
    ("A", "assureur-a-habitation-2025", "data/contrats/assureur_a_habitation_2025.pdf"),
    ("B", "assureur-b-habitation-2017", "data/contrats/assureur_b_habitation_2017.pdf"),
):
    doc = pymupdf.open(pdf)
    pages_tab, n_tab, e_tab, e_prose, p_tab, p_prose, pages_argent = [], 0, 0, 0, 0, 0, set()
    for i, page in enumerate(doc, 1):
        tabs = page.find_tables().tables
        if tabs:
            pages_tab.append(i)
            n_tab += len(tabs)
        boites = [pymupdf.Rect(t.bbox) for t in tabs]
        for b in page.get_text("blocks"):
            if b[6] != 0:
                continue
            r = pymupdf.Rect(b[:4])
            dans = any(r.intersects(x) for x in boites)
            ne, np_ = len(EURO.findall(b[4])), len(PCT.findall(b[4]))
            if ne or np_:
                pages_argent.add(i)
            if dans:
                e_tab += ne
                p_tab += np_
            else:
                e_prose += ne
                p_prose += np_
    print(f"== {lettre} : {len(doc)} pages")
    print(f"1. tableaux (find_tables par défaut, M1) : {n_tab} sur {len(pages_tab)} pages : {pages_tab}")
    print(
        f"2. montants en € : {e_tab} dans un tableau, {e_prose} en prose ; % : {p_tab} dans un tableau, {p_prose} en prose ; pages avec € ou % : {len(pages_argent)}"
    )
    cl = list(db.execute("select id, type, titre, texte from clauses where contrat_id=?", (cid,)))
    c = collections.Counter()
    for _, typ, _, t in cl:
        s = sans_accent(t)
        for k, rx in RENV.items():
            if re.search(rx, s):
                c[k] += 1
    nr = db.execute("select count(*) from renvois where contrat_id=?", (cid,)).fetchone()[0]
    print(f"3. renvois rattachés dans la base : {nr} ; clauses (sur {len(cl)}) qui contiennent :", dict(c))
    defs = [(i, ti) for i, typ, ti, _ in cl if typ == "definition"]
    autres = [sans_accent(t) for _, typ, _, t in cl if typ != "definition"]
    usage = []
    for i, ti in defs:
        terme = sans_accent(re.sub(r"^[\d.\s-]+", "", ti or "")).strip(" :.")
        terme = re.split(r"\s*[(:,]", terme)[0].strip()
        if len(terme) < 3:
            usage.append(None)
            continue
        usage.append(sum(1 for a in autres if re.search(r"\b" + re.escape(terme), a)))
    u = [x for x in usage if x is not None]
    print(
        f"4. définitions : {len(defs)} ; terme lisible dans le titre : {len(u)} ; employées dans au moins une autre clause : {sum(1 for x in u if x)} ; jamais : {sum(1 for x in u if not x)} ; médiane d'emploi : {sorted(u)[len(u) // 2] if u else '-'} ; max : {max(u) if u else '-'}"
    )

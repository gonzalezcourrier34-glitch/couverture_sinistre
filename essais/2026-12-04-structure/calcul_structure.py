"""Calcul de S1 à S7 (criteres_structure.md, version 2), une seule fois. Export de Stéphane + corrections.json.
Méthodes : M1 sur les pages natives ; M2 sur les pages natives et, à part, sur les pages scannées.
S2 de la Page 17 · Lecture A : calculé sans elle, puis au pire (accord de Stéphane). N'affiche que des comptes."""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

travail, verite_f = Path(sys.argv[1]), Path(sys.argv[2])
corr = json.loads((travail / "correspondance.json").read_text(encoding="utf-8"))
m = {k: json.loads((travail / f"{k}.json").read_text(encoding="utf-8")) for k in ("m1", "m2")}
v = json.loads(verite_f.read_text(encoding="utf-8"))
cor = json.loads((travail / "corrections.json").read_text(encoding="utf-8"))
tirage = json.loads((travail.parent / "tirage_structure.json").read_text(encoding="utf-8"))
scannees = {f"{L}-{p}" for L, ps in tirage["scannees"].items() for p in ps}
SANS_ORDRE = "Page 17 · Lecture A"


def lis(seq):
    """Longueur de la plus longue suite croissante."""
    import bisect
    t = []
    for x in seq:
        i = bisect.bisect_left(t, x)
        t[i:i + 1] = [x]
    return len(t)


groupes = defaultdict(list)          # (méthode, natives|scannées) -> lectures
for lid, c in corr.items():
    groupes[(c["methode"], "scannées" if c["page"] in scannees else "natives")].append(lid)

for (meth, genre), lectures in sorted(groupes.items()):
    c = Counter()
    s2_detail = []
    durees = []
    for lid in lectures:
        page, pid = corr[lid]["page"], lid.split(" · ")[0]
        blocs = m[meth]["blocs"][page]
        durees.append(m[meth]["durees"][page])
        x = v["lectures"][lid]
        rep = {int(n): b for n, b in x["blocs"].items()}
        zone_vraie = {}
        rouges = 0
        for i, bl in enumerate(blocs, start=1):
            b = rep.get(i, {})
            c["blocs"] += 1
            c["justes"] += b.get("decoupe") == "juste"
            c["coupes"] += b.get("decoupe") == "coupe"
            c["fusionnes"] += b.get("decoupe") == "fusionne"
            c["graves"] += b.get("decoupe") == "fusionne" and b.get("grave") == "oui"
            c["type_faux"] += b.get("type") not in (None, "juste")
            z = bl["zone"] if b.get("zone") == "juste" else b.get("zone")
            zone_vraie[i] = z
            if bl["zone"] in ("en-tête", "pied") and z == "corps":
                c["corps_perdu"] += 1
            if bl["zone"] == "corps" and z in ("en-tête", "pied"):
                c["bords_laisses"] += 1
            if z in ("en-tête", "pied"):
                c["bords_vrais"] += 1
            if bl["type"] == "tableau":
                rouges += 1
                c["grilles"] += 1
                c["grilles_justes"] += b.get("grille") == "juste"
                c["grilles_" + str(b.get("grille"))] += 1
                c["tableaux_type_faux"] += b.get("type") not in (None, "juste")
        trouves = cor["trouves"].get(lid, x.get("trouves"))
        c["tableaux_page"] += v["pages"][pid]
        c["tableaux_trouves"] += trouves
        c["faux_tableaux"] += max(0, rouges - trouves)
        c["oublis"] += x.get("oubli") == "oui"
        # S2
        corps = [i for i in range(1, len(blocs) + 1) if zone_vraie[i] == "corps"]
        ordre = cor["ordre"].get(lid, x.get("ordre"))
        if lid == SANS_ORDRE:
            c["s2_pire"] += max(0, len(corps) - 1)
            c["s2_corps_pire"] += len(corps)
            s2_detail.append(f"{lid} : {len(corps)} blocs du corps, ordre non chiffré")
            continue
        c["corps"] += len(corps)
        if ordre == "juste":
            continue
        nums = [int(n) for n in re.findall(r"\d+", ordre)]
        rang = {n: k for k, n in enumerate(nums)}
        seq = [rang[i] for i in corps if i in rang]
        c["s2_mal"] += len(seq) - lis(seq)
        s2_detail.append(f"{lid} : {len(seq) - lis(seq)} à déplacer sur {len(corps)} ({len(corps) - len(seq)} hors liste)")
    n = c["blocs"]
    s1 = c["justes"] / n
    s2 = c["s2_mal"] / max(1, c["corps"])
    s2p = (c["s2_mal"] + c["s2_pire"]) / max(1, c["corps"] + c["s2_corps_pire"])
    bords = c["bords_laisses"] / max(1, c["bords_vrais"])
    ok = {
        "S1": s1 >= 0.95 and c["graves"] == 0,
        "S3": c["tableaux_trouves"] == c["tableaux_page"] and c["faux_tableaux"] <= 1,
        "S4": c["corps_perdu"] == 0 and bords <= 0.05,
        "S5": c["oublis"] == 0,
        "S7": c["grilles"] == c["grilles_justes"],
    }
    v2 = (s2 <= 0.02, s2p <= 0.02)
    ok["S2"] = v2[0] if v2[0] == v2[1] else None
    print(f"\n=== {meth.upper()}, pages {genre} : {len(lectures)} pages, {n} blocs ===")
    print(f"S1 découpe : {c['justes']}/{n} justes ({s1:.1%}) ; coupés {c['coupes']}, fusionnés {c['fusionnes']}, "
          f"dont graves {c['graves']} ; types faux {c['type_faux']} -> {'réussi' if ok['S1'] else 'ÉCHEC'}")
    print(f"S2 ordre : {c['s2_mal']}/{c['corps']} blocs du corps à déplacer ({s2:.1%}) sans la P17 A ; au pire "
          f"{s2p:.1%} -> {'réussi' if ok['S2'] else 'ÉCHEC' if ok['S2'] is False else 'indéterminé'}")
    for d in s2_detail:
        print("     ", d)
    print(f"S3 tableaux : {c['tableaux_trouves']} trouvés sur {c['tableaux_page']} ; faux tableaux {c['faux_tableaux']} "
          f"(blocs rouges en trop) ; blocs rouges au type jugé faux {c['tableaux_type_faux']} -> "
          f"{'réussi' if ok['S3'] else 'ÉCHEC'}")
    print(f"S4 zones : corps rangé en en-tête ou pied {c['corps_perdu']} ; en-têtes et pieds laissés dans le corps "
          f"{c['bords_laisses']}/{c['bords_vrais']} ({bords:.1%}) -> {'réussi' if ok['S4'] else 'ÉCHEC'}")
    print(f"S5 oublis : {c['oublis']} page(s) -> {'réussi' if ok['S5'] else 'ÉCHEC'}")
    print(f"S6 durée : {sum(durees) / len(durees):.1f} s/page")
    print(f"S7 grilles : {c['grilles_justes']}/{c['grilles']} justes ; mal placées {c['grilles_mal_placees']}, "
          f"coupées {c['grilles_coupe']}, sans réponse {c['grilles_None']} -> {'réussi' if ok['S7'] else 'ÉCHEC'}")
    print("Acceptable :", "oui" if all(ok.values()) else "non",
          "| échecs :", [k for k, x in ok.items() if x is False], "| indéterminés :", [k for k, x in ok.items() if x is None])

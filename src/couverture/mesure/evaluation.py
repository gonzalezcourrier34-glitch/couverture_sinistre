"""Les jeux de cas, et le rejeu d'une chaîne sur un jeu (utilisé par le banc, couche « chaîne »).

- `data/jeux_cas/mise_au_point/sinistres.jsonl` : les sinistres, indépendants de tout contrat ;
- `data/jeux_cas/mise_au_point/annotations/<contrat_id>.jsonl` : pour ce contrat, la décision attendue et les
  clauses qui doivent être citées ({"sinistre_id", "attendu", "clauses_attendues", "note"}).
  "acceptables" (facultatif) : d'autres décisions défendables quand le contrat seul ne permet pas
  de trancher (une option des conditions particulières, une serrure dont on ne sait pas le type).
  Un INCERTAIN honnête n'y est alors pas compté comme une erreur ; un COUVERT à tort l'est toujours.

Ce découpage tient à l'échelle : un nouveau contrat = un fichier d'annotations de plus.
"""

from __future__ import annotations

import time

import json
from collections import Counter
from pathlib import Path


def intervalle(k: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """L'intervalle de confiance d'une proportion k / n (Wilson, 95 % par défaut), en fractions.

    Sur vingt ou soixante cas, un taux seul trompe : 53 sur 60, c'est 88 %, mais aussi bien 78 % que 94 %. Wilson plutôt
    que l'approximation normale : elle reste juste près de 0 et de 1 (aucun couvert à tort sur 60, c'est jusqu'à
    6 %) (7.234)."""
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    demi = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return max(0.0, centre - demi), min(1.0, centre + demi)


def en_pourcents(k: float, n: int) -> str:
    """« 88 % [78–94] » : le taux et son intervalle de confiance à 95 %."""
    bas, haut = intervalle(k, n)
    return f"{100 * k / n:.0f} % [{100 * bas:.0f}–{100 * haut:.0f}]" if n else "—"


def lire_jsonl(chemin: str | Path) -> list[dict]:
    """Lit un fichier JSON Lines : un objet par ligne non vide."""
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


# Les jeux écrits sans voir les règles, par deux annotateurs à l'aveugle : sans faits idéaux, chaîne complète seule.
# « aveugle » est le second (25 nov. 2026, 7.185) : trois cas du premier avaient fini par servir à corriger une règle.
# « neuf » est le troisième (7.186) : le second a montré de vrais défauts, corrigés d'après lui ; il est donc « vu ».
# « quatre » est le quatrième (7.187), après les corrections tirées du troisième ; « cinq », le cinquième (7.215),
# écrit après la mesure du quatrième et les corrections de justesse ; « six », le sixième (7.226), écrit pour mesurer
# les deux règles de lecture du 27 nov. ; « sept », le septième (7.251), réparti comme les sinistres réels, écrit pour
# mesurer les consignes de jugement candidates (v4 à v6) ; « huit », le huitième (7.256), écrit pareil pour confirmer
# la v4 sur plusieurs passages ; « dix », le neuvième (le nom « neuf » était pris), écrit pareil le 1er déc. pour
# mesurer de bout en bout la désignation par le sens (7.280), avec deux déclarations à plusieurs sinistres par contrat.
JEUX_FERMES = ("ferme", "aveugle", "neuf", "quatre", "cinq", "six", "sept", "huit", "dix")
# Les jeux jamais regardés : ils ne se passent qu'une fois, pour la mesure finale (`juger --mesure-finale`). « cinq »
# a été mesuré le 26 nov. (7.215), « six » le 27 (7.227), « sept » le 29 (7.252) : ils sont vus, et se repassent
# librement. « huit » l'a été le 30 (7.268), sur la branche « hybride ». « dix » l'a été le 1er décembre (7.281,
# branche « embeddings »). Aucun jeu n'attend : le prochain s'écrit avant la prochaine mesure finale.
JEUX_JAMAIS_VUS: tuple[str, ...] = ()
JEUX = ("mise_au_point", "validation", "redaction", "golden", *JEUX_FERMES)


def dossier_jeux(donnees: str | Path) -> Path:
    """Le dossier des jeux de cas (`data/jeux_cas/`), partagés entre la v4 et la refonte (`data/README.md`)."""
    return Path(donnees) / "jeux_cas"


def fichiers_jeu(donnees: str | Path, contrat_id: str, jeu: str = "mise_au_point") -> tuple[Path, Path]:
    """Sinistres et annotations d'un jeu de cas.
    - mise_au_point : data/jeux_cas/mise_au_point/sinistres.jsonl, data/jeux_cas/mise_au_point/annotations/<contrat>.jsonl, les cas qui ont servi à écrire
      les consignes et les règles ;
    - validation : data/jeux_cas/validation/…, des cas écrits après coup, à ne pas utiliser pour corriger
      (sinon ils deviennent des cas de mise au point et il en faut de nouveaux) ;
    - redaction : data/jeux_cas/redaction/…, des cas des garanties dont les règles sont rédigées par le modèle,
      écrits d'après le texte du contrat avant la rédaction ;
    - golden : data/jeux_cas/golden/…, le banc d'essai figé (tous les cas, étiquetés), voir `couverture banc` ;
    - ferme : data/jeux_cas/ferme/…, des cas écrits sans voir les règles, par deux annotateurs à l'aveugle (7.79),
      sans faits idéaux : `couverture banc --jeu ferme` ;
    - aveugle : data/jeux_cas/aveugle/…, un second jeu écrit de la même façon (7.185) ; mesuré une fois, puis vu (7.186) ;
    - neuf : data/jeux_cas/neuf/…, le troisième, écrit après les corrections tirées du second ; mesuré une fois, puis vu ;
    - quatre : data/jeux_cas/quatre/…, le quatrième (7.187) ; mesuré une fois (7.207), puis vu ;
    - cinq : data/jeux_cas/cinq/…, le cinquième (7.215), mesuré une fois, puis vu (la stabilité, 7.220) ;
    - six : data/jeux_cas/six/…, le sixième (7.226), mesuré une fois (7.227), puis vu ;
    - sept : data/jeux_cas/sept/…, le septième (7.251), réparti comme les sinistres réels ; mesuré une fois (7.252), puis vu ;
    - huit : data/jeux_cas/huit/…, le huitième (7.256), écrit comme « sept », pour confirmer la v4 ; mesuré (7.268), puis vu ;
    - dix : data/jeux_cas/dix/…, écrit comme « sept » pour la désignation par le sens (7.280) ; mesuré (7.281), puis vu."""
    if jeu not in JEUX:
        raise ValueError(f"jeu inconnu : {jeu}")
    racine = dossier_jeux(donnees) / jeu
    return racine / "sinistres.jsonl", racine / "annotations" / f"{contrat_id}.jsonl"


def charger_cas(sinistres: str | Path, annotations: str | Path) -> list[dict]:
    """Les cas d'un jeu : chaque annotation, complétée par la déclaration de son sinistre."""
    par_id = {s["id"]: s for s in lire_jsonl(sinistres)}
    cas = []
    for a in lire_jsonl(annotations):
        s = par_id[a["sinistre_id"]]
        cas.append({**a, "id": a["sinistre_id"], "sinistre": s["sinistre"], "famille": s.get("famille", "")})
    return cas


def _cite(attendue: str, citees: set[str]) -> bool:
    # « 4.4 » est cité si la clause 4.4, ou l'un de ses morceaux (4.4~2, 4.4/terme), l'est.
    return any(c == attendue or c.startswith(attendue + "~") or c.startswith(attendue + "/") for c in citees)


def _rejouer(pipeline, cas: list[dict], paralleles: int) -> list:
    """Analyse chaque cas, `paralleles` à la fois ; rend les résultats dans l'ordre des cas. Lève `ErreurLLM` si
    toutes les analyses ont échoué chez le fournisseur."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    from ..progression import Barre

    from ..llm import CleRefusee, ErreurLLM
    from ..models import Decision, Faits, Resultat, Verdict

    def analyser(c: dict):
        """Une panne du fournisseur sur un cas (limite de débit persistante, réseau) ne fait pas
        perdre les autres : le cas est compté en erreur. Une clé refusée arrête tout."""
        try:
            debut = time.perf_counter()
            r = pipeline.analyser(c["sinistre"])
            r.durees_ms = {**r.durees_ms, "total": int((time.perf_counter() - debut) * 1000)}
            return r
        except CleRefusee:
            raise
        except ErreurLLM as e:
            v = Verdict(decision=Decision.INCERTAIN, justification="Erreur du fournisseur.", confiance=0.0,
                        mode="erreur", avertissements=[f"Erreur du modèle : {e}"])
            return Resultat(sinistre=c["sinistre"], faits=Faits(), clauses_consultees=[], verdict=v)

    barre = Barre(len(cas), "Évaluation")
    resultats: list = [None] * len(cas)
    with ThreadPoolExecutor(max_workers=max(1, paralleles)) as pool:
        futurs = {pool.submit(analyser, c): i for i, c in enumerate(cas)}
        for f in as_completed(futurs):
            i = futurs[f]
            resultats[i] = f.result()
            barre.avancer(f"{cas[i]['id']} → {resultats[i].verdict.decision.value}")
    barre.terminer()
    if resultats and all(r.verdict.mode == "erreur" for r in resultats):
        raise ErreurLLM(resultats[0].verdict.avertissements[0].removeprefix("Erreur du modèle : "))
    return resultats


def _ligne_du_cas(c: dict, r) -> dict:
    """Le résultat d'un cas, pour le rapport : attendu, obtenu, clauses citées, questions, durées."""
    v = r.verdict
    obtenu = v.decision.value
    initiale = (v.decision_initiale or v.decision).value
    citees = {ci.clause_id for ci in v.citations if ci.valide}
    attendues = c.get("clauses_attendues", [])
    trouvees = [a for a in attendues if _cite(a, citees)]
    return {
        "id": c["id"],
        "attendu": c["attendu"],
        "obtenu": obtenu,
        "avant_controle": initiale,
        "ok": obtenu == c["attendu"] or obtenu in c.get("acceptables", []),
        "acceptable": obtenu != c["attendu"] and obtenu in c.get("acceptables", []),
        "clauses_attendues": attendues,
        "clauses_citees": sorted(citees),
        "rappel_clauses": round(len(trouvees) / len(attendues), 2) if attendues else None,
        "citations_rejetees": sum(not ci.valide for ci in v.citations),
        "confiance": v.confiance,
        "erreur": v.mode == "erreur",
        # Pour le banc : ce que le modèle a lu, et les questions posées.
        "faits_lus": r.faits.model_dump() if r.faits else {},
        "questions": list(v.informations_manquantes),
        "avertissements": list(v.avertissements),
        "durees_ms": dict(r.durees_ms),
    }


def _bilan(lignes: list[dict], confusion: Counter) -> dict:
    """Les chiffres du jeu : exactitude, couverts et refus à tort, taux d'« incertain », rappel des clauses."""
    n = len(lignes)
    rappels = [l["rappel_clauses"] for l in lignes if l["rappel_clauses"] is not None]
    taux = lambda k: round(k / n, 3) if n else 0.0
    return {
        "n": n,
        "exactitude": taux(sum(l["ok"] for l in lignes)),
        "exactitude_stricte": taux(sum(l["obtenu"] == l["attendu"] for l in lignes)),
        # L'autre erreur coûteuse : refuser à tort un sinistre couvert.
        "faux_refus": sum(l["obtenu"] == "NON_COUVERT" and l["attendu"] == "COUVERT" for l in lignes),
        "exactitude_avant_controle": taux(sum(l["avant_controle"] == l["attendu"] for l in lignes)),
        # L'erreur la plus coûteuse : dire « couvert » à tort, c'est une promesse au client.
        "faux_couverts": sum(l["obtenu"] == "COUVERT" and l["attendu"] != "COUVERT" for l in lignes),
        "faux_couverts_avant_controle": sum(l["avant_controle"] == "COUVERT" and l["attendu"] != "COUVERT" for l in lignes),
        "taux_incertain": taux(sum(l["obtenu"] == "INCERTAIN" for l in lignes)),
        "erreurs_fournisseur": sum(l["erreur"] for l in lignes),
        "rappel_clauses_moyen": round(sum(rappels) / len(rappels), 3) if rappels else None,
        "citations_rejetees": sum(l["citations_rejetees"] for l in lignes),
        "confusion": {f"{a}->{o}": k for (a, o), k in sorted(confusion.items())},
        "cas": lignes,
    }


def evaluer(pipeline, cas: list[dict], paralleles: int = 1) -> dict:
    """Rejoue les cas ; `paralleles` cas à la fois (les analyses sont indépendantes, et chacune
    attend surtout le modèle). L'ordre des résultats reste celui des cas."""
    resultats = _rejouer(pipeline, cas, paralleles)
    lignes = [_ligne_du_cas(c, r) for c, r in zip(cas, resultats, strict=True)]
    return _bilan(lignes, Counter((x["attendu"], x["obtenu"]) for x in lignes))

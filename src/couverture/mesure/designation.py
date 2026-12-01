"""La mesure de la désignation : trouve-t-on les garanties qui décident, et avec quel dossier ? (DEMARCHE 7.270)

Deux façons de désigner, mesurées sur les mêmes cas :
- le modèle (aujourd'hui Mistral Large) lit la table des matières et désigne des chapitres ;
- les embeddings (`analyse.sens`) classent les garanties par proximité avec la déclaration.

La vérité est l'annotation : chaque cas cite les articles qui décident (`clauses_attendues`), écrits à l'aveugle,
sans voir ni les règles ni les réponses. On les ramène à leurs garanties (`sens.garantie_de`). Un cas est « trouvé »
si toutes ses garanties attendues sont dans la désignation. Les articles hors de toute garantie (exclusions
générales, lexique) ne comptent pas : la structure les apporte quelle que soit la désignation.

Les chiffres :
- rappel : la part des cas trouvés (avec l'intervalle de Wilson) ;
- dossier : le nombre de clauses attendues des garanties désignées (médiane et maximum), ce que paie le jugement.

La désignation du modèle ne compte pas ici les chapitres que les règles ajoutent (13.2) : on compare les deux façons
de désigner, seules. Ses réponses sont gardées dans `data/debug/designation_<contrat>_<jeu>_<modele>.json` : une
seconde mesure ne rappelle pas le modèle.
"""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..analyse import attendu, clauses as lecture, sens
from ..llm import completer_avec_schema, extraire_json
from .evaluation import charger_cas, en_pourcents, fichiers_jeu

REGLAGES = (sens.Reglage(1), sens.Reglage(3), sens.Reglage(5), sens.Reglage(8), sens.Reglage(12), sens.Reglage(15),
            sens.Reglage(20))
VOISINS = (1, 3, 5)


@dataclass
class Cas:
    """Un cas mesurable : sa déclaration et les garanties que l'annotation attend."""

    id: str
    contrat: str
    declaration: str
    cibles: list[str]
    hors: list[str] = field(default_factory=list)   # articles cités hors de toute garantie


@dataclass
class Resultat:
    """Ce qu'une façon de désigner a donné sur une liste de cas."""

    nom: str
    trouves: int = 0
    n: int = 0
    dossiers: list[int] = field(default_factory=list)
    manques: list[str] = field(default_factory=list)   # « id : garantie(s) manquée(s) »

    def compter(self, c: Cas, choisies: list[str], dossier: int) -> None:
        self.n += 1
        self.dossiers.append(dossier)
        manque = [g for g in c.cibles if g not in choisies]
        if manque:
            self.manques.append(f"{c.id} : {', '.join(manque)}")
        else:
            self.trouves += 1

    def ligne(self) -> str:
        if not self.n:
            return f"{self.nom:<26} aucun cas"
        return (f"{self.nom:<26} trouvés {en_pourcents(self.trouves, self.n):<24} dossier médian "
                f"{statistics.median(self.dossiers):>5.0f}, max {max(self.dossiers):>4}")


def cas_mesurables(base, donnees: Path, contrat_id: str, jeu: str) -> tuple[list[Cas], list[str]]:
    """Les cas d'un jeu qui ont au moins une garantie attendue ; et la liste de ceux qui n'en ont aucune."""
    garanties = attendu.garanties(base, contrat_id)
    if not garanties:
        attendu.enregistrer(base, contrat_id)
        garanties = attendu.garanties(base, contrat_id)
    sortie, ecartes = [], []
    sinistres, annotations = fichiers_jeu(donnees, contrat_id, jeu)
    if not annotations.exists():                       # ce jeu n'a pas de cas pour ce contrat
        return [], []
    for x in charger_cas(sinistres, annotations):
        refs = x.get("clauses_attendues") or []
        trouvees = {r: sens.garantie_de(r, garanties) for r in refs}
        cibles = list(dict.fromkeys(g for g in trouvees.values() if g))
        hors = [r for r, g in trouvees.items() if not g]
        if cibles:
            sortie.append(Cas(x["id"], contrat_id, x["sinistre"], cibles, hors))
        else:
            ecartes.append(f"{x['id']} ({', '.join(refs) or 'aucun article'})")
    return sortie, ecartes


# --- Le modèle ----------------------------------------------------------------------------------------------------

def _fichier(donnees: Path, contrat_id: str, jeu: str, modele: str) -> Path:
    return Path(donnees) / "debug" / f"designation_{contrat_id}_{jeu}_{modele}.json"


def designations_du_modele(base, donnees: Path, contrat_id: str, jeu: str, cas: list[Cas], modele: str,
                           llm=None) -> tuple[dict[str, list[str]], dict]:
    """Les chapitres que le modèle désigne pour chaque cas : repris du fichier s'il existe, demandés sinon (si
    on donne `llm`). Rend les désignations et le compte des tokens des appels faits ici."""
    f = _fichier(donnees, contrat_id, jeu, modele)
    gardees: dict = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    compte = {"appels": 0, "envoyes": 0, "cache": 0, "recus": 0, "secondes": []}
    manquants = [c for c in cas if c.id not in gardees]
    if manquants and llm is not None:
        clauses = base.clauses(contrat_id)
        for c in manquants:
            debut = time.perf_counter()
            reponse = extraire_json(completer_avec_schema(llm, lecture.SYSTEME_DESIGNATION,
                                                          lecture.message_designation(clauses, c.declaration),
                                                          lecture.SCHEMA_DESIGNATION))
            compte["secondes"].append(round(time.perf_counter() - debut, 1))
            usage = getattr(llm, "dernier_usage", None) or {}
            compte["appels"] += 1
            compte["envoyes"] += usage.get("prompt_tokens") or 0
            compte["recus"] += usage.get("completion_tokens") or 0
            compte["cache"] += (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
            gardees[c.id] = [str(r).strip().strip("[]") for r in reponse.get("chapitres") or []]
            # Écrit après chaque appel : un appel qui échoue ne fait pas perdre ceux déjà payés.
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(gardees, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return gardees, compte


def communs(base, donnees: Path, contrat_id: str, jeu: str, modele: str, seuil: float = 2 / 3) -> list[str]:
    """Les chapitres communs d'un contrat (7.272) : les garanties que le modèle a désignées dans au moins `seuil` des
    cas d'un jeu, quelle que soit la déclaration (« Sinistres », « Dispositions spécifiques », « Les mesures de
    sécurité »…). Ils ne ressemblent à aucune déclaration ; l'embedding les rate, le modèle les prend presque
    toujours. On les calcule sur un jeu et on mesure sur un autre."""
    f = _fichier(donnees, contrat_id, jeu, modele)
    if not f.exists():
        raise FileNotFoundError(f"pas de désignations gardées pour {contrat_id} sur « {jeu} » : {f}")
    designes = json.loads(f.read_text(encoding="utf-8"))
    garanties, clauses = attendu.garanties(base, contrat_id), base.clauses(contrat_id)
    compte: dict[str, int] = {}
    for reperes in designes.values():
        for g in set(lecture.garanties_touchees(garanties, clauses, reperes)):
            compte[g] = compte.get(g, 0) + 1
    ordre = [g.repere for g in garanties]
    return sorted((g for g, n in compte.items() if n >= seuil * len(designes)), key=ordre.index)


# --- La mesure ----------------------------------------------------------------------------------------------------

def mesurer(base, donnees: Path, contrats: list[str], jeux: list[str], embed, modele: str | None = None, llm=None,
            variantes=sens.VARIANTES + sens.PHRASES, reglages=REGLAGES, communs: dict[str, list[str]] | None = None,
            banque: str | None = None, voisins=VOISINS) -> dict:
    """La mesure, par jeu (tous contrats confondus).

    - Une ligne par variante et réglage des embeddings (titres, début, texte : un vecteur par garantie ; phrases :
      le score de la meilleure phrase).
    - Avec `communs` (les chapitres communs de chaque contrat) : une ligne « communs + … » par réglage, les
      chapitres communs toujours et les k garanties les plus proches parmi les autres.
    - Avec `banque` (un jeu dont le modèle a désigné les cas, 7.274) : les « voisins », les garanties que le modèle
      a désignées pour les n déclarations de la banque les plus proches ; seules, avec les communs, et avec les
      communs et les phrases. Sur la banque elle-même, un cas n'est jamais son propre voisin.
    - Une ligne pour le modèle `modele`, d'après ses désignations gardées, complétées en l'appelant si on donne
      `llm`.

    Rend aussi les manques, pour les relire."""
    rapport: dict = {"jeux": {}, "ecartes": {}, "modele": modele, "compte_modele": {}, "communs": communs or {},
                     "banque": banque}
    memoire: dict[str, list[float]] = {}

    def vecteurs(textes: list[str]) -> list[list[float]]:
        neufs = [t for t in dict.fromkeys(textes) if t not in memoire]
        if neufs:
            memoire.update(zip(neufs, embed(neufs), strict=True))
        return [memoire[t] for t in textes]

    for jeu in jeux:
        resultats: dict[str, Resultat] = {}
        tous: list[Cas] = []

        def compter(nom: str, c: Cas, choisies: list[str], contrat_id: str) -> None:
            choisies = list(dict.fromkeys(choisies))
            resultats.setdefault(nom, Resultat(nom)).compter(c, choisies, sens.taille_du_dossier(base, contrat_id,
                                                                                                  choisies))

        for contrat_id in contrats:
            cas, ecartes = cas_mesurables(base, donnees, contrat_id, jeu)
            rapport["ecartes"][f"{contrat_id} {jeu}"] = ecartes
            if not cas:
                continue
            tous += cas
            fixes = (communs or {}).get(contrat_id)
            garanties, clauses = attendu.garanties(base, contrat_id), base.clauses(contrat_id)
            vecs = vecteurs([c.declaration for c in cas])
            classements: dict[str, list[list[tuple[str, float]]]] = {}
            for variante in variantes:
                if variante in sens.PHRASES:
                    index_p = sens.charger_phrases(base, contrat_id, variante)
                    if not index_p:
                        raise RuntimeError(f"pas de vecteurs de phrases pour {contrat_id} : `couverture sens --indexer`")
                    classements[variante] = [sens.classer_phrases(v, index_p) for v in vecs]
                else:
                    index = sens.charger(base, contrat_id, variante)
                    if not index:
                        raise RuntimeError(f"pas de vecteurs « {variante} » pour {contrat_id} : "
                                           "`couverture sens --indexer`")
                    classements[variante] = [sens.classer(v, index) for v in vecs]
                for c, classement in zip(cas, classements[variante], strict=True):
                    for r in reglages:
                        compter(f"{variante} {r.nom()}", c, r.garder(classement), contrat_id)
                        if fixes is not None:
                            autres = [x for x in classement if x[0] not in fixes]
                            compter(f"communs + {variante} {r.nom()}", c, fixes + r.garder(autres), contrat_id)
            if banque and modele:
                proches = _voisins(base, donnees, contrat_id, banque, modele, cas, vecs, vecteurs, garanties, clauses)
                for c, liste in zip(cas, proches, strict=True):
                    for n in voisins:
                        venues = [g for gs in liste[:n] for g in gs]
                        compter(f"voisins n={n}", c, venues, contrat_id)
                        if fixes is not None:
                            compter(f"communs + voisins n={n}", c, fixes + venues, contrat_id)
                            for variante in (v for v in variantes if v in sens.PHRASES):
                                classement = classements[variante][cas.index(c)]
                                for k in (3, 5):
                                    autres = [x for x in classement if x[0] not in fixes and x[0] not in venues]
                                    compter(f"communs + voisins n={n} + {variante} k={k}", c,
                                            fixes + venues + sens.Reglage(k).garder(autres), contrat_id)
            if modele:
                designes, compte = designations_du_modele(base, donnees, contrat_id, jeu, cas, modele, llm)
                rapport["compte_modele"][f"{contrat_id} {jeu}"] = compte
                for c in cas:
                    if c.id in designes:
                        compter(f"modèle {modele}", c, lecture.garanties_touchees(garanties, clauses, designes[c.id]),
                                contrat_id)
        rapport["jeux"][jeu] = {"n": len(tous), "resultats": resultats}
    return rapport


def _voisins(base, donnees: Path, contrat_id: str, banque: str, modele: str, cas: list[Cas], vecs, vecteurs,
             garanties, clauses) -> list[list[list[str]]]:
    """Pour chaque cas, les désignations du modèle sur les déclarations de la banque, de la plus proche à la plus
    lointaine (en garanties). Un cas de la banque n'est jamais son propre voisin."""
    f = _fichier(donnees, contrat_id, banque, modele)
    sinistres, _ = fichiers_jeu(donnees, contrat_id, banque)
    if not f.exists() or not Path(sinistres).exists():
        return [[] for _ in cas]
    designes = json.loads(f.read_text(encoding="utf-8"))
    textes = {}
    for ligne in Path(sinistres).read_text(encoding="utf-8").splitlines():
        if ligne.strip():
            x = json.loads(ligne)
            if x["id"] in designes:
                textes[x["id"]] = x["sinistre"]
    ids = list(textes)
    vb = vecteurs([textes[i] for i in ids])
    touchees = {i: lecture.garanties_touchees(garanties, clauses, designes[i]) for i in ids}
    sortie = []
    for c, v in zip(cas, vecs, strict=True):
        ordre = sorted(((i, sens.cosinus(v, w)) for i, w in zip(ids, vb, strict=True) if i != c.id),
                       key=lambda x: -x[1])
        sortie.append([touchees[i] for i, _ in ordre])
    return sortie


def texte(rapport: dict, details: bool = False) -> str:
    """Le rapport en clair."""
    lignes = []
    for jeu, r in rapport["jeux"].items():
        lignes.append(f"=== {jeu} : {r['n']} cas avec au moins une garantie attendue")
        for res in r["resultats"].values():
            lignes.append("  " + res.ligne())
            if details and res.manques:
                lignes += [f"      manque {m}" for m in res.manques]
    ecartes = {k: v for k, v in rapport["ecartes"].items() if v}
    if ecartes:
        lignes.append("Cas sans garantie attendue (hors de la mesure) :")
        lignes += [f"  {k} : {', '.join(v)}" for k, v in ecartes.items()]
    return "\n".join(lignes)

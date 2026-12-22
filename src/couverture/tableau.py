"""Le tableau de bord du projet (`couverture tableau`) : la santé du projet en une page, pour Stéphane.

Écrit `docs/TABLEAU_DE_BORD.md`, un fichier **généré** : on ne le retouche jamais à la main, on le régénère, et on le
commite (Git montre son évolution d'une étape à l'autre). Aucun appel payant ; rien n'est écrit ailleurs que dans
`docs/`.

- **Tests et couverture** : relevés par `couverture tableau --tests`, qui lance toute la suite avec la couverture
  (plusieurs minutes) et garde le résultat dans `docs/tableau/tests.json`. Sans `--tests`, le tableau reprend le
  dernier relevé et dit de quand il date.
- **Garde-fous** : versions des consignes et des règles de lecture, architecture (test des imports), base PostgreSQL
  comparée à ses migrations (`pg --comparer`, en lecture seule ; « non vérifiée » si la base ne répond pas).
- **Mesures** : le titre daté de chaque mesure de `docs/METRIQUES.md` (partie 5), repris mot pour mot.
- **Coût Mistral** : le dernier relevé de la console noté par Stéphane dans `docs/couts_mistral.md`, et le total du
  journal des analyses (qui ne compte ni les bancs ni les passes `juger`).
- **Erreurs connues** : comptées dans `docs/ERREURS_CONNUES.md`, liste validée par Stéphane.
- **Vérifications indépendantes** : le registre de `docs/VERIFICATIONS.md` (closes, en cours) et sa partie « Sans
  vérification » (résultats importants à vérifier, exemptés).
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PureWindowsPath

import psycopg

from . import consignes, pg, schema_base
from .sqlite import ouvrir
from . import migrations as mg
from .document.regles import versionnage

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs"
TABLEAU = DOCS / "TABLEAU_DE_BORD.md"
RELEVE_TESTS = DOCS / "tableau" / "tests.json"
COUTS = DOCS / "couts_mistral.md"
ERREURS = DOCS / "ERREURS_CONNUES.md"
METRIQUES = DOCS / "METRIQUES.md"
VERIFICATIONS = DOCS / "VERIFICATIONS.md"


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=RACINE, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "?"


def version_du_code() -> str:
    """Le commit courant, suivi de « + modifications » si des fichiers suivis ont changé depuis."""
    commit = _git("rev-parse", "--short", "HEAD")
    return commit + (" + modifications" if _git("status", "--porcelain", "--untracked-files=no") else "")


# --- tests et couverture -------------------------------------------------------------------------------------------

def lire_junit(chemin: Path) -> dict:
    """Le compte d'une passe de pytest, dans son rapport JUnit."""
    racine = ET.parse(chemin).getroot()
    suites = [racine] if racine.tag == "testsuite" else list(racine.iter("testsuite"))
    total = {k: sum(int(s.get(k, 0)) for s in suites) for k in ("tests", "failures", "errors", "skipped")}
    duree = sum(float(s.get("time", 0)) for s in suites)
    return {"reussis": total["tests"] - total["failures"] - total["errors"] - total["skipped"],
            "echoues": total["failures"] + total["errors"], "sautes": total["skipped"], "duree_s": round(duree)}


def lire_couverture(chemin: Path) -> dict:
    """La couverture des lignes, totale et par paquet de `src/couverture/`, dans le rapport JSON de coverage."""
    d = json.loads(chemin.read_text(encoding="utf-8"))
    paquets: dict[str, list[int]] = {}
    for fichier, info in d["files"].items():
        # PureWindowsPath comprend « \ » et « / » sur tous les systèmes : même découpage sous Windows et sous Linux.
        parties = PureWindowsPath(fichier).as_posix().split("couverture/", 1)[-1].split("/")
        paquet = parties[0].removesuffix(".py")
        if paquet == "__init__":
            continue
        s = info["summary"]
        cumul = paquets.setdefault(paquet, [0, 0])
        cumul[0] += s["covered_lines"]
        cumul[1] += s["num_statements"]
    return {"total": round(d["totals"]["percent_covered"], 1),
            "paquets": {p: round(100 * c / n, 1) if n else 100.0 for p, (c, n) in sorted(paquets.items())}}


def relever_tests() -> dict:
    """Lance toute la suite avec la couverture, et garde le résultat dans `docs/tableau/tests.json`."""
    with tempfile.TemporaryDirectory() as dossier:
        junit, cov = Path(dossier) / "junit.xml", Path(dossier) / "couverture.json"
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={junit}",
                        "--cov=couverture", f"--cov-report=json:{cov}", "--cov-report="], cwd=RACINE, check=False,
                       env={**os.environ, "COVERAGE_FILE": str(Path(dossier) / ".coverage")})   # rien à la racine
        releve = {"date": datetime.now().isoformat(timespec="minutes"), "code": version_du_code(),
                  "tests": lire_junit(junit), "couverture": lire_couverture(cov)}
    RELEVE_TESTS.parent.mkdir(parents=True, exist_ok=True)
    RELEVE_TESTS.write_text(json.dumps(releve, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return releve


# --- garde-fous ------------------------------------------------------------------------------------------------------

@dataclass
class GardeFou:
    nom: str
    etat: str          # « ok », « problème », « non vérifié »
    detail: str = ""


def garde_fous(avec_base: bool = True) -> list[GardeFou]:
    """L'état de chaque garde-fou, vérifié maintenant. Ne fait que lire."""
    resultat = []
    for nom, verifier in (("Versions des consignes", consignes.verifier),
                          ("Versions des règles de lecture", versionnage.verifier)):
        problemes = verifier()
        resultat.append(GardeFou(nom, "problème" if problemes else "ok", " ; ".join(problemes)))
    archi = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_architecture.py"],
                           cwd=RACINE, capture_output=True, text=True)
    resultat.append(GardeFou("Architecture (imports)", "ok" if archi.returncode == 0 else "problème",
                             "" if archi.returncode == 0 else "lancer `uv run pytest tests/test_architecture.py`"))
    if not avec_base:
        resultat.append(GardeFou("Base PostgreSQL conforme à ses migrations", "non vérifié", "vérification écartée"))
        return resultat
    try:
        # Lue comme `lecteur` (décision 39) ; la base jetable de la comparaison est créée sur le serveur de test
        # séparé (erreur n° 14).
        c = schema_base.comparer(pg.parametres_lecteur(), pg.parametres_essais())
    except pg.AuthentificationRefusee as e:
        resultat.append(GardeFou("Base PostgreSQL conforme à ses migrations", "non vérifié",
                                 f"authentification refusée ({e.utilisateur})"))
        return resultat
    except pg.ErreurPG as e:   # réglage manquant ou refusé : sa raison, qui ne contient jamais de mot de passe
        resultat.append(GardeFou("Base PostgreSQL conforme à ses migrations", "non vérifié", str(e)))
        return resultat
    except (mg.ErreurMigration, psycopg.Error) as e:   # base arrêtée…
        resultat.append(GardeFou("Base PostgreSQL conforme à ses migrations", "non vérifié",
                                 f"base injoignable ({type(e).__name__})"))
        return resultat
    derniere = f"{c.appliquees[-1].numero:03d}" if c.appliquees else "aucune"
    attente = f", {len(c.en_attente)} en attente" if c.en_attente else ", aucune en attente"
    resultat.append(GardeFou("Base PostgreSQL conforme à ses migrations", "ok" if c.conforme else "problème",
                             f"migrations jusqu'à {derniere}{attente}"
                             + (f" ; {len(c.ecarts) + len(c.problemes) + len(c.regles)} écart(s)" if not c.conforme else "")))
    return resultat


# --- mesures, coûts, erreurs -----------------------------------------------------------------------------------------

def mesures(chemin: Path = METRIQUES) -> list[str] | None:
    """Les titres datés des mesures de METRIQUES.md, partie 5, du plus récent au plus ancien, mot pour mot. None si
    le fichier manque."""
    if not chemin.exists():
        return None
    texte = chemin.read_text(encoding="utf-8")
    partie = texte.split("\n## 5.", 1)[1].split("\n## 6.", 1)[0]
    return [" ".join(t.split()) for t in re.findall(r"^\*\*(\d[^*]*)\*\*", partie, re.MULTILINE)]


def lignes_de_tableau(chemin: Path) -> list[list[str]]:
    """Les rangées de données des tableaux Markdown d'un fichier (sans en-tête ni séparateur) ; vide s'il manque."""
    if not chemin.exists():
        return []
    rangees, en_tete_vu = [], False
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        if not ligne.startswith("|"):
            en_tete_vu = False
            continue
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", c) for c in cellules):
            en_tete_vu = True
        elif en_tete_vu:
            rangees.append(cellules)
    return rangees


def dernier_releve_console(chemin: Path = COUTS) -> list[str] | None:
    """La dernière rangée de `docs/couts_mistral.md` (date, montant, remarque), ou None s'il n'y en a pas."""
    rangees = lignes_de_tableau(chemin)
    return rangees[-1] if rangees else None


def cout_du_journal(chemin_base: Path) -> tuple[int, float] | str:
    """(analyses, coût en dollars) du journal des analyses, lu en lecture seule, sans rien créer. Sans journal, la raison
    pour laquelle le coût est inconnu : 0 voudrait dire « rien dépensé »."""
    if not chemin_base.exists():
        return "pas de journal"
    try:
        with ouvrir(chemin_base, lecture_seule=True) as cx:
            if cx.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'analyses'").fetchone() is None:
                return "pas de journal"
            n, cout = cx.execute("SELECT count(*), coalesce(sum(cout_usd), 0) FROM analyses").fetchone()
    except sqlite3.Error as e:
        return f"journal illisible : {e}"
    return n, float(cout)


def erreurs(chemin: Path = ERREURS) -> list[dict[str, str]]:
    """Les erreurs connues : pour chacune, sa rubrique (le titre « ## » au-dessus de son tableau), sa gravité et son
    état (premier mot, en minuscules). Les colonnes sont trouvées par leur en-tête (« Gravité », « État »)."""
    if not chemin.exists():
        return []
    resultat, rubrique, colonnes = [], "?", None
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        if ligne.startswith("## "):
            rubrique, colonnes = ligne[3:].split(" (")[0].split(" :")[0].strip(), None
            continue
        if not ligne.startswith("|"):
            colonnes = None
            continue
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if colonnes is None:
            colonnes = {nom.lower(): i for i, nom in enumerate(cellules)}
        elif not all(re.fullmatch(r":?-+:?", c) for c in cellules):
            def cellule(nom):
                i = colonnes.get(nom)
                return cellules[i].split()[0].lower() if i is not None and i < len(cellules) and cellules[i] else "?"
            resultat.append({"rubrique": rubrique, "numero": cellule("n°"), "gravite": cellule("gravité"),
                             "etat": cellule("état")})
    return resultat


def verifications(chemin: Path = VERIFICATIONS) -> dict | None:
    """Le registre des vérifications indépendantes : les états des vérifications (tableau dont l'en-tête a « N° » et
    « État ») et les résultats de la partie « ## Sans vérification » (résultat important, état). None si le fichier
    manque."""
    if not chemin.exists():
        return None
    registre, sans, partie, colonnes = [], [], "", None
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        if ligne.startswith("## "):
            partie, colonnes = ligne[3:].strip(), None
            continue
        if not ligne.startswith("|"):
            colonnes = None
            continue
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if colonnes is None:
            colonnes = {nom.lower(): i for i, nom in enumerate(cellules)}
        elif not all(re.fullmatch(r":?-+:?", c) for c in cellules):
            etat = cellules[colonnes["état"]].lower() if "état" in colonnes else "?"
            if partie.lower().startswith("sans vérification") and "résultat important" in colonnes:
                sans.append({"resultat": cellules[colonnes["résultat important"]], "etat": etat})
            elif "n°" in colonnes and "état" in colonnes:
                registre.append({"numero": cellules[colonnes["n°"]], "etat": etat})
    return {"registre": registre, "sans": sans}


# --- le tableau ------------------------------------------------------------------------------------------------------

# Les états que le tableau sait compter, par table. Un état est reconnu s'il commence par l'un d'eux, suivi de la fin
# du texte ou d'un caractère qui n'est pas une lettre (« close (suite : n° 6) » est « close »). Tout autre état est
# affiché à part, jamais ignoré : un tableau qui tait un état qu'il ne connaît pas serait un repli silencieux.
ETATS_REGISTRE = ("close", "en cours", "ouverte")
ETATS_SANS_VERIFICATION = ("à vérifier", "vérifié", "exempté")
ETATS_ERREURS = ("ouverte", "corrigée")


def etat_reconnu(etat: str, connus: tuple[str, ...]) -> str | None:
    """L'état connu par lequel `etat` commence, ou None."""
    return next((c for c in connus if re.match(re.escape(c) + r"(?!\w)", etat)), None)


def _non_reconnus(lignes: list[tuple[str, str]]) -> list[str]:
    """La ligne « État non reconnu » pour des couples (désignation, état), ou rien s'il n'y en a pas."""
    if not lignes:
        return []
    return ["", "**État non reconnu** : " + " ; ".join(f"{qui} (« {etat} »)" for qui, etat in lignes) + "."]


def lire_releve_tests(chemin: Path = RELEVE_TESTS) -> dict | None:
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


def rediger(releve: dict | None, gardes: list[GardeFou], titres: list[str] | None, console: list[str] | None,
            journal: tuple[int, float] | str, erreurs_connues: list[dict[str, str]], code: str, date: str,
            verifs: dict | None = None) -> str:
    """Le texte du tableau de bord."""
    l = ["# Tableau de bord", "",
         f"Généré par `couverture tableau` le {date}, code `{code}`. **Ne pas modifier à la main** : régénérer.", ""]
    l += ["## Tests et couverture", ""]
    if releve is None:
        l += ["Aucun relevé : lancer `uv run couverture tableau --tests` (toute la suite, plusieurs minutes).", ""]
    else:
        t, c = releve["tests"], releve["couverture"]
        l += [f"Relevé du {releve['date']}, code `{releve['code']}`.", "",
              "| Réussis | Échoués | Sautés | Durée | Couverture des lignes |", "|---|---|---|---|---|",
              f"| {t['reussis']} | {t['echoues']} | {t['sautes']} | {t['duree_s'] // 60} min {t['duree_s'] % 60} s "
              f"| {c['total']} % |", "",
              "Couverture par paquet : " + ", ".join(f"`{p}` {v} %" for p, v in c["paquets"].items()) + ".", ""]
    l += ["## Garde-fous", "", "| Garde-fou | État | Détail |", "|---|---|---|"]
    l += [f"| {g.nom} | {g.etat} | {g.detail} |" for g in gardes]
    l += ["", "## Mesures", ""]
    if titres is None:
        l += ["`docs/METRIQUES.md` absent."]
    else:
        l += [f"{len(titres)} mesures dans `docs/METRIQUES.md` (partie 5). Les cinq dernières :", ""]
        l += [f"- {titre}" for titre in titres[:5]]
    l += ["", "## Coût Mistral", ""]
    if console:
        l += [f"- **Console Mistral** (relevé par Stéphane, `docs/couts_mistral.md`) : {' ; '.join(console)}."]
    else:
        l += ["- **Console Mistral** : aucun relevé noté dans `docs/couts_mistral.md`."]
    lu = f"coût inconnu ({journal})" if isinstance(journal, str) else f"{journal[0]} analyses, {journal[1]:.2f} $"
    l += [f"- **Journal des analyses** : {lu} (ne compte ni les bancs ni les passes `juger`).", ""]
    l += ["## Erreurs connues", ""]
    if erreurs_connues:
        l += ["Dans `docs/ERREURS_CONNUES.md`, par rubrique :", "",
              "| Rubrique | Ouvertes | dont haute | dont moyenne | dont basse | Corrigées |", "|---|---|---|---|---|---|"]
        for rubrique in dict.fromkeys(e["rubrique"] for e in erreurs_connues):
            ici = [e for e in erreurs_connues if e["rubrique"] == rubrique]
            ouvertes = [e for e in ici if e["etat"] == "ouverte"]
            l.append(f"| {rubrique} | {len(ouvertes)} | "
                     + " | ".join(str(sum(e["gravite"] == g for e in ouvertes)) for g in ("haute", "moyenne", "basse"))
                     + f" | {sum(e['etat'] == 'corrigée' for e in ici)} |")
        l += _non_reconnus([(f"{e['rubrique']} n° {e['numero']}", e["etat"]) for e in erreurs_connues
                            if etat_reconnu(e["etat"], ETATS_ERREURS) is None])
    else:
        l += ["Aucune erreur inscrite dans `docs/ERREURS_CONNUES.md`."]
    l += ["", "## Vérifications indépendantes", ""]
    if verifs is None:
        l += ["Registre `docs/VERIFICATIONS.md` absent."]
    else:
        reg, sans = verifs["registre"], verifs["sans"]
        def compte(lignes, connus, etat):
            return sum(etat_reconnu(x["etat"], connus) == etat for x in lignes)
        a_verifier = [s for s in sans if etat_reconnu(s["etat"], ETATS_SANS_VERIFICATION) == "à vérifier"]
        l += [f"Dans `docs/VERIFICATIONS.md` : {compte(reg, ETATS_REGISTRE, 'close')} close(s), "
              f"{compte(reg, ETATS_REGISTRE, 'en cours')} en cours, {compte(reg, ETATS_REGISTRE, 'ouverte')} "
              f"ouverte(s). Résultats importants sans vérification : **{len(a_verifier)} à vérifier**, "
              f"{compte(sans, ETATS_SANS_VERIFICATION, 'exempté')} exempté(s)."]
        l += _non_reconnus([(f"vérification n° {r['numero']}", r["etat"]) for r in reg
                            if etat_reconnu(r["etat"], ETATS_REGISTRE) is None]
                           + [(f"sans vérification « {s['resultat']} »", s["etat"]) for s in sans
                              if etat_reconnu(s["etat"], ETATS_SANS_VERIFICATION) is None])
        if a_verifier:
            l += [""] + [f"- {s['resultat']}" for s in a_verifier]
    return "\n".join(l) + "\n"


def ecrire(chemin_base: Path, avec_base: bool = True) -> str:
    """Relève tout ce qui est rapide, écrit `docs/TABLEAU_DE_BORD.md` et rend son texte."""
    texte = rediger(lire_releve_tests(), garde_fous(avec_base), mesures(), dernier_releve_console(),
                    cout_du_journal(chemin_base), erreurs(), version_du_code(),
                    datetime.now().isoformat(sep=" ", timespec="minutes"), verifications())
    TABLEAU.parent.mkdir(parents=True, exist_ok=True)
    TABLEAU.write_text(texte, encoding="utf-8", newline="\n")
    return texte

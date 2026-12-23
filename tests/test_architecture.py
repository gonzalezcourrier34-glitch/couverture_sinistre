"""Garde-fou de l'architecture (docs/ARCHITECTURE.md) : les imports entre paquets de `src/couverture/` respectent les
interdits a, c et e (les lettres b et d, propres à la v4, ont été retirées avec elle), sauf les exceptions listées ici
une par une (aucune pour l'instant).

Le test lit les imports du code (module `ast`, sans rien exécuter), y compris ceux écrits dans une fonction. Il ne voit
pas les imports dynamiques (`importlib.import_module`), utilisés seulement par les registres de versions.

Une exception qui n'a plus lieu d'être fait aussi échouer le test : la liste reste exacte."""

import ast
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1] / "src" / "couverture"

# Les couches du code, du bas vers le haut (docs/ARCHITECTURE.md). Un paquet n'importe que des couches plus basses.
COUCHES = {
    "config": 0, "anonymisation": 0,   # le socle
    "migrations": 1, "pg": 1,
    "document": 2, "schema_base": 2,
    "tableau": 3,
    "cli": 4,
}
SOCLE = {p for p, c in COUCHES.items() if c == 0}

# Exceptions connues (docs/ARCHITECTURE.md) : (module, cible, interdit). Celles de la v4 sont parties avec elle.
EXCEPTIONS: set[tuple[str, str, str]] = set()


def imports(racine: Path = RACINE) -> list[tuple[str, str, str]]:
    """(module qui importe, nom importé complet, paquet de la cible) pour chaque import interne à `couverture`."""
    trouves = []
    for f in sorted(racine.rglob("*.py")):
        parties = f.relative_to(racine).with_suffix("").parts
        module = ".".join(parties[:-1] if parties[-1] == "__init__" else parties)
        paquet_du_fichier = module.split(".") if f.name == "__init__.py" else module.split(".")[:-1]
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.ImportFrom):
                if n.level:
                    base = paquet_du_fichier[: len(paquet_du_fichier) - (n.level - 1)]
                    cible = ".".join(base + ([n.module] if n.module else []))
                elif (n.module or "").split(".")[0] == "couverture":
                    cible = n.module.removeprefix("couverture").lstrip(".")
                else:
                    continue
                for a in n.names:
                    complet = f"{cible}.{a.name}" if cible else a.name
                    trouves.append((module, complet, complet.split(".")[0]))
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.split(".")[0] == "couverture" and "." in a.name:
                        complet = a.name.removeprefix("couverture.")
                        trouves.append((module, complet, complet.split(".")[0]))
    return trouves


def module_vise(nom: str) -> str:
    """Le module d'un nom importé : lui-même s'il est un module (`document.controle`), sinon le module qui le définit
    (`migrations.texte_normalise` → `migrations`)."""
    chemin = RACINE.joinpath(*nom.split("."))
    return nom if chemin.with_suffix(".py").exists() or (chemin / "__init__.py").exists() else nom.rpartition(".")[0]


def entorses() -> set[tuple[str, str, str]]:
    """(module, cible, règle franchie) pour chaque import entre paquets qui franchit un interdit."""
    resultat = set()
    for module, cible, paquet_cible in imports():
        paquet = module.split(".")[0]
        if paquet == paquet_cible:
            continue
        vise = module_vise(cible)   # a et c portent sur le module visé, e sur le nom importé
        if paquet in SOCLE:
            resultat.add((module, vise, "a"))
        if COUCHES[paquet_cible] >= COUCHES[paquet]:
            resultat.add((module, vise, "c"))
        if any(x.startswith("_") and not x.startswith("__") for x in cible.split(".")[1:]):
            resultat.add((module, cible, "e"))
    return resultat


def test_chaque_paquet_a_sa_couche():
    paquets = {p.name for p in RACINE.iterdir() if p.is_dir() and (p / "__init__.py").exists()}
    paquets |= {p.stem for p in RACINE.glob("*.py") if p.stem != "__init__"}
    assert paquets == set(COUCHES), "un paquet nouveau doit recevoir sa couche dans docs/ARCHITECTURE.md et ici"


def test_aucun_interdit_franchi_hors_exceptions_connues():
    nouvelles = entorses() - EXCEPTIONS
    assert not nouvelles, f"import interdit (docs/ARCHITECTURE.md) : {sorted(nouvelles)}"


def test_les_exceptions_connues_existent_encore():
    """Une exception corrigée sort de la liste (et de docs/ARCHITECTURE.md)."""
    assert not EXCEPTIONS - entorses(), f"exception qui n'a plus lieu d'être : {sorted(EXCEPTIONS - entorses())}"


def test_le_lecteur_voit_les_imports_relatifs_et_ceux_des_fonctions(tmp_path):
    """Le garde-fou ne vaut que s'il voit les imports : un cas réel relatif à deux niveaux
    (document/regles/versionnage.py), et, dans un petit paquet écrit pour l'occasion (le code n'en a plus), un import
    relatif écrit dans une fonction et un import absolu."""
    assert ("document.regles.versionnage", "migrations.texte_normalise") in {(m, c) for m, c, _ in imports()}
    (tmp_path / "haut").mkdir()
    (tmp_path / "haut" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "haut" / "a.py").write_text("def f():\n    from ..bas import g\n    return g\n", encoding="utf-8")
    (tmp_path / "haut" / "b.py").write_text("import couverture.bas.h\n", encoding="utf-8")
    vus = {(m, c) for m, c, _ in imports(tmp_path)}
    assert {("haut.a", "bas.g"), ("haut.b", "bas.h")} <= vus

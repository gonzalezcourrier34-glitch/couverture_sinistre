"""Version de Python figée (erreur n° 35) : critères P1, P2 et P5.

`.python-version` est la seule source de la version : uv la lit sur ce poste, chez les vérificateurs
et dans la CI. Les autres endroits qui la nomment doivent dire la même chose, et la suite refuse de
tourner avec une autre version.
"""

import re
import sys
import tomllib
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DOCKERFILES = (RACINE / "Dockerfile", RACINE / "deploiement" / "Dockerfile")


def version_figee() -> str:
    """Le contenu de `.python-version` (P1), sans espaces ni ligne vide."""
    fichier = RACINE / ".python-version"
    assert fichier.is_file(), "fichier .python-version absent à la racine du dépôt"
    return fichier.read_text(encoding="utf-8").strip()


def test_p1_version_figee_a_3_12():
    assert version_figee() == "3.12"


def test_p2_pyproject_concorde():
    projet = tomllib.loads((RACINE / "pyproject.toml").read_text(encoding="utf-8"))
    version = version_figee()
    assert projet["project"]["requires-python"] == f">={version}"
    assert projet["tool"]["ruff"]["target-version"] == "py" + version.replace(".", "")


def test_p2_dockerfiles_concordent():
    version = version_figee()
    for chemin in DOCKERFILES:
        images = re.findall(r"^FROM\s+python:(\d+\.\d+)\S*", chemin.read_text(encoding="utf-8"), re.MULTILINE)
        assert images, f"aucune image python dans {chemin.relative_to(RACINE)}"
        assert set(images) == {version}, f"{chemin.relative_to(RACINE)} : {images}"


def test_p5_la_suite_tourne_avec_la_version_figee():
    courante = f"{sys.version_info.major}.{sys.version_info.minor}"
    assert courante == version_figee(), (
        f"tests lancés avec Python {courante}, version figée {version_figee()} : passer par `uv run pytest`"
    )

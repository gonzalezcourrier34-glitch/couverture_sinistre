"""Les tests de base ne sont jamais sautés quand `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1` (conftest.py) : ils échouent."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import BASE_OBLIGATOIRE, sauter_ou_echouer

CONFTEST = Path(__file__).resolve().parent / "conftest.py"


def test_sans_la_variable_le_test_est_saute():
    with pytest.raises(pytest.skip.Exception, match="serveur absent"):
        sauter_ou_echouer("serveur absent", {})


@pytest.mark.parametrize("valeur", ["0", "", "oui", "true"])
def test_seule_la_valeur_1_rend_obligatoire(valeur):
    with pytest.raises(pytest.skip.Exception):
        sauter_ou_echouer("serveur absent", {BASE_OBLIGATOIRE: valeur})


def test_avec_la_variable_le_test_echoue():
    with pytest.raises(pytest.fail.Exception, match="serveur absent ; COUVERTURE_TESTS_BASE_OBLIGATOIRE=1"):
        sauter_ou_echouer("serveur absent", {BASE_OBLIGATOIRE: "1"})


def lancer(dossier: Path, obligatoire: bool) -> str:
    """Un vrai pytest, dans un sous-processus, sur un test qui demande la fixture `base_test` du projet ; le serveur
    de test visé est un port où rien n'écoute. Rend le résumé de pytest."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("COUVERTURE_")}
    env.update({"COUVERTURE_PG_ESSAIS_MOT_DE_PASSE": "x", "COUVERTURE_PG_ESSAIS_HOTE": "127.0.0.1",
                "COUVERTURE_PG_ESSAIS_PORT": "1"})
    if obligatoire:
        env[BASE_OBLIGATOIRE] = "1"
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(dossier)], cwd=dossier,
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    return r.stdout.strip().splitlines()[-1]


def test_serveur_injoignable_de_bout_en_bout(tmp_path):
    """La vraie fixture `base_test` (chargée depuis conftest.py du projet) : sautée sans la variable, en erreur avec."""
    (tmp_path / "conftest.py").write_text(
        "import importlib.util\n"
        f"spec = importlib.util.spec_from_file_location('conftest_projet', {str(CONFTEST)!r})\n"
        "projet = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(projet)\n"
        "base_test = projet.base_test\n", encoding="utf-8")
    (tmp_path / "test_essai.py").write_text("def test_base(base_test):\n    pass\n", encoding="utf-8")
    assert "1 skipped" in lancer(tmp_path, obligatoire=False)
    assert "1 error" in lancer(tmp_path, obligatoire=True)

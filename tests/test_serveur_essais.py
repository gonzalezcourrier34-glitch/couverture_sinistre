"""Le serveur de test séparé (erreur n° 14 ; bdd/SCHEMA.md, « Les tests ») : critères S1 à S3, écrits avant le code.

Un rôle, un droit sur un paramètre ou sur un espace de stockage vaut pour tout le serveur : les tests, `pg --comparer`
et le tableau de bord créent leurs bases jetables sur un serveur à part (`base_essais`, port 5434, marqué
`cluster_name = couverture-essais`), jamais sur celui de la vraie base. Deux garde-fous, sans repli :
- S2 : avant toute connexion, une adresse (hôte et port) égale à celle de la vraie base est refusée ;
- S3 : juste après la connexion, avant toute autre commande, un serveur sans la marque est refusé.
S1 : sans les réglages du serveur de test, aucun test ne se connecte au serveur de la vraie base.

Ces tests n'ouvrent aucune vraie connexion, sauf S1 de bout en bout, qui écoute lui-même à la place de la « vraie
base » et vérifie que personne n'y a frappé."""

import dataclasses
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import BASE_OBLIGATOIRE
from couverture import pg

CONFTEST = Path(__file__).resolve().parent / "conftest.py"
SECRET = "secret-essais-321"


def essais(**en_plus) -> dict[str, str]:
    return {"COUVERTURE_PG_ESSAIS_MOT_DE_PASSE": SECRET, **en_plus}


@pytest.fixture
def aucune_connexion(monkeypatch):
    """Toute tentative de connexion fait échouer le test : le refus doit venir avant."""
    def interdit(*_, **__):
        raise AssertionError("aucune connexion ne doit être tentée")
    monkeypatch.setattr(pg.psycopg, "connect", interdit)


# --- réglages ---------------------------------------------------------------------------------------------------------

def test_reglages_par_defaut():
    p = pg.parametres_essais(essais())
    assert isinstance(p, pg.ParametresEssais)
    assert (p.hote, p.port, p.utilisateur, p.base, p.mot_de_passe) == ("127.0.0.1", 5434, "couverture", "postgres",
                                                                       SECRET)
    assert p.adresse_interdite == ("127.0.0.1", 5433)
    assert SECRET not in repr(p)


def test_reglages_donnes():
    p = pg.parametres_essais(essais(COUVERTURE_PG_ESSAIS_HOTE="essais", COUVERTURE_PG_ESSAIS_PORT="5432",
                                    COUVERTURE_PG_ESSAIS_UTILISATEUR="admin", COUVERTURE_PG_HOTE="base",
                                    COUVERTURE_PG_PORT="5432"))
    assert (p.hote, p.port, p.utilisateur, p.adresse_interdite) == ("essais", 5432, "admin", ("base", 5432))


@pytest.mark.parametrize("env", [
    {},
    {"COUVERTURE_PG_ESSAIS_MOT_DE_PASSE": ""},
    {"COUVERTURE_PG_MOT_DE_PASSE": "ecrit", "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": "lu"},   # S1 : jamais de repli
])
def test_s1_sans_mot_de_passe_du_serveur_de_test_on_s_arrete(env, aucune_connexion):
    with pytest.raises(pg.ErreurPG, match="^COUVERTURE_PG_ESSAIS_MOT_DE_PASSE manque"):
        pg.parametres_essais(env)


@pytest.mark.parametrize("variable", ["COUVERTURE_PG_ESSAIS_PORT", "COUVERTURE_PG_PORT"])
def test_port_qui_n_est_pas_un_nombre(variable):
    with pytest.raises(pg.ErreurPG, match=f"{variable} doit être un nombre"):
        pg.parametres_essais(essais(**{variable: "cinq"}))


# --- S2 : l'adresse de la vraie base est refusée avant toute connexion -----------------------------------------------

@pytest.mark.parametrize("env", [
    essais(COUVERTURE_PG_ESSAIS_PORT="5433"),                                   # le port par défaut de la vraie base
    essais(COUVERTURE_PG_ESSAIS_HOTE="localhost", COUVERTURE_PG_ESSAIS_PORT="5433"),   # même machine, autre nom
    essais(COUVERTURE_PG_ESSAIS_HOTE="::1", COUVERTURE_PG_ESSAIS_PORT="5433"),
    essais(COUVERTURE_PG_PORT="5434"),                                          # la vraie base déplacée sur 5434
    essais(COUVERTURE_PG_HOTE="base", COUVERTURE_PG_PORT="5432",
           COUVERTURE_PG_ESSAIS_HOTE="BASE", COUVERTURE_PG_ESSAIS_PORT="5432"),  # depuis le conteneur app
], ids=["port-5433", "localhost", "ipv6", "vraie-base-sur-5434", "conteneur"])
def test_s2_adresse_de_la_vraie_base_refusee(env, aucune_connexion):
    with pytest.raises(pg.ErreurPG, match="^refus : le serveur de test aurait l'adresse de la vraie base"):
        pg.parametres_essais(env)


def test_s2_temoin_une_autre_adresse_passe():
    """Témoin de S2 : la même vraie base, un autre port de test ; les réglages sont acceptés."""
    assert pg.parametres_essais(essais(COUVERTURE_PG_ESSAIS_PORT="5435")).port == 5435


def test_s2_parametres_modifies_apres_coup_refuses_a_l_ouverture(aucune_connexion):
    """Des paramètres de test dont l'adresse a été changée ensuite (`dataclasses.replace`) gardent leur adresse
    interdite : `pg.ouvrir` les refuse avant toute connexion, comme `ouvrir_lecteur`."""
    p = dataclasses.replace(pg.parametres_essais(essais()), port=5433)
    for ouvrir in (pg.ouvrir, pg.ouvrir_lecteur):
        with pytest.raises(pg.ErreurPG, match="^refus : le serveur de test aurait l'adresse de la vraie base"):
            ouvrir(p)


# --- S3 : un serveur sans la marque est refusé après la connexion, avant toute autre commande -------------------------

class FausseConnexion:
    """Une connexion simulée : relève chaque commande ; `SHOW cluster_name` rend `marque`."""

    def __init__(self, marque: str):
        self.marque, self.commandes, self.fermee = marque, [], False

    def execute(self, sql, *_):
        self.commandes.append(sql)
        valeur = self.marque if sql == "SHOW cluster_name" else ""
        return type("Resultat", (), {"fetchone": lambda _s: (valeur,)})()

    def rollback(self):
        self.commandes.append("ROLLBACK")

    def close(self):
        self.fermee = True


@pytest.fixture
def fausse(monkeypatch):
    def fabriquer(marque):
        cx = FausseConnexion(marque)
        monkeypatch.setattr(pg.psycopg, "connect", lambda **_: cx)
        return cx
    return fabriquer


@pytest.mark.parametrize("marque", ["", "couverture", "couverture-essais ", "Couverture-essais"])
@pytest.mark.parametrize("ouvrir", [pg.ouvrir, pg.ouvrir_lecteur], ids=["ouvrir", "ouvrir_lecteur"])
def test_s3_serveur_sans_la_marque_refuse(fausse, marque, ouvrir):
    cx = fausse(marque)
    p = pg.parametres_essais(essais())
    if ouvrir is pg.ouvrir_lecteur:
        p = dataclasses.replace(p, utilisateur=pg.LECTEUR)
    with pytest.raises(pg.ErreurPG) as e:
        ouvrir(p)
    assert str(e.value) == (f"refus : le serveur 127.0.0.1:5434 ne porte pas la marque du serveur de test "
                            f"(cluster_name = « {marque} », attendu « couverture-essais ») ; les tests et les bases "
                            "jetables ne vont jamais sur le serveur de la vraie base (erreur n° 14).")
    assert cx.commandes == ["SHOW cluster_name"] and cx.fermee


@pytest.mark.parametrize("ouvrir", [pg.ouvrir, pg.ouvrir_lecteur], ids=["ouvrir", "ouvrir_lecteur"])
def test_s3_temoin_la_marque_passe_en_premier(fausse, ouvrir):
    """Témoin de S3 : avec la marque, la connexion est rendue (pour `ouvrir_lecteur`, les contrôles de `lecteur`
    viennent ensuite) ; la marque est lue en premier, et sa transaction est close avant de rendre la main."""
    cx = fausse(pg.MARQUE_ESSAIS)
    p = pg.parametres_essais(essais())
    if ouvrir is pg.ouvrir:
        assert ouvrir(p) is cx and not cx.fermee
    else:
        with pytest.raises(pg.ErreurPG, match="n'est pas en lecture seule"):   # la fausse rend "" partout ailleurs
            ouvrir(dataclasses.replace(p, utilisateur=pg.LECTEUR))
    assert cx.commandes[:2] == ["SHOW cluster_name", "ROLLBACK"]


def test_s3_parametres_ordinaires_sans_garde_fou(fausse):
    """La vraie base s'ouvre avec des paramètres ordinaires : ni marque demandée, ni commande en plus."""
    cx = fausse("")
    assert pg.ouvrir(pg.Parametres("127.0.0.1", 5433, "couverture", "couverture", "x")) is cx
    assert cx.commandes == []


# --- S1 de bout en bout : la vraie fixture `base_test`, sans les réglages de test -------------------------------------

def lancer(dossier: Path, env: dict[str, str]) -> str:
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(dossier)], cwd=dossier,
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    return r.stdout.strip().splitlines()[-1]


@pytest.mark.parametrize("obligatoire, attendu", [(False, "1 skipped"), (True, "1 error")])
def test_s1_sans_reglages_de_test_la_vraie_base_n_est_jamais_touchee(tmp_path, obligatoire, attendu):
    """La « vraie base » est ici un port où ce test écoute lui-même, avec tous ses réglages et mots de passe ; les
    réglages du serveur de test manquent. La vraie fixture `base_test` est sautée (ou en erreur si la base est
    obligatoire), et personne n'a frappé à la porte de la « vraie base »."""
    with socket.socket() as vraie_base:
        vraie_base.bind(("127.0.0.1", 0))
        vraie_base.listen()
        vraie_base.setblocking(False)
        env = {k: v for k, v in os.environ.items() if not k.startswith("COUVERTURE_")}
        env.update({"COUVERTURE_PG_HOTE": "127.0.0.1", "COUVERTURE_PG_PORT": str(vraie_base.getsockname()[1]),
                    "COUVERTURE_PG_MOT_DE_PASSE": "ecrit", "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": "lu"})
        if obligatoire:
            env[BASE_OBLIGATOIRE] = "1"
        (tmp_path / "conftest.py").write_text(
            "import importlib.util\n"
            f"spec = importlib.util.spec_from_file_location('conftest_projet', {str(CONFTEST)!r})\n"
            "projet = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(projet)\n"
            "base_test = projet.base_test\n", encoding="utf-8")
        (tmp_path / "test_essai.py").write_text("def test_base(base_test):\n    pass\n", encoding="utf-8")
        assert attendu in lancer(tmp_path, env)
        with pytest.raises(BlockingIOError):
            vraie_base.accept()   # aucune connexion en attente : la « vraie base » n'a jamais été visée

"""Après la vérification n° 11 : délais imposés, base invalide, noms cités, refus d'authentification reconnu strictement.

Critères écrits avant le code (validés par Stéphane le 15 déc. 2026) :
- D1a : la demande de connexion de lecture impose `=0` à chaque délai du serveur (unité de temps, contexte `user` ou
  `backend`) ; liste fermée : un délai nouveau fait échouer la suite, sans ajout automatique ;
- D1b : un délai que le rôle pose sur lui-même est remplacé dans la session du contrôle (source `client`), puis nommé
  par le contrôle des réglages ; `idle_session_timeout` à 1 ms : nommé à chaque essai (constat R1-a) ;
- D2 : `session_preload_libraries`, posé par un administrateur, ne peut pas être imposé : la connexion échoue, et le
  refus donne la raison de PostgreSQL (limite connue, décision 40 ; constat R1-b) ;
- D3 : une base invalide (`datconnlimit = -2`, après un `DROP DATABASE` interrompu) ne compte pas dans le septième
  contrôle, comme une base où les connexions sont interdites (constat C3-a) ;
- D4 : le septième contrôle cite chaque base entre guillemets droits, comme PostgreSQL, un `"` du nom doublé
  (remarque C3-b) ;
- D5 : une base `CONNECTION LIMIT 0` compte toujours (remarque C3-c ; comportement gardé) ;
- D6 : un refus d'authentification n'est reconnu que sur une ligne complète du serveur qui nomme l'utilisateur
  demandé ; tout autre échec, une base dont le nom contient ce texte comprise, est un refus ordinaire qui donne la
  raison de PostgreSQL (remarque R2-a ; libpq ne donne pas de SQLSTATE pour un échec de connexion).

Tout se passe sur le serveur de test : le vrai `lecteur` et la vraie base ne sont jamais touchés."""

import dataclasses
import re
import secrets

import psycopg
import pytest
from conftest import PREFIXE_BASE_TEST, verifier_nom_base_test

from couverture import pg
from test_bdd_012 import _migrer, _session, fabrique  # noqa: F401
from test_lecteur_confine import FIN, _admin, autres_bases  # noqa: F401

UNITES_DE_TEMPS = ("us", "ms", "s", "min", "h", "d")


def _imposes_a_zero() -> set[str]:
    return {nom for nom, valeur in re.findall(r"-c (\S+?)=(\S*)", pg.OPTIONS_DU_CONTROLE) if valeur == "0"}


# --- D1 : délais ----------------------------------------------------------------------------------------------------

def test_d1a_chaque_delai_du_serveur_impose_a_zero(base_test):
    """Témoin : le code d'avant n'en impose que 3 sur 12."""
    with _admin(base_test) as cx:
        delais = {r[0] for r in cx.execute("SELECT name FROM pg_settings WHERE unit = ANY(%s) "
                                           "AND context IN ('user', 'backend')", (list(UNITES_DE_TEMPS),))}
    manquants = sorted(delais - _imposes_a_zero())
    assert not manquants, (
        f"délai(s) du serveur non imposé(s) à 0 dans la connexion de lecture : {', '.join(manquants)}. Avant de "
        "l'ajouter à pg.DELAIS_IMPOSES, vérifier dans la documentation de PostgreSQL que 0 veut bien dire « désactivé » "
        "(ou « valeur du système ») pour ce réglage ; pas d'ajout automatique.")
    assert _imposes_a_zero() <= delais, "un réglage imposé à 0 n'est pas un délai du serveur (faute de nom ?)"


DELAIS_DU_ROLE = ["statement_timeout", "transaction_timeout", "idle_in_transaction_session_timeout",
                  "idle_session_timeout", "lock_timeout", "tcp_user_timeout", "tcp_keepalives_idle",
                  "tcp_keepalives_interval", "client_connection_check_interval", "vacuum_cost_delay",
                  "wal_sender_timeout"]


@pytest.mark.parametrize("reglage", DELAIS_DU_ROLE)
def test_d1b_delai_pose_par_le_role_remplace_puis_nomme(fabrique, reglage):
    """Témoin : avec le code d'avant, la session du contrôle garde le réglage du rôle (source `user`) pour 8 des 11."""
    p = fabrique()
    with _session(p, levee=True) as cx:
        cx.execute(f"ALTER ROLE {p.utilisateur} SET {reglage} = 1")
    with pg.ouvrir(p, options=pg.OPTIONS_DU_CONTROLE) as cx:
        assert cx.execute("SELECT source FROM pg_settings WHERE name = %s", (reglage,)).fetchone()[0] == "client"
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value) == (f"refus de lire comme « {p.utilisateur} » : ses réglages ne sont pas ceux de la migration "
                            f"011 : {reglage}=1 (toutes les bases){FIN}")


def test_d1b_idle_session_timeout_nomme_a_chaque_essai(fabrique):
    """Constat R1-a : à 1 ms, le code d'avant voyait la session fermée pendant le contrôle, une fois sur cinq ou plus."""
    p = fabrique()
    with _session(p, levee=True) as cx:
        cx.execute(f"ALTER ROLE {p.utilisateur} SET idle_session_timeout = 1")
    for _ in range(20):
        with pytest.raises(pg.ErreurPG) as e:
            pg.ouvrir_lecteur(p)
        assert "idle_session_timeout=1 (toutes les bases)" in str(e.value)


# --- D2 : session_preload_libraries ---------------------------------------------------------------------------------

def test_d2_session_preload_libraries_ni_imposable_ni_nomme(fabrique, base_test):
    """Limite connue (pas de témoin : le comportement ne change pas)."""
    p = fabrique()
    with pytest.raises(psycopg.OperationalError, match='permission denied to set parameter "session_preload_libraries"'):
        pg.ouvrir(p, options="-c session_preload_libraries=").close()
    with _admin(base_test) as cx:
        cx.execute(f"ALTER ROLE {p.utilisateur} SET session_preload_libraries = 'essai_inexistante'")
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    message = str(e.value)
    assert message.startswith(f"refus de lire comme « {p.utilisateur} » : le contrôle n'a pas pu se faire : ")
    assert 'could not access file "essai_inexistante"' in message and message.endswith(FIN)
    assert p.mot_de_passe not in message and e.value.__cause__ is None and e.value.__context__ is None


# --- D3 à D5 : septième contrôle ------------------------------------------------------------------------------------

def test_d3_base_invalide_ne_compte_pas(fabrique, base_test, autres_bases):
    """Témoin : le code d'avant refuse en nommant la base invalide. L'état d'une base après un `DROP DATABASE`
    interrompu est simulé dans le catalogue, sur une base jetable du serveur de test (effacée ensuite)."""
    p = fabrique()
    invalide = autres_bases()
    with _admin(base_test) as cx:
        cx.execute("UPDATE pg_database SET datconnlimit = -2 WHERE datname = %s", (invalide,))
        with pytest.raises(psycopg.OperationalError, match="invalid database"):
            pg.ouvrir(dataclasses.replace(p, base=invalide)).close()
    with pg.ouvrir_lecteur(p) as cx:
        assert cx.execute("SHOW transaction_read_only").fetchone()[0] == "on"


@pytest.fixture
def base_au_nom_difficile(base_test):
    """Une base jetable dont le nom contient une virgule, une apostrophe et un guillemet droit ; effacée à la fin."""
    nom = PREFIXE_BASE_TEST + secrets.token_hex(4) + ' B, \'c"d'
    verifier_nom_base_test(nom)
    ident = '"' + nom.replace('"', '""') + '"'
    with _admin(base_test) as cx:
        cx.execute(f"CREATE DATABASE {ident}")
    try:
        yield nom
    finally:
        with _admin(base_test) as cx:
            cx.execute(f"DROP DATABASE IF EXISTS {ident} WITH (FORCE)")


def test_d4_bases_citees_entre_guillemets_droits(fabrique, autres_bases, base_au_nom_difficile):
    """Témoin : le code d'avant écrit les noms sans guillemets (« … B, 'c"d, couverture_test_… »)."""
    p = fabrique()
    simple = autres_bases()
    attendu = ", ".join('"' + n.replace('"', '""') + '"' for n in sorted([simple, base_au_nom_difficile]))
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value) == (f"refus de lire comme « {p.utilisateur} » : il peut se connecter à une autre base : "
                            f"{attendu}{FIN}")


def test_d5_connection_limit_0_compte_toujours(fabrique, base_test, autres_bases):
    """Comportement gardé (pas de témoin) : le propriétaire ou un superutilisateur peut lever la limite."""
    p = fabrique()
    limitee = autres_bases()
    with _admin(base_test) as cx:
        cx.execute(f'ALTER DATABASE "{limitee}" WITH CONNECTION LIMIT 0')
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value).endswith(f'il peut se connecter à une autre base : "{limitee}"{FIN}')


# --- D6 : refus d'authentification reconnu strictement --------------------------------------------------------------

def test_d6_base_dont_le_nom_contient_le_texte_du_refus(fabrique):
    """Remarque R2-a. Témoin : le code d'avant lève AuthentificationRefusee (« mot de passe faux … »)."""
    p = fabrique()
    piege = dataclasses.replace(p, base=f'{PREFIXE_BASE_TEST}absente password authentication failed for user '
                                        f'"{p.utilisateur}"')
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(piege)
    assert type(e.value) is pg.ErreurPG
    assert "le contrôle n'a pas pu se faire" in str(e.value) and "does not exist" in str(e.value)


def test_d6_mot_de_passe_faux_et_nologin_restent_des_refus_d_authentification(fabrique, base_test):
    p = fabrique()
    with pytest.raises(pg.AuthentificationRefusee):
        pg.ouvrir_lecteur(dataclasses.replace(p, mot_de_passe="pas-le-bon-" + secrets.token_hex(4)))
    with _admin(base_test) as cx:
        cx.execute(f"ALTER ROLE {p.utilisateur} NOLOGIN")
    with pytest.raises(pg.AuthentificationRefusee):
        pg.ouvrir_lecteur(p)


P = pg.Parametres(hote="127.0.0.1", port=5433, utilisateur=pg.LECTEUR, base="couverture",
                  mot_de_passe="secret-de-test-d6")
LIGNE = 'connection failed: connection to server at "127.0.0.1", port 5433 failed: FATAL:  '


@pytest.mark.parametrize("texte, authentification", [
    (LIGNE + 'password authentication failed for user "lecteur"', True),
    (LIGNE + 'role "lecteur" is not permitted to log in', True),
    (LIGNE + 'password authentication failed for user "autre"', False),           # pas l'utilisateur demandé
    (LIGNE + 'database "x password authentication failed for user "lecteur"" does not exist', False),
    (LIGNE + "l'authentification par mot de passe a échoué pour l'utilisateur « lecteur »", False),   # autre langue
])
def test_d6_ligne_complete_et_utilisateur_demande(monkeypatch, texte, authentification):
    """Témoin : le code d'avant reconnaît aussi l'utilisateur « autre » et la base piège."""
    def connect(**_):
        raise psycopg.OperationalError(texte)
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(P)
    assert (type(e.value) is pg.AuthentificationRefusee) is authentification
    if not authentification:
        assert str(e.value) == f"refus de lire comme « lecteur » : le contrôle n'a pas pu se faire : {texte}{FIN}"
    assert P.mot_de_passe not in str(e.value)

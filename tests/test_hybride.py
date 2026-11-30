"""Le moteur hybride, avec un modèle factice. 7.257 : les garanties choisies par les règles, et l'avocat du diable
qui relit chaque « couvert » pour y chercher une raison de refuser. 7.259 : un modèle rapide pour choisir les
chapitres et relire les obstacles des règles, un seul jugement par le grand modèle, pas de relance."""

from test_clauses import DECLARATION, Modele, base, jugements  # noqa: F401  (base : la fixture)

from couverture.analyse import avocat, clauses
from couverture.models import Decision

COUVRE = jugements(**{"3_1_2_1": "couvre"})


def raison(clause="3.1.2.2", effet="a_verifier", contrat="Les objets non fixés", declaration="",
           question="Les chaises étaient-elles fixées ?"):
    return {"clause": clause, "effet": effet, "extrait_contrat": contrat, "extrait_declaration": declaration,
            "question": question, "motif": ""}


def test_les_regles_choisissent_les_garanties_et_le_modele_ne_designe_pas(base):
    """Avec des garanties trouvées par les règles, le premier appel est le jugement : pas de désignation."""
    modele = Modele(COUVRE)
    lu = clauses.lire(base, "c1", modele, DECLARATION, regles=Decision.COUVERT, renfort=["3.1.2.1"],
                      designation="regles")
    assert lu.designation == "regles" and lu.designes == ["3.1.2.1"] and lu.ajoutes == []
    assert len(modele.recus) == 1 and modele.recus[0][0] == clauses.SYSTEME_JUGEMENT
    assert lu.decision == Decision.COUVERT and lu.plaidoirie is None, "sans avocat, rien de plus"


def test_sans_garantie_des_regles_le_modele_designe(base):
    """Les règles n'ont rien trouvé : on revient à la désignation par le modèle, comme la lecture des clauses."""
    modele = Modele({"chapitres": ["3.1.2.1"], "motif": ""}, COUVRE)
    lu = clauses.lire(base, "c1", modele, DECLARATION, regles=Decision.COUVERT, renfort=[], designation="regles")
    assert lu.designation == "modele" and modele.recus[0][0] == clauses.SYSTEME_DESIGNATION


def test_l_avocat_qui_trouve_une_raison_retire_le_couvert(base):
    """Les deux moteurs disent « couvert » ; l'avocat cite une condition que la déclaration ne montre pas remplie :
    « à préciser », avec sa question, et jamais « non couvert »."""
    modele = Modele(COUVRE, {"raisons": [raison()]})
    lu = clauses.lire(base, "c1", modele, DECLARATION, regles=Decision.COUVERT, renfort=["3.1.2.1"],
                      designation="regles", avocat_du_diable=True)
    assert lu.decision == Decision.INCERTAIN and "avocat du diable" in lu.desaccord
    assert [r.clause_id for r in lu.plaidoirie.raisons] == ["3.1.2.2"]
    assert "Les chaises étaient-elles fixées ?" in lu.etat.questions
    systeme, envoi = modele.recus[1]
    assert systeme == avocat.SYSTEME_AVOCAT and "[3.1.2.2] (à relire)" in envoi and envoi.endswith(DECLARATION)
    assert "[3.1.2.1] « La Compagnie assure contre la tempête »" in envoi, "la garantie trouvée est rappelée"


def test_une_raison_mal_citee_ne_retire_rien(base):
    """Une raison dont la phrase n'est pas dans la clause est écartée, comme un jugement : le couvert tient."""
    modele = Modele(COUVRE, {"raisons": [raison(contrat="une phrase que le contrat ne contient pas")]})
    lu = clauses.lire(base, "c1", modele, DECLARATION, regles=Decision.COUVERT, renfort=["3.1.2.1"],
                      designation="regles", avocat_du_diable=True)
    assert lu.decision == Decision.COUVERT and lu.plaidoirie.raisons == [] and lu.plaidoirie.defauts


def test_une_exclusion_etablie_devient_une_question_sur_l_exclusion(base):
    """Une exclusion que la déclaration établit, sans question : la question confirme l'exclusion citée. La réponse
    reste « à préciser » : l'avocat ne refuse pas à la place du jugement."""
    modele = Modele(COUVRE, {"raisons": [raison(effet="exclut", declaration="Rien n'était fixé", question="")]})
    lu = clauses.lire(base, "c1", modele, DECLARATION, regles=Decision.COUVERT, renfort=["3.1.2.1"],
                      designation="regles", avocat_du_diable=True)
    assert lu.decision == Decision.INCERTAIN
    assert any(q.startswith("L'exclusion de l'art. 3.1.2.2 s'applique-t-elle") for q in lu.etat.questions)


def test_l_avocat_ne_plaide_que_contre_un_couvert(base):
    """Un refus ou un doute ne sont pas relus : pas d'appel de plus."""
    modele = Modele(jugements(**{"3_1_2_1": "couvre", "3_1_2_2": "exclut"}))
    lu = clauses.lire(base, "c1", modele, DECLARATION, regles=Decision.COUVERT, renfort=["3.1.2.1"],
                      designation="regles", avocat_du_diable=True)
    assert lu.decision == Decision.NON_COUVERT and lu.plaidoirie is None and len(modele.recus) == 1


def test_la_commande_hybride_demande_les_regles_et_garde_son_bilan_a_part():
    """`--hybride` sans `--regles` s'arrête ; avec, le bilan prend le suffixe _hybride, après la consigne rejouée."""
    import argparse

    import pytest

    from couverture.cli import juger

    sans = argparse.Namespace(passage=1, consigne_jugement=None, brut=False, regles=False, hybride=True)
    with pytest.raises(SystemExit) as arret:
        juger._suffixe_et_mode(sans)
    assert "--regles" in str(arret.value)
    avec = argparse.Namespace(passage=2, consigne_jugement=None, brut=False, regles=True, hybride=True)
    assert juger._suffixe_et_mode(avec) == ("_hybride2_p2", False), "« _hybride » reste l'essai de 7.258"
    avocat_ = argparse.Namespace(passage=1, consigne_jugement=None, brut=False, regles=True, hybride=True, avocat=True)
    assert juger._suffixe_et_mode(avocat_) == ("_hybride2_avocat", False)
    seul = argparse.Namespace(passage=1, consigne_jugement=None, brut=False, regles=True, hybride=False, avocat=True)
    with pytest.raises(SystemExit):
        juger._suffixe_et_mode(seul)
    rejeu = argparse.Namespace(passage=1, consigne_jugement=None, brut=False, regles=True, hybride=True, rejouer=True)
    with pytest.raises(SystemExit):
        juger._suffixe_et_mode(rejeu)


def test_le_modele_rapide_choisit_les_chapitres_le_grand_ne_fait_que_juger(base):
    """7.259 : la désignation part au modèle rapide, les chapitres des règles s'y ajoutent ; le grand modèle reçoit
    un seul appel, le jugement."""
    rapide, grand = Modele({"chapitres": ["3.1.2"], "motif": ""}), Modele(COUVRE)
    lu = clauses.lire(base, "c1", grand, DECLARATION, regles=lambda: Decision.COUVERT, renfort=lambda: ["3.1.2.1"],
                      llm_designation=rapide, llm_arbitrage=rapide, relancer=False)
    assert rapide.recus[0][0] == clauses.SYSTEME_DESIGNATION and len(rapide.recus) == 1
    assert len(grand.recus) == 1 and grand.recus[0][0] == clauses.SYSTEME_JUGEMENT
    assert lu.decision == Decision.COUVERT


def test_sans_relance_une_clause_oubliee_laisse_a_preciser(base):
    """7.259 : l'exclusion oubliée n'est pas redemandée ; la réponse reste à préciser, sans un appel de plus."""
    premiere = jugements(**{"3_1_2_1": "couvre"})
    premiere["jugements"] = [j for j in premiere["jugements"] if j["clause"] != "3.1.2.2"]
    rapide, grand = Modele({"chapitres": ["3.1.2"], "motif": ""}), Modele(premiere)
    lu = clauses.lire(base, "c1", grand, DECLARATION, llm_designation=rapide, relancer=False)
    assert len(grand.recus) == 1 and lu.relancees == [] and "3.1.2.2" in lu.etat.manquants
    assert lu.decision == Decision.INCERTAIN


def test_le_modele_rapide_relit_les_obstacles_des_regles(base):
    """7.259 : la relecture ciblée part au modèle rapide ; le « couvert » tient sur la même citation exacte."""
    from test_clauses import condition, resultat_des_regles

    from couverture.models import EtatCondition as E

    regles = resultat_des_regles(Decision.INCERTAIN,
                                 condition("exclusion", "3.1.2.2", E.INCONNUE, "Les objets étaient-ils non fixés ?"))
    revue = {"obstacles": [{"numero": 1, "avis": "ecarte",
                            "extrait_declaration": "La tempête de samedi a emporté mes chaises de jardin"}]}
    rapide, grand = Modele({"chapitres": ["3.1.2"], "motif": ""}, revue), Modele(COUVRE)
    lu = clauses.lire(base, "c1", grand, DECLARATION, regles=regles, llm_designation=rapide, llm_arbitrage=rapide,
                      relancer=False)
    assert lu.decision == Decision.COUVERT and len(grand.recus) == 1
    assert rapide.recus[1][0] == clauses.SYSTEME_ARBITRAGE


def test_la_commande_hybride_fait_tourner_les_regles_et_compte_le_modele_rapide(base, monkeypatch, capsys, tmp_path):
    """`juger --hybride` : les règles dans leur fil, le modèle rapide pour la désignation, le grand pour le jugement ;
    la sortie dit le temps des règles et ce qu'a coûté le modèle rapide."""
    import argparse
    from types import SimpleNamespace

    from test_clauses import resultat_des_regles

    from couverture import llm
    from couverture.cli import commun, juger

    rapide, grand = Modele({"chapitres": ["3.1.2"], "motif": ""}), Modele(COUVRE)
    monkeypatch.setattr(llm, "MistralLLM", lambda modele, **_: rapide if modele == "petit" else grand)
    chaine = SimpleNamespace(analyser=lambda sinistre: resultat_des_regles(Decision.COUVERT))
    monkeypatch.setattr(commun, "chaine", lambda base, contrat: chaine)
    a = argparse.Namespace(contrat="c1", sinistre=DECLARATION, jeu=None, cas=[], modele="grand", regles=True,
                           detail=False, echantillon=0, mesure_finale=False, paralleles=1, rejouer=False, hybride=True,
                           modele_rapide="petit", avocat=False)
    assert juger.executer(a, base, tmp_path) == 0
    sortie = capsys.readouterr().out
    assert sortie.startswith("COUVERT") and "hybride : règles" in sortie and "modèle rapide 1 appels" in sortie
    assert len(grand.recus) == 1 and grand.recus[0][0] == clauses.SYSTEME_JUGEMENT

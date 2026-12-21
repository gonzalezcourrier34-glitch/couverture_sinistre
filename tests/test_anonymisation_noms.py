"""La détection des vrais noms (`couverture noms`, erreur n° 57), sur une fausse liste de noms inventés.

Le vrai fichier `noms.prive.json` n'est jamais lu ici : `COUVERTURE_NOMS` désigne une liste écrite dans `tmp_path`.
Témoin de l'erreur n° 57 : l'ancien `essais/outils/verif_noms.py` cherchait les motifs mot pour mot et ne trouvait pas
une marque écrite dans une expression régulière ; ici, la même situation doit donner « TROUVÉ ».
"""

from __future__ import annotations

import json

import pytest

from couverture import cli
from couverture.contrat import anonymisation

FAUX_NOM = "Zorglub"
LISTE = {
    "_lisezmoi": "ignoré : une clé qui commence par « _ » n'est pas un contrat",
    "assureur-z-habitation-2025": [
        {"motif": "Mutuelle Zorglub S.A.", "par": "Assureur Z"},
        # la marque seule n'est écrite que dans une expression régulière, avec une condition sur le mot suivant
        {"motif": r"Zorg(?:lub)?\s+(?=Assurances)", "par": "Assureur Z ", "regex": True},
        {"motif": r"12, rue Quiproquo - \d{5} Nulleville", "par": "[adresse]", "regex": True},
        {"motif": r"R\.C\.S\. Nulleville B ?\d+", "par": "R.C.S. [numéro]", "regex": True},
        {"motif": r"(?i)Zorg Assistance", "par": "l'assisteur", "regex": True},   # écrit sans tenir compte de la casse
    ],
    # un faux assureur dont le nom est aussi un mot courant des contrats d'habitation (le pignon d'une maison)
    "assureur-w-habitation-2023": [{"motif": r"Pignon(?=\s+Assurances)", "par": "Assureur W", "regex": True}],
    "*": [{"motif": "Conditions générales", "par": "Conditions générales"}],
    "detecter": {"assureur-z-habitation-2025": ["Zorglub"], "assureur-y-habitation-2015": ["Groupe Plouf"],
                 "assureur-w-habitation-2023": [{"forme": "Pignon", "casse": True}]},
}


@pytest.fixture
def liste(tmp_path, monkeypatch):
    """La fausse liste, désignée par `COUVERTURE_NOMS` ; rend une fonction qui écrit un fichier à examiner."""
    f = tmp_path / "noms.faux.json"
    f.write_text(json.dumps(LISTE, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("COUVERTURE_NOMS", str(f))

    def ecrire(nom: str, texte: str):
        chemin = tmp_path / nom
        chemin.write_text(texte, encoding="utf-8")
        return chemin

    return ecrire


def lancer(tmp_path, *fichiers) -> int:
    return cli.main(["--donnees", str(tmp_path), "--base", str(tmp_path / "b.sqlite"), "noms", *map(str, fichiers)])


@pytest.mark.parametrize("texte, contrat, lignes", [
    ("Une ligne.\nChez Zorglub, on assure.\n", "assureur-z-habitation-2025", [2]),        # forme de « detecter »
    ("ZORGLUB en capitales\n", "assureur-z-habitation-2025", [1]),                        # casse ignorée
    ("Signé : Zorg\nAssurances, le 3 mai.\n", "assureur-z-habitation-2025", [1]),         # regex, coupé par la ligne
    ("Siège : 12, rue Quiproquo - 99999 Nulleville\n", "assureur-z-habitation-2025", [1]),  # une adresse identifie
    ("R.C.S. Nulleville B 123\n", "assureur-z-habitation-2025", [1]),                     # une immatriculation aussi
    ("Appeler ZORG ASSISTANCE.\n", "assureur-z-habitation-2025", [1]),                     # motif écrit avec (?i)
    ("Le contrat\nPignon Assurances\n", "assureur-w-habitation-2023", [2]),                # nom-mot courant, majuscule
    ("Chez Pignon, on assure.\n", "assureur-w-habitation-2023", [1]),                      # forme « casse »
    ("Le groupe\nplouf rachète.\n", "assureur-y-habitation-2015", [1]),                    # contrat sans motif (E à J)
])
def test_un_faux_nom_est_trouve(liste, tmp_path, capsys, texte, contrat, lignes):
    f = liste("a.txt", texte)
    assert lancer(tmp_path, f) == 1
    sortie = capsys.readouterr().out
    assert f"TROUVÉ dans {f}" in sortie and f"{contrat} : lignes {', '.join(map(str, lignes))}" in sortie


@pytest.mark.parametrize("texte", [
    "Un texte sans aucun nom.\n",
    "Assureur Z couvre le vol.\n",              # le remplacement anonyme (« par ») n'est pas un vrai nom
    "Les Zorglubiens votent.\n",                # une forme de « detecter » dans un autre mot
    "Conditions générales du contrat.\n",       # un motif commun à tous (« * ») n'est pas cherché
    "Écrire à info@exemple.lu ou au 01 23 45 67 89.\n",   # les motifs génériques du code non plus
    "Le mur pignon est fissuré ; le pignon nord aussi.\n",  # le mot courant, en minuscules, ne sonne pas
    "pignon assurances\n",                                  # le motif de W garde sa casse d'origine
    "r.c.s. nulleville b 123\n",                            # un motif sans (?i) garde sa casse, comme au masquage
])
def test_rien_n_est_trouve(liste, tmp_path, capsys, texte):
    assert lancer(tmp_path, liste("a.txt", texte)) == 0
    assert "TROUVÉ" not in capsys.readouterr().out


def test_la_sortie_n_affiche_jamais_un_nom_ni_un_motif(liste, tmp_path, capsys):
    f = liste("a.txt", "Mutuelle Zorglub S.A., 12, rue Quiproquo - 99999 Nulleville, Groupe Plouf, Pignon.\n")
    assert lancer(tmp_path, f) == 1
    sortie = capsys.readouterr()
    for interdit in ("zorg", "plouf", "quiproquo", "nulleville", "mutuelle", "pignon"):
        assert interdit not in (sortie.out + sortie.err).replace(str(f).lower(), "").lower(), interdit


@pytest.mark.parametrize("liste_privee, message", [
    ({}, "la liste est vide"),
    ({"*": [{"motif": "X", "par": "Y"}]}, "la liste est vide"),
    ({"assureur-z-habitation-2025": [{"motif": "Zorg(", "par": "Z", "regex": True}]}, "motif n° 1 : illisible"),
    ({"assureur-z-habitation-2025": [{"par": "Z"}]}, "motif n° 1 : illisible"),
    ({"assureur-z-habitation-2025": "Zorglub"}, "une liste de motifs est attendue"),
    ({"detecter": {"assureur-z-habitation-2025": [""]}}, "forme n° 1 : vide ou illisible"),
    ({"detecter": {"assureur-z-habitation-2025": [{"forme": "Zorglub", "casse": "oui"}]}}, "forme n° 1 : vide ou"),
    ({"detecter": {"assureur-z-habitation-2025": [{"nom": "Zorglub"}]}}, "forme n° 1 : vide ou illisible"),
])
def test_impossible_de_conclure(tmp_path, monkeypatch, capsys, liste_privee, message):
    f = tmp_path / "noms.faux.json"
    f.write_text(json.dumps(liste_privee), encoding="utf-8")
    monkeypatch.setenv("COUVERTURE_NOMS", str(f))
    texte = tmp_path / "a.txt"
    texte.write_text("Zorglub\n", encoding="utf-8")
    assert lancer(tmp_path, texte) == 2
    sortie = capsys.readouterr().out
    assert message in sortie and "TROUVÉ" not in sortie and "Zorg(" not in sortie


def test_liste_absente_ou_fichier_illisible(liste, tmp_path, monkeypatch, capsys):
    utf16 = tmp_path / "log.txt"
    utf16.write_text("Zorglub\n", encoding="utf-16")   # ce qu'écrit `git log > fichier` dans PowerShell 5
    assert lancer(tmp_path, utf16) == 2
    assert "pas en UTF-8" in capsys.readouterr().out
    monkeypatch.setenv("COUVERTURE_NOMS", str(tmp_path / "absent.json"))
    assert lancer(tmp_path, liste("a.txt", "Zorglub\n")) == 2


def test_la_cle_detecter_ne_change_pas_l_anonymisation():
    """La clé « detecter » ne sert qu'à la détection : ni le masquage ni l'empreinte d'un contrat ne bougent."""
    sans = {k: v for k, v in LISTE.items() if k != "detecter"}
    contrat = "assureur-z-habitation-2025"
    assert anonymisation.empreinte(LISTE, contrat) == anonymisation.empreinte(sans, contrat)
    texte = "Mutuelle Zorglub S.A., 12, rue Quiproquo - 99999 Nulleville.\nZorg Assurances."
    avec_regles, sans_regles = anonymisation.motifs(LISTE, contrat), anonymisation.motifs(sans, contrat)
    assert anonymisation.masquer(texte, avec_regles) == anonymisation.masquer(texte, sans_regles)
    assert anonymisation.motifs(LISTE, "assureur-y-habitation-2015") == []   # pas d'entrée : rien n'est masqué


def test_le_masquage_reste_sensible_a_la_casse():
    """Le masquage ne change pas (même règle qu'avant la n° 57) ; la détection suit la même casse pour les motifs."""
    regles = anonymisation.motifs(LISTE, "assureur-z-habitation-2025")
    assert anonymisation.masquer("mutuelle zorglub s.a.", regles) == ("mutuelle zorglub s.a.", 0)
    assert anonymisation.masquer("Mutuelle Zorglub\nS.A.", regles) == ("Assureur Z", 1)

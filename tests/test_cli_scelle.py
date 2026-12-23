"""`couverture scelle` : les empreintes du jeu de test scellé (critères S1 à S8, plan du 23 déc. 2026).

Aucun vrai PDF ici : les « PDF » sont des octets fabriqués dans `tmp_path`, et la liste des noms est une fausse liste
désignée par `COUVERTURE_NOMS`. Le dossier scellé n'est jamais lu par ces tests.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path

import pytest

from couverture import cli
from couverture.cli import scelle

FAUX_NOM = "Zorglub"
LISTE = {"assureur-z-habitation-2025": [{"motif": "Mutuelle Zorglub S.A.", "par": "Assureur Z"}],
         "detecter": {"assureur-z-habitation-2025": ["Zorglub"]}}
VIDE = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"  # SHA-256 de zéro octet


@pytest.fixture
def lieux(tmp_path, monkeypatch):
    """Un dossier de « PDF » fabriqués, un dossier de données et la fausse liste des noms."""
    noms = tmp_path / "noms.faux.json"
    noms.write_text(json.dumps(LISTE, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("COUVERTURE_NOMS", str(noms))
    dossier = tmp_path / "scelle_essai"
    dossier.mkdir()
    (dossier / "assureur_k_habitation_2026.pdf").write_bytes(b"%PDF-1.7 contenu secret k\n" * 1000)
    (dossier / "assureur_l_habitation_2025.pdf").write_bytes(b"%PDF-1.4 contenu secret l\n")
    return dossier, tmp_path / "donnees", tmp_path / "scelle.json"


def lancer(donnees: Path, *args: str) -> int:
    """La commande seule, par son propre analyseur : `cli.main` chargerait `.env`, inutile ici."""
    p = argparse.ArgumentParser()
    scelle.ajouter(p.add_subparsers())
    a = p.parse_args(["scelle", *args])
    return a.executer(a, donnees)


def empreintes(lieux_, *options: str) -> int:
    dossier, donnees, manifeste = lieux_
    return lancer(donnees, "--empreintes", str(dossier), "--manifeste", str(manifeste), *options)


def verifier(lieux_) -> int:
    dossier, donnees, manifeste = lieux_
    return lancer(donnees, "--verifier", str(dossier), "--manifeste", str(manifeste))


def test_la_commande_est_enregistree():
    assert scelle in cli.COMMANDES


# S1 : l'empreinte est celle de hashlib sur tout le fichier


def test_s1_valeur_connue_fichier_vide(tmp_path):
    f = tmp_path / "vide.pdf"
    f.write_bytes(b"")
    assert scelle.empreinte(f) == VIDE


def test_s1_tout_le_fichier_meme_au_dela_d_un_bloc(tmp_path):
    octets = bytes(range(256)) * 50_000  # 12,8 Mo : plusieurs blocs de lecture
    f = tmp_path / "gros.pdf"
    f.write_bytes(octets)
    assert scelle.empreinte(f) == hashlib.sha256(octets).hexdigest()


def test_s1_manifeste(lieux):
    dossier, _, manifeste = lieux
    assert empreintes(lieux) == 0
    m = json.loads(manifeste.read_text(encoding="utf-8"))
    attendu = {f.name: (hashlib.sha256(f.read_bytes()).hexdigest(), f.stat().st_size) for f in dossier.iterdir()}
    assert {e["nom"]: (e["empreinte"], e["taille_octets"]) for e in m["fichiers"]} == attendu


# S2 : aucune bibliothèque PDF


def test_s2_imports_du_module():
    arbre = ast.parse(Path(scelle.__file__).read_text(encoding="utf-8"))
    mods = set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add("." * n.level + (n.module or ""))
    assert mods <= {"__future__", "hashlib", "json", "re", "pathlib", ".."}, mods


# S3 : rien du contenu, à l'écran ni dans le manifeste


def test_s3_rien_du_contenu(lieux, capsys):
    _, _, manifeste = lieux
    assert empreintes(lieux) == 0
    assert verifier(lieux) == 0
    sortie = capsys.readouterr().out + manifeste.read_text(encoding="utf-8")
    assert "secret" not in sortie and "%PDF" not in sortie
    m = json.loads(manifeste.read_text(encoding="utf-8"))
    assert all(set(e) == {"nom", "empreinte", "taille_octets", "groupe"} for e in m["fichiers"])


# S4 : mêmes fichiers, même manifeste, octet pour octet


def test_s4_reproductible(lieux, tmp_path):
    dossier, donnees, manifeste = lieux
    assert empreintes(lieux) == 0
    autre = tmp_path / "autre.json"
    assert lancer(donnees, "--empreintes", str(dossier), "--manifeste", str(autre)) == 0
    assert manifeste.read_bytes() == autre.read_bytes()
    noms = [e["nom"] for e in json.loads(manifeste.read_text(encoding="utf-8"))["fichiers"]]
    assert noms == sorted(noms)


def test_s4_un_manifeste_existant_n_est_pas_reecrit(lieux, capsys):
    _, _, manifeste = lieux
    manifeste.write_text("déjà là", encoding="utf-8")
    assert empreintes(lieux) == 2
    assert manifeste.read_text(encoding="utf-8") == "déjà là"
    assert "existe déjà" in capsys.readouterr().out


# S5 : --verifier signale un fichier modifié, manquant ou en trop


def test_s5_conforme(lieux, capsys):
    assert empreintes(lieux) == 0
    assert verifier(lieux) == 0
    assert "Conforme" in capsys.readouterr().out


@pytest.mark.parametrize("changer, ecart", [
    (lambda d: (d / "assureur_l_habitation_2025.pdf").write_bytes(b"%PDF-1.4 autre\n"), "modifié"),
    (lambda d: (d / "assureur_l_habitation_2025.pdf").unlink(), "manquant"),
    (lambda d: (d / "assureur_m_habitation_2026.pdf").write_bytes(b"%PDF neuf\n"), "en trop"),
])
def test_s5_ecarts(lieux, capsys, changer, ecart):
    dossier, _, _ = lieux
    assert empreintes(lieux) == 0
    changer(dossier)
    capsys.readouterr()
    assert verifier(lieux) == 1
    sortie = capsys.readouterr().out
    assert ecart in sortie and "Conforme" not in sortie


def test_s5_manifeste_illisible(lieux, capsys):
    _, _, manifeste = lieux
    manifeste.write_text('{"fichiers": [{"nom": "a.pdf", "empreinte": "ABC"}]}', encoding="utf-8")
    assert verifier(lieux) == 2
    assert "Impossible de conclure" in capsys.readouterr().out


# S6 : dossier absent, vide ou sans PDF


@pytest.mark.parametrize("preparer", [
    lambda d: d / "absent",
    lambda d: (d / "vide").mkdir() or d / "vide",
    lambda d: (d / "sans_pdf").mkdir() or (d / "sans_pdf" / "notes.txt").write_text("x") and d / "sans_pdf",
])
def test_s6_rien_a_sceller(tmp_path, monkeypatch, capsys, preparer):
    monkeypatch.setenv("COUVERTURE_NOMS", str(tmp_path / "noms.json"))
    (tmp_path / "noms.json").write_text(json.dumps(LISTE), encoding="utf-8")
    dossier = preparer(tmp_path)
    manifeste = tmp_path / "scelle.json"
    assert lancer(tmp_path, "--empreintes", str(dossier), "--manifeste", str(manifeste)) == 2
    assert not manifeste.exists()
    assert capsys.readouterr().out.strip()


def test_s6_les_fichiers_non_pdf_sont_ignores_sans_etre_nommes(lieux, capsys):
    dossier, _, manifeste = lieux
    (dossier / "mes_notes_privees.txt").write_text("annotation", encoding="utf-8")
    assert empreintes(lieux) == 0
    sortie = capsys.readouterr().out
    assert "mes_notes_privees" not in sortie and "1 fichier(s) non PDF ignoré(s)" in sortie
    assert len(json.loads(manifeste.read_text(encoding="utf-8"))["fichiers"]) == 2


# S7 : un groupe autre que « groupe neuf » ou « groupe connu » est refusé


def test_s7_groupes(lieux):
    _, _, manifeste = lieux
    assert empreintes(lieux, "--groupe-connu", "assureur_l_habitation_2025.pdf") == 0
    groupes = {e["nom"]: e["groupe"] for e in json.loads(manifeste.read_text(encoding="utf-8"))["fichiers"]}
    assert groupes == {"assureur_k_habitation_2026.pdf": "groupe neuf",
                       "assureur_l_habitation_2025.pdf": "groupe connu"}


def test_s7_groupe_connu_absent_du_dossier_refuse(lieux, capsys):
    _, _, manifeste = lieux
    assert empreintes(lieux, "--groupe-connu", "assureur_x_inconnu.pdf") == 2
    assert not manifeste.exists()
    assert "assureur_x_inconnu.pdf" in capsys.readouterr().out


def test_s7_groupe_invalide_dans_le_manifeste(lieux, capsys):
    _, _, manifeste = lieux
    assert empreintes(lieux) == 0
    m = json.loads(manifeste.read_text(encoding="utf-8"))
    m["fichiers"][0]["groupe"] = "un peu vu"
    manifeste.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    capsys.readouterr()
    assert verifier(lieux) == 2
    assert "groupe" in capsys.readouterr().out


# S8 : un nom de fichier qui contient un vrai nom d'assureur est refusé, sans être affiché


@pytest.mark.parametrize("nom", ["assureur_k_zorglub_2026.pdf", "Zorglub-habitation.pdf", "cg.ZORGLUB.pdf"])
def test_s8_vrai_nom_refuse(lieux, capsys, nom):
    dossier, _, manifeste = lieux
    (dossier / nom).write_bytes(b"%PDF x\n")
    assert empreintes(lieux) == 2
    assert not manifeste.exists()
    sortie = capsys.readouterr().out
    assert FAUX_NOM.lower() not in sortie.lower() and "assureur-z-habitation-2025" in sortie


def test_s8_verifier_controle_aussi_les_noms(lieux, capsys):
    dossier, _, _ = lieux
    assert empreintes(lieux) == 0
    (dossier / "assureur_k_habitation_2026.pdf").rename(dossier / "zorglub.pdf")
    capsys.readouterr()
    assert verifier(lieux) == 2
    assert FAUX_NOM.lower() not in capsys.readouterr().out.lower()


def test_s8_liste_absente_impossible_de_conclure(lieux, monkeypatch, capsys):
    _, _, manifeste = lieux
    monkeypatch.delenv("COUVERTURE_NOMS")
    assert empreintes(lieux) == 2
    assert not manifeste.exists()
    assert "liste privée des noms est absente" in capsys.readouterr().out

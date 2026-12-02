"""Programme de migration (src/couverture/migrations.py) : tests sans base.

Les tests qui appliquent des migrations sur une vraie base (temporaire) viendront avec la migration 000.
"""

import pytest

from couverture import migrations as mg


def ecrire(dossier, nom, contenu: bytes | str = "SELECT 1;\n"):
    chemin = dossier / nom
    chemin.write_bytes(contenu.encode("utf-8") if isinstance(contenu, str) else contenu)
    return chemin


def test_liste_dans_l_ordre(tmp_path):
    ecrire(tmp_path, "001_document_lecture.sql")
    ecrire(tmp_path, "000_vector.sql")
    ecrire(tmp_path, "LISEZMOI.md", "pas une migration")
    liste = mg.lister(tmp_path)
    assert [(m.numero, m.nom) for m in liste] == [(0, "vector"), (1, "document_lecture")]


def test_dossier_vide(tmp_path):
    assert mg.lister(tmp_path) == []


def test_dossier_absent(tmp_path):
    with pytest.raises(mg.ErreurMigration, match="introuvable"):
        mg.lister(tmp_path / "absent")


@pytest.mark.parametrize("nom", ["0_vector.sql", "000-vector.sql", "000_Vector.sql", "000_.sql", "vector.sql"])
def test_nom_invalide(tmp_path, nom):
    ecrire(tmp_path, nom)
    with pytest.raises(mg.ErreurMigration, match="nom de migration invalide"):
        mg.lister(tmp_path)


def test_numero_en_double(tmp_path):
    ecrire(tmp_path, "000_vector.sql")
    ecrire(tmp_path, "000_autre.sql")
    with pytest.raises(mg.ErreurMigration, match="numéro 000"):
        mg.lister(tmp_path)


@pytest.mark.parametrize("noms", [["001_a.sql"], ["000_a.sql", "002_b.sql"]])
def test_numero_manquant(tmp_path, noms):
    for nom in noms:
        ecrire(tmp_path, nom)
    with pytest.raises(mg.ErreurMigration, match="numéro manquant"):
        mg.lister(tmp_path)


def test_empreinte_insensible_au_bom_et_aux_fins_de_ligne(tmp_path):
    lf = ecrire(tmp_path, "000_a.sql", b"CREATE TABLE t (x int);\nSELECT 1;\n")
    autre = tmp_path / "autre"
    autre.mkdir()
    crlf = ecrire(autre, "000_a.sql", b"\xef\xbb\xbfCREATE TABLE t (x int);\r\nSELECT 1;\r\n")
    a, b = mg.lister(lf.parent)[0], mg.lister(crlf.parent)[0]
    assert a.empreinte == b.empreinte
    assert a.texte == b.texte == "CREATE TABLE t (x int);\nSELECT 1;\n"
    assert len(a.empreinte) == 64


def test_empreinte_change_avec_le_contenu():
    assert mg.empreinte("SELECT 1;\n") != mg.empreinte("SELECT 2;\n")


def _fichiers(tmp_path, n=3):
    for i in range(n):
        ecrire(tmp_path, f"{i:03d}_m{i}.sql", f"SELECT {i};\n")
    return mg.lister(tmp_path)


def test_sans_table_de_suivi_tout_est_en_attente(tmp_path):
    fichiers = _fichiers(tmp_path)
    e = mg.comparer(fichiers, None)
    assert not e.suivi_present
    assert [m.numero for m in e.en_attente] == [0, 1, 2]
    assert e.problemes == []


def test_en_partie_appliquees(tmp_path):
    fichiers = _fichiers(tmp_path)
    faites = [mg.Appliquee(0, "m0", fichiers[0].empreinte)]
    e = mg.comparer(fichiers, faites)
    assert e.suivi_present
    assert [m.numero for m in e.en_attente] == [1, 2]
    assert e.problemes == []


def test_migration_appliquee_modifiee(tmp_path):
    fichiers = _fichiers(tmp_path)
    e = mg.comparer(fichiers, [mg.Appliquee(0, "m0", "0" * 64)])
    assert len(e.problemes) == 1
    assert "000_m0.sql a été modifiée" in e.problemes[0]
    assert "nouvelle migration" in e.problemes[0]


def test_empreinte_en_base_avec_espaces(tmp_path):
    """Une colonne char(64) peut revenir complétée d'espaces : ce n'est pas une modification."""
    fichiers = _fichiers(tmp_path)
    assert mg.comparer(fichiers, [mg.Appliquee(0, "m0", fichiers[0].empreinte + " ")]).problemes == []


def test_fichier_disparu(tmp_path):
    fichiers = _fichiers(tmp_path, 1)
    e = mg.comparer(fichiers, [mg.Appliquee(0, "m0", fichiers[0].empreinte), mg.Appliquee(1, "m1", "0" * 64)])
    assert any("001_m1 n'a plus de fichier" in p for p in e.problemes)


def test_nom_change(tmp_path):
    fichiers = _fichiers(tmp_path, 1)
    e = mg.comparer(fichiers, [mg.Appliquee(0, "ancien", fichiers[0].empreinte)])
    assert any("a changé de nom" in p for p in e.problemes)


def test_attente_avant_une_appliquee(tmp_path):
    fichiers = _fichiers(tmp_path)
    e = mg.comparer(fichiers, [mg.Appliquee(0, "m0", fichiers[0].empreinte),
                               mg.Appliquee(2, "m2", fichiers[2].empreinte)])
    assert [m.numero for m in e.en_attente] == [1]
    assert any("001_m1.sql est en attente" in p for p in e.problemes)

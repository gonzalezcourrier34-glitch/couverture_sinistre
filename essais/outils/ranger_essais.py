"""Range les essais du dossier temporaire de la session : scripts, critères et tirages dans `essais/` (versionné),
sorties dans `data/essais/` (privé, non versionné : texte et images des CG). Copie sans écraser ni supprimer.
Usage : python essais/outils/ranger_essais.py <dossier temporaire> <racine du projet>"""
import shutil
import sys
from pathlib import Path

ESSAIS = {
    "2026-12-02-pymupdf-natif": {
        "versionne": ["mesure_pymupdf.py", "natif.py", "page_c.py", "titres_c.py"],
        "prive": ["c_p4.png", "c_p7.png"],
    },
    "2026-12-02-paddle": {
        "versionne": ["criteres_paddle.md", "sonde_paddle.py", "mesure_paddle.py", "causes_q4.py", "desaccords.py"],
        "prive": ["sonde", "mesure", "mesure_gpu", "causes", "verite", "verif.js"],
    },
    "2026-12-03-reglages": {
        "versionne": ["criteres_reglages.md", "tirage_pages.py", "tirage_pages.json", "mesure_reglages.py"],
        "prive": ["reglages"],
    },
    "2026-12-03-premiere-passe-efg": {
        "versionne": ["mesure_source.py", "causes_source.py", "polices_d.py", "polices_isolees.py", "inventaire.py",
                      "page_premiere_passe.py", "mesure_premiere_passe.py", "sonde_e112.py", "sonde_masques.py",
                      "verif_png.py", "causes_p3.py", "causes_bel.py", "crop_bel.py", "p3_corrige_e.py",
                      "p3_restants.py"],
        "prive": ["premiere_passe", "bel.png"],
    },
    "2026-12-04-verification-hij": {
        "versionne": ["criteres_verification_2.md", "page_premiere_passe_2.py", "sonde_enligne.py", "stats_png.py",
                      "sonde_flags.py", "mesure_verification_2.py", "page_blocs_aveugle.py", "critere_1.py",
                      "causes_h.py", "crop_f0eb.py"],
        "prive": ["verification_2", "f0eb_0.png", "f0eb_1.png"],
    },
    "2026-12-04-structure": {
        "versionne": ["criteres_structure.md", "tirage_structure.py", "tirage_structure.json",
                      "structure_methodes.py", "page_structure.py", "controle_structure.py", "maj_corrections.py",
                      "calcul_structure.py"],
        "prive": ["structure", "structure_page.js"],
    },
    "2026-12-04-causes-structure": {
        "versionne": ["inventaire_structure.py", "causes_tableaux_m1.py", "sonde_h59.py", "sonde_h59b.py",
                      "causes_tableaux_m2.py", "d20_propre.py", "corrections_apres_coup.py",
                      "corrections_apres_coup_2.py", "calcul_s3_apres_coup.py", "calcul_s7_apres_coup.py"],
        "prive": ["causes_m1", "causes_m2", "causes_m2.log"],
    },
    "divers-modifications": {
        "versionne": ["schema_007.py", "schema_008.py", "schema_28b.py", "schema_28c.py", "schema_marque.py",
                      "schema_verrou.py", "maj_tests_controle.py", "maj_tests_modele.py", "nouveaux_tests.py"],
        "prive": [],
    },
    "outils": {"versionne": ["verif_noms.py"], "prive": []},
}


def copier(src: Path, dst: Path) -> str:
    if not src.exists():
        return f"ABSENT {src.name}"
    if dst.exists():
        return f"déjà là {dst.name}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)
    return f"copié {src.name}"


tmp, racine = Path(sys.argv[1]), Path(sys.argv[2])
for essai, parts in ESSAIS.items():
    for nom in parts["versionne"]:
        print(essai, "|", copier(tmp / nom, racine / "essais" / essai / nom))
    for nom in parts["prive"]:
        print(essai, "| privé |", copier(tmp / nom, racine / "data" / "essais" / essai / nom))

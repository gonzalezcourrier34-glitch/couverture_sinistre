# Essais : la trace de chaque mesure

Les scripts jetables, les critères et les tirages de chaque essai de la refonte, gardés tels qu'ils ont servi (rien
n'est réécrit après coup). Ce ne sont pas du code du projet : ruff les ignore (`pyproject.toml`), et aucun test ne les
lance. Les résultats chiffrés sont dans `docs/METRIQUES.md` ; ce dossier dit **comment** ils ont été obtenus.

- **Versionné ici** : scripts, critères, tirages (numéros de pages seulement). Vérifiés sans vrai nom d'assureur par
  `couverture noms` le 21 déc. 2026 (l'ancien `outils/verif_noms.py` ne prouvait rien, erreur n° 57).
- **Privé, non versionné** : les sorties de chaque essai (blocs lus, images de pages, vérités, journaux) sont dans
  `data/essais/<même nom de dossier>/`, ignoré par git : elles contiennent du texte et des images des CG. Les vérités
  annotées par Stéphane restent dans `data/lecture/*.prive.*`.
- Les scripts ont été lancés depuis le dossier temporaire d'une session, avec les chemins en arguments : pour les
  relancer, donner les chemins de `data/contrats/` et de `data/essais/<essai>/`. Les scripts PaddleOCR tournent dans un
  environnement à part (PaddleOCR 3.7.0, GPU, `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True`), hors du projet, à refaire
  si besoin ; il n'est pas gardé.

## Les essais

| Dossier | Question | Critères | Entrée de `docs/METRIQUES.md` |
|---|---|---|---|
| `2026-12-02-pymupdf-natif` | Que voit PyMuPDF des PDF natifs (décision 27) ? Pages scannées de C | — (sonde) | — |
| `2026-12-02-paddle` | PaddleOCR-VL et PP-OCR lisent-ils les pages scannées de C ? Désaccords tranchés par Stéphane | `criteres_paddle.md` | « 2–3 déc. 2026 : reconnaissance des pages scannées » |
| `2026-12-03-reglages` | Quels réglages de reconnaissance (R0, R1, R2) sur 30 pages natives de A, B, D ? | `criteres_reglages.md` | même entrée (réglage retenu : 200 dpi) |
| `2026-12-03-premiere-passe-efg` | P1 à P4 classent-ils bien natif / à reconnaître (parties 1 et 1 bis) ; puis vérification bloc par bloc sur E, F, G ; causes de P3 | version 1 de `criteres_structure.md`, **perdue** (réécrite en version 2 le 4 déc.) | « 3 déc. 2026 : la première passe » et « 3 déc. 2026, soir » |
| `2026-12-04-verification-hij` | Première passe vérifiée sur H, I, J ; jugement à l'aveugle de 288 blocs ; causes de P3 (punaise Webdings) | `criteres_verification_2.md` | « 4 déc. 2026 : la première passe vérifiée sur trois autres CG » |
| `2026-12-04-structure` | Structure des pages, M1 (PyMuPDF) contre M2 (PaddleOCR-VL), S1 à S7 | `criteres_structure.md` (version 2) | « 4 déc. 2026 : la structure des pages » |
| `2026-12-04-causes-structure` | Recherche des causes, étapes 1 à 3 (inventaire, tableaux de M1, tableaux de M2) ; corrections après coup de D-20 et H-59 | — | « Correction après coup » dans l'entrée de structure |
| `2026-12-05-extraction-v3` | Mesure par niveau de difficulté, inspirée d'Ahmad (2026) | `criteres_extraction_v3.md` (validés le 5 déc. 2026, SHA-256 `a8dae6e2e835630e062b644063b8b7407b843acaf7760abd923fde53048c96ec`), M3 : `m3.md` (gelée) | — (pas encore mesurée) |
| `divers-modifications` | Pas des mesures : scripts qui ont modifié `bdd/SCHEMA.md` et les tests (décision 28, migrations 007 et 008) | — | — |
| `outils` | `ranger_essais.py` (ce rangement) ; `verif_noms.py` (cherche les vrais noms sans les afficher ; **ne trouve pas les motifs en expressions régulières, remplacé par `couverture noms`**, erreur n° 57, 21 déc. 2026 : gardé comme trace) ; `comparer_extraction.py` (22 déc. 2026, pdfplumber 0.11.11 : extraction identique) retiré avec la v4 le 23 déc. 2026, car il reposait sur son extraction (étiquette `v4-finale`) ; à refaire sur le lecteur de la refonte | — | — |

## Ordre de lancement (essais principaux)
- **Structure** : `tirage_structure.py` → `structure_methodes.py` (m1, puis m2, jamais en même temps) →
  `page_structure.py` (page d'annotation) → annotation par Stéphane → `controle_structure.py` → `maj_corrections.py`
  → `calcul_structure.py` (une seule fois).
- **Causes de la structure** : `inventaire_structure.py` → `causes_tableaux_m1.py`, `sonde_h59.py`, `sonde_h59b.py` →
  `causes_tableaux_m2.py`, `d20_propre.py` → `corrections_apres_coup.py`, `corrections_apres_coup_2.py` →
  `calcul_s3_apres_coup.py`, `calcul_s7_apres_coup.py`.
- **Vérification H, I, J** : `page_premiere_passe_2.py` → annotation → `mesure_verification_2.py` →
  `page_blocs_aveugle.py` → annotation → `critere_1.py` → `causes_h.py`, `crop_f0eb.py`.

## Règle pour la suite
Chaque nouvel essai a son dossier `essais/AAAA-MM-JJ-sujet/` (scripts, critères, tirage) et, s'il produit des
sorties, `data/essais/AAAA-MM-JJ-sujet/`. Les critères y sont posés **avant** la mesure.

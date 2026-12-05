# Choix des réglages de reconnaissance (PaddleOCR-VL, PP-OCR)

Écrit avant de mesurer (2026-12-03). Tirage : tirage_pages.json (graine 20261203).

## Jeux
- **Choix des réglages** : 30 pages natives, 10 par PDF (A, B, D), tirées au hasard parmi les pages d'au moins 50 mots
  visibles et sans texte invisible. A : 2, 12, 13, 14, 18, 28, 29, 38, 39, 45 ; B : 4, 19, 33, 65, 68, 72, 81, 99, 101,
  105 ; D : 6, 14, 15, 17, 27, 33, 34, 44, 47, 65. Chaque page est dessinée en image (PyMuPDF), comme un scan,
  puis reconnue ; **la vérité est le texte natif du PDF** (mots et positions, PyMuPDF).
- **Mesure finale, une seule fois** : les 7 pages scannées du PDF C (4, 6, 7, 8, 31, 36, 53), avec les réglages
  retenus, contre les 21 désaccords tranchés par Stéphane (data/lecture/verite-desaccords-pdf-c.prive.json).
  Ces pages n'ont servi à choisir aucun réglage.

## Réglages essayés (un seul changement à la fois, depuis la base R0)
| | Résolution | Orientation des lignes (PP-OCR) | Ce qui est relancé |
|---|---|---|---|
| R0 (base, déjà mesurée sur C) | 200 dpi | non | PaddleOCR-VL et PP-OCR |
| R1 | 200 dpi | oui | PP-OCR seul (PaddleOCR-VL ne dépend pas de ce réglage) |
| R2 | 300 dpi | non | PaddleOCR-VL et PP-OCR |
| R3 (seulement si R1 et R2 sont retenus tous les deux) | 300 dpi | oui | PP-OCR seul |

Redressement et orientation de page : désactivés partout (pages droites). Seuil de confiance PP-OCR : 0 (tout gardé).
Carte graphique (RTX 4050) pour tout.

## Mesures (par outil, sur les 30 pages)
Mots normalisés seulement pour la typographie (NFKC, apostrophe ’ → ', casse gardée, accents gardés).
- **M1 mots manqués** : mots du texte natif absents de la lecture (comptés en multiensemble, sans tenir compte de
  l'ordre, pour ne pas confondre une erreur d'ordre de colonnes avec une erreur de lecture).
- **M2 mots en trop** : mots de la lecture absents du texte natif (même calcul).
- **Erreurs = (M1 + M2) / nombre de mots natifs.** Détail donné à part : la part des erreurs qui ne tiennent qu'aux
  accents (mot égal une fois les accents retirés).
- **M3 lignes justes (PP-OCR seul)** : pour chaque ligne PP-OCR, les mots natifs dont le centre tombe dans son
  rectangle, rangés de gauche à droite ; la ligne est juste si son texte est égal à ces mots. Part des lignes justes.
- **M4 durée** : secondes par page (PaddleOCR-VL + PP-OCR), hors chargement des modèles.
- PaddleOCR-VL : tous les blocs de texte, y compris titres, en-têtes, pieds de page et tableaux (balises HTML
  retirées), car le texte natif les contient aussi.

## Règle de choix (écrite avant de mesurer)
- Un réglage est retenu pour un outil s'il fait baisser ses **erreurs d'au moins 0,5 point** (en valeur absolue)
  par rapport à R0, **sans faire baisser M3 de plus de 1 point**, et si **M4 reste sous 60 s par page**.
- Sinon on garde le réglage de R0 (le plus simple, le plus rapide).
- Si R1 et R2 sont retenus tous les deux, R3 est mesuré et doit garder ces gains ; sinon on retient le meilleur des
  deux seuls.
- Le même réglage de résolution vaut pour les deux outils (même image) : s'ils divergent, on prend celui qui fait
  baisser la somme de leurs erreurs.

Affichage : seulement des comptes et des pourcentages, jamais le texte.

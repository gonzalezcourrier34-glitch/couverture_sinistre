# Mesure jetable : PaddleOCR-VL (+ lignes PP-OCR) sur les 7 pages scannées du PDF C

Écrit avant de mesurer (2026-12-02). Pages : 4, 6, 7, 8, 31, 36, 53. Rendu des pages par PyMuPDF à 200 dpi.

## Questions pratiques (constatées, pas notées)
- I1. PaddleOCR et paddlepaddle s'installent avec uv, Python 3.12, Windows, sans toucher pyproject/uv.lock.
- I2. Poids de l'installation et des modèles téléchargés.
- I3. Temps par page (CPU ; GPU si l'installation GPU passe), hors premier chargement du modèle.

## Critères de qualité (pour chaque page)
- Q1. Blocs PaddleOCR-VL : chaque bloc a un rectangle dans la page et un type ; au moins un bloc de texte.
- Q2. Texte « propre » : proportion de mots d'une seule lettre (hors « à », « a », « y », « l' », « d' »,
  chiffres et ponctuation) < 5 % — le texte invisible du PDF C échoue à ce critère (« C o n diti o n s »).
  Même compte fait sur le texte invisible, pour comparer.
- Q3. Lignes PP-OCR : chaque ligne a un rectangle dans la page ; deux lignes ne se chevauchent pas à plus de 20 %
  de la plus petite.
- Q4. Rapprochement : au moins 95 % des mots du texte PaddleOCR-VL (hors Markdown) se retrouvent, dans l'ordre,
  dans le texte des lignes PP-OCR du même bloc (rapprochement par séquence de mots, difflib).
- Q5. Comparaison au texte invisible : nombre de lignes PP-OCR vs nombre de lignes de la couche invisible (PyMuPDF),
  écart attendu < 10 %.

Affichage : seulement des comptes et des pourcentages, jamais le texte (il peut contenir le nom de l'assureur).

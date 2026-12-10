# Vérifications indépendantes

Règles décidées par Stéphane le 10 déc. 2026. Un **résultat important** n'est présenté comme acquis qu'après avoir été
refait ou contredit par un vérificateur qui n'a pas vu les conclusions de Claude, et après la décision de Stéphane,
notée ici.

**Résultats importants** (liste fermée) : une mesure, avant d'entrer dans `METRIQUES.md` ; une migration, avant d'être
appliquée à la vraie base ; une erreur déclarée « corrigée » (`ERREURS_CONNUES.md`) ; une nouvelle version de consigne
ou de règle mise en service ; toute correction d'une vérité verrouillée ; tout changement d'une règle d'architecture
(`ARCHITECTURE.md`).

**Comment** :

- Claude montre à Stéphane la liste exacte des fichiers envoyés et la consigne mot pour mot. Stéphane vérifie qu'aucune
  conclusion ne passe par un nom, un commentaire ou un titre. Rien ne part sans son accord.
- Pour une mesure, le vérificateur écrit **son propre calcul** à partir des seuls critères. On compare les chiffres,
  pas des avis.
- Stéphane regarde un **tirage de 5 éléments** : 3 au hasard, 2 parmi les échecs (d'abord ceux où les calculs
  divergent), au moins un du niveau le plus difficile. Le tirage est fait par le code, avec une graine notée.
- Les désaccords sont rapportés tels quels. Stéphane tranche.

**Limite** : le vérificateur est un modèle de la même famille que Claude. Le tirage de Stéphane et la comparaison des
chiffres sont là pour la compenser.

| N° | Date | Résultat vérifié | Vérificateur | Verdict | Décision de Stéphane | État |
|---|---|---|---|---|---|---|
| 1 | 10 déc. 2026 | Mesure v3 de l'extraction (9 déc.) | session Claude Code séparée, lancée par Stéphane hors du projet | 64 verdicts sur 64 identiques ; 2 écarts de chiffres, 1 ambiguïté des critères ; la vérité a 1 fusion manquante et 28 fautes de saisie (recalcul indicatif, non vérifié : 4 verdicts de L changeraient) | voir n° 1 | en cours |

## N° 1 : mesure v3 (9 déc. 2026)

**Vérificateur** : une session Claude Code lancée par Stéphane dans `C:\Users\gonza\Foyer\verification-mesure-v3`,
hors du projet, sans accès à cette conversation. Consigne validée par Stéphane, donnée mot pour mot.

**Envoyé** (liste validée par Stéphane ; empreintes SHA-256, 16 premiers caractères) :

- `criteres_extraction_v3.md` `a8dae6e2e835630e`
- `symboles_v3.md` `7c25d06c6ee5a9e0`
- `lecture_ponderee.md` `3afe1304b87c0c7d`
- `precisions_annotation.md` `74f4079069ff6edc` (précisions 1 à 18 et 14 bis de `annotation_precisions.md`, sans
  l'erratum 1)
- `verite-extraction.prive.json` `9a516795fffecd23`
- `verrou_verite_v3.json` `5a22896faaafed53`
- `tirage.json` `1a17530ec72784d2`
- `schemas.json` `0584adf01cf722ac`
- `m1.json` `48fc95494326114a`, `m1max.json` `4b6f01c575526a38`, `m2.json` `78c88505d4f7dff3`, `m3.json`
  `b592460a0ce73994`
- `grits_reference.py` `75c13031657252c2` et sa licence

**Non envoyé** : `calcul_v3.py` et ses lectures des critères, `resultats_v3.json`, `METRIQUES.md`,
`sorties_mesure_v3.md`, `m3.md` (il s'ouvre sur une conclusion d'une mesure antérieure), l'erratum 1.

**Comparaison** : les entrées étaient intactes après la session (13 empreintes revérifiées). Sont identiques : L et O
partout, G (comptes ; GriTS de M2 et M3), C (cases justes), T (titres trouvés), les poids, les pondérés, les 64
verdicts, la sortie.

| Écart | Constat | Qui avait raison | Décision de Stéphane |
|---|---|---|---|
| Grille de M1 (F-13, D-21) | Claude lit une rangée dont seule la colonne 1 a une case comme une bande pleine largeur (lecture hors critères) ; le relecteur non | Claude | vu sur F-13 : rangées 3, 9, 13, 23 en bandes ; 6 tableaux réussis tiennent |
| Fusion 2.2 à 2.4 de F-13 | absente de la vérité et des deux lectures de M1 | la vérité est incomplète | rendue comme une limite (précision 16), pas d'erratum |
| `figure_title` (F-71) | Claude le compte comme titre ; le relecteur non | le relecteur | c'est une légende : M2 a 12 faux titres, non 13 |
| Rien rendu / mal rendu (C, T) | mêmes totaux, répartition différente (103 cases de C : « rien rendu » pour Claude, « mal rendu » pour le relecteur ; l'inverse pour une partie des titres de T) | ambiguïté des critères | règle commune, tirée des critères : rien rendu = l'outil n'a pas vu ; mal rendu = il l'a vue mais la rend mal. C : lecture du relecteur (9 / 34, 11 / 26, 11 / 27) ; T : lecture de Claude. Vu sur D-21, F-90, B-2 |
| Fautes de saisie de la vérité (signal du relecteur) | 28 textes (18 lignes, 6 cases, 7 titres) où les quatre outils rendent le même texte et où seule la vérité diffère | la vérité | confirmées une à une par Stéphane ; rendues comme une limite (précision 16) ; recalcul indicatif, biaisé en faveur des outils (vérité corrigée dans un seul sens), fait par Claude seul : L en N3 passerait d'échec à réussite pour les quatre outils ; recalcul par le relecteur demandé |

**Tirage de Stéphane** (graine 20261210, univers de 332 éléments outil × page × mesure) :

1. M1, F-13, G : vu ;
2. M2, F-71, T : vu ;
3. M3, E-98, O : vu ; chiffres justes (les 3 caractères d'écart sont des fautes de la vérité) ;
4. M1-max, I-47, L : vu ; chiffres justes ;
5. M3, A-11, L : vu ; chiffres justes (les 5 caractères d'écart sont des fautes de la vérité).

**Signal du relecteur, examiné** : les lignes fausses chez les quatre outils à chaque niveau étaient toutes des fautes
de la vérité ; parmi les cases ratées par les quatre en N3, 3 le sont aussi. Voir la ligne « Fautes de saisie »
ci-dessus. Seules les fautes sur lesquelles les quatre outils s'accordent ont pu être trouvées ainsi.

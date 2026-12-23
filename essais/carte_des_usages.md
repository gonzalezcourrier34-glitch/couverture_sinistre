# Carte des usages des dix CG (relevé du 21 déc. 2026)

Demandée par Stéphane pour la phase 1 de la Partie 2. Cette carte relève les traces ; elle ne dit pas ce qui est
« jamais vu ». Stéphane l'a écrit le 23 déc. 2026 (`docs/FEUILLE_DE_ROUTE.md`, « Phase 0 : mes décisions ») : d'après
sa définition, aucune des dix CG n'est jamais vue, car toutes ont été lues par un outil (point 1 de la partie 4).

**Méthode.** Seules les traces du dépôt ont été lues : `essais/` (scripts, critères, tirages, numéros de pages),
`docs/METRIQUES.md`, `docs/v4/README.md`, `data/contrats/catalogue.json`, `data/jeux_cas/` (noms et nombre de lignes),
`regles/`, `tests/` et l'historique Git. Aucune page de PDF n'a été ouverte, aucun fichier `*.prive.*` non plus (les
vérités annotées sont citées par leur nom seulement), et les sorties privées de `data/essais/` n'ont pas été lues.
**Non vérifié** : le contenu de la vraie base (documents ingérés, lectures enregistrées) ; je ne l'ai pas interrogée.

**La source principale** est `essais/2026-12-05-extraction-v3/vues_apres_v3.json` (registre des pages vues après la
mesure v3, construit depuis `exclues.json` SHA-256 `d1fe69eb…` et `tirage.json` SHA-256 `1a17530e…`) : il donne, page
par page, chaque essai où la page a été montrée ou tirée.

## 1. Le résumé

| Doc. | Pages | Annotée | Réglage d'après la page | Lue par un outil seulement | Montrée seulement (classement v3) | Jamais montrée |
|---|---|---|---|---|---|---|
| A | 48 | v3 : 4 p. ; structure : 2 p. ; golden set (97 cas, au niveau du contrat) | 10 p. (dpi) ; 2 p. (mise au point de M3) ; P1 réécrit (logos, 48 p.) ; v4 entière | toutes (première passe P1-P4) | 32 p. | 0 |
| B | 109 | v3 : 3 p. ; structure : 2 p. ; golden set (15 cas) | 10 p. (dpi) ; 2 p. (M3) ; P4 réécrit (puces) ; v4 entière | toutes (première passe) | 94 p. | 0 |
| C | 53 | 7 p. scannées (désaccords Paddle tranchés ; structure) | 7 p. scannées (Paddle, M3) ; v4 en partie | toutes (première passe) | 0 | **46 p. natives** (réserve) |
| D | 72 | v3 : 2 p. ; structure : 2 p. | 10 p. (dpi) ; 2 p. (M3) ; P1 et P4 réécrits (icônes, « p ») ; v4 en partie | toutes (première passe) | 58 p. | 0 |
| E | 112 | v3 : 2 p. ; structure : 2 p. ; première passe (images) | 2 p. (M3) ; **P3 réécrit d'après E** | toutes (première passe) | 106 p. | 0 |
| F | 100 | v3 : 6 p. ; structure : 2 p. ; première passe (images) | 2 p. (M3) | toutes (première passe) | 90 p. | 0 |
| G | 114 | v3 : 1 p. ; structure : 2 p. ; première passe (images) | 2 p. (M3) | toutes (première passe) | 24 p. | 0 |
| H | 86 | structure : 3 p. ; 288 blocs à l'aveugle (76 p.) ; images | 3 p. (M3) ; voir l'ambiguïté n° 3 | toutes (première passe) | 1 p. | 0 |
| I | 50 | v3 : 1 p. ; structure : 2 p. ; blocs à l'aveugle (37 p.) | 2 p. (M3) | toutes (première passe) | 10 p. | 0 |
| J | 76 | v3 : 2 p. ; structure : 1 p. ; blocs à l'aveugle (35 p.) | 1 p. (M3) | toutes (première passe) | 38 p. | 0 |

Les colonnes se recouvrent : une page peut être annotée, servir à un réglage et avoir été lue par un outil. Le détail
page par page est au § 3.

## 2. Les 21 pages de la mesure v3

Source : `essais/2026-12-05-extraction-v3/pages_v3.json` (ordre du tirage) ; niveaux tirés de `vues_apres_v3.json`
(« tirage, rang … : Nx, retenue (mesure v3) ») ; vérité verrouillée le 9 déc. 2026 (`verrou_verite_v3.json`).

| Doc. | Pages (niveau) |
|---|---|
| A | 11 (N3), 25 (N2), 27 (N2), 30 (N3) |
| B | 2 (N4), 74 (N2), 108 (N1) |
| D | 5 (N2), 21 (N4) |
| E | 98 (N1), 99 (N1) |
| F | 13 (N4), 17 (N2), 59 (N2), 68 (N4), 71 (N3), 90 (N3) |
| G | 5 (N4) |
| I | 47 (N1) |
| J | 4 (N4), 15 (N1) |

21 pages : N1 5, N2 6, N3 4, N4 6 (N1 et N3 incomplets, `protocole_tirage.md`, erratum du 6 déc.). Aucune de C ni de
H. Trois d'entre elles ont été relues une deuxième fois par chaque outil pour la stabilité : F-71, E-99, I-47
(`pages_stabilite.json`, graine 20261209).

## 3. Le détail, document par document

Légende des usages (avec leur source) :
- **Réglages** : 30 pages de A, B, D dessinées en image, texte du PDF pour vérité ; réglage retenu 200 dpi
  (`essais/2026-12-03-reglages/tirage_pages.json`, graine 20261203 ; `METRIQUES.md` l. 343-346). → *réglage*.
- **Structure** : 25 pages, M1 contre M2, jugées à l'aveugle (vérité `data/lecture/verite-structure.prive.json`), qui
  « ont aussi servi à la mise au point de M3 » (`essais/2026-12-04-structure/tirage_structure.json`, graine 20261204 ;
  `protocole_tirage.md` § 1). → *annotée et réglage*.
- **Causes de la structure** : images regardées pour chercher les causes ; corrections après coup de D-20 et H-59
  (`METRIQUES.md` l. 271-278). → *vue ; annotation corrigée*.
- **Première passe** : P1 à P4 appliqués à **toutes** les pages de A, B, C, D (3 déc., `METRIQUES.md` l. 322-337 ;
  conduit à réécrire P1 et P4), de E, F, G (3 déc. soir, 326 pages, l. 305-320 ; P3 « réécrit d'après E », l. 281) et
  de H, I, J (4 déc., 212 pages, l. 280-303). Images de pages faites pour la vérité (images avec ou sans texte). → *lue
  par un outil ; réglage pour A-D et E*.
- **Blocs à l'aveugle** : 288 blocs de H, I, J jugés par Stéphane (vérité `data/lecture/verite-blocs-hij.prive.json`).
  → *annotée*.
- **Classement v3** : page montrée seule à Stéphane (image, sans sortie d'outil) pour lui donner un niveau, puis
  écartée (« niveau plein », « déjà 2 pages de cette CG », « rien à lire ») (`protocole_tirage.md` § 3). → *montrée,
  rien réglé*.
- **v3 retenue** : page de la mesure v3 (annotée, lue par M1, M1-max, M2, M3).

**A (48 p.)**
- v3 retenue : 11, 25, 27, 30.
- Réglages (tirage et image) : 2, 12-14, 18, 28-29, 38-39, 45.
- Structure et mise au point de M3 : 3, 42 ; causes de la structure : 3.
- Classement v3, écartées : 1, 4-10, 15-17, 19-24, 26, 31-37, 40-41, 43-44, 46-48.
- Première passe : toutes ; P1 réécrit à cause des logos de A (48 pages, `METRIQUES.md` l. 328-330).
- v4 : règles `regles/assureur-a-habitation-2025.pl` (578 lignes) ; golden set 97 cas, mise au point 14 cas, et 20 à
  15 cas dans chacun des jeux aveugle, quatre à dix, fermé, rédaction, validation (`data/jeux_cas/*/annotations/`) ;
  test `tests/test_pipeline.py:149-157` (lit le PDF entier, vérifie la clause 2.10-a). Deux fichiers au catalogue
  (`assureur_a_habitation_2025.pdf` et `…_web.pdf`, `data/contrats/catalogue.json`).

**B (109 p.)**
- v3 retenue : 2, 74, 108.
- Réglages : 4, 19, 33, 65, 68, 72, 81, 99, 101, 105.
- Structure et M3 : 13, 50.
- Classement v3, écartées : toutes les autres (94 pages).
- Première passe : toutes ; P4 réécrit, entre autres à cause des puces Wingdings de B (`METRIQUES.md` l. 331-336).
- v4 : règles (1 011 lignes), profil de découpage `assureur-b` (catalogue) ; golden set 15 cas ; 20 cas dans chacun
  des jeux aveugle, quatre à dix, fermé.

**C (53 p., dont 7 scannées : 4, 6, 7, 8, 31, 36, 53)**
- Les 7 pages scannées : PaddleOCR-VL et PP-OCR, 21 désaccords tranchés à la main (`essais/2026-12-02-paddle/`,
  `METRIQUES.md` l. 339-351) ; structure et mise au point de M3 (les 7) ; PyMuPDF : images de 4 et 7.
- Les 46 pages natives : jamais montrées (`vues_apres_v3.json`, règle en tête ; `protocole_tirage.md`, erratum) ;
  **mais** lues par la première passe du 3 déc. (toutes les pages de A, B, C, D) et, en v4, par le découpage et la
  traduction partielle (voir l'ambiguïté n° 1).
- v4 : règles pour le vol et le bris de glaces seulement (140 lignes, `docs/v4/README.md` l. 340), profil
  `assureur-c` ; aucun cas dans `data/jeux_cas/`.

**D (72 p.)**
- v3 retenue : 5, 21.
- Réglages : 6, 14-15, 17, 27, 33-34, 44, 47, 65.
- Structure et M3 : 20, 61 ; causes de la structure : 20 (annotation corrigée : deux tableaux).
- Classement v3, écartées : les 58 autres.
- Première passe : toutes ; P1 (icônes) et P4 (« p ») ont déclenché sur D.
- v4 : règles (404 lignes), profil `assureur-d` ; 20 à 25 cas dans chacun des jeux aveugle, quatre à dix, fermé ; pas
  de golden set.

**E (112 p.)**
- v3 retenue : 98, 99 (99 aussi en stabilité).
- Structure et M3 : 14, 24 ; causes de la structure : 24.
- Première passe : toutes ; image de 112 ; morceaux regardés : 2 (`crop_bel.py`), 112 (`sonde_e112.py`) ; **P3 réécrit
  d'après E** (puces Wingdings et U+0007, `METRIQUES.md` l. 281 et 310-314).
- Classement v3, écartées : 1, 3-13, 15-23, 25-97, 100-111.
- v4 : absent du catalogue ; aucun cas, aucune règle.

**F (100 p.)**
- v3 retenue : 13, 17, 59, 68, 71, 90 (71 aussi en stabilité).
- Structure et M3 : 70, 74 ; causes de la structure : 70.
- Première passe : toutes ; images de 10 et 11.
- Classement v3, écartées : les 90 autres.
- v4 : absent.

**G (114 p.)**
- v3 retenue : 5.
- Structure et M3 : 28, 49.
- Première passe : toutes ; images de 89 pages (2, 11-13, 15-60, 62-74, 76-77, 79, 81-87, 89-94, 96, 98-105, 108).
- Classement v3, écartées : 1, 3-4, 6-10, 14, 61, 75, 78, 80, 88, 95, 97, 106-107, 109-114.
- v4 : absent.

**H (86 p.)**
- Aucune page en v3 (une seule restait à tirer, 86, écartée au classement).
- Structure et M3 : 12, 57, 59 (tirées parmi les pages où Stéphane avait vu un tableau mal ordonné) ; causes de la
  structure : 57, 59 (annotation corrigée de 59).
- Première passe : toutes ; images de 1 à 85 ; blocs à l'aveugle : 2-3, 10-83 ; morceaux : 5, 9 (`crop_f0eb.py`).
- v4 : absent.

**I (50 p.)**
- v3 retenue : 47 (aussi en stabilité).
- Structure et M3 : 10, 24 ; causes de la structure : 10.
- Première passe : toutes ; images de 1 et 50 ; blocs à l'aveugle : 5, 7, 9-24, 26-34, 36-41, 43-45, 48.
- Classement v3, écartées : 2-4, 6, 8, 25, 35, 42, 46, 49.
- v4 : absent.

**J (76 p.)**
- v3 retenue : 4, 15.
- Structure et M3 : 20.
- Première passe : toutes ; images de 5 et 76 ; blocs à l'aveugle : 3, 5, 9, 12, 14, 16-17, 19-20, 23, 29, 34, 37-40,
  42-44, 47, 52, 54, 56-59, 61-65, 68-69, 71-72.
- Classement v3, écartées : 1-2, 6-8, 10-11, 13, 18, 21-22, 24-28, 30-33, 35-36, 41, 45-46, 48-51, 53, 55, 60, 66-67,
  70, 73-75.
- v4 : absent.

Contrôle : pour A, B, D à J, chaque page figure dans `vues_apres_v3.json` (A 48, B 109, D 72, E 112, F 100, G 114,
H 86, I 50, J 76) ; pour C, 7 pages sur 53.

## 4. Ce qui est ambigu (je ne tranche pas)

1. **« Vue » et « lue par un outil » ne sont pas la même chose dans les traces.** Le registre `vues_apres_v3.json`
   compte les pages *montrées* (image ou bloc). Il ne compte pas la première passe, qui a lu par programme toutes les
   pages des dix CG, ni la v4. C'est pourquoi les 46 pages natives de C y sont « jamais vues », alors que la première
   passe les a lues et que la v4 a découpé C en entier pour en traduire une partie.
2. **La v4 ne se suit pas page par page.** Les règles portent la phrase du contrat, pas son numéro de page (aucun
   numéro dans les règles de A, B, D ; 3 mentions dans celles de C) ; les cas des jeux sont rattachés au contrat, pas
   à une page. Pour A à D, l'usage v4 n'est connu qu'au niveau du document.
3. **H, I, J après le 4 déc.** La mesure a échoué à cause de la punaise Webdings de H (`METRIQUES.md` l. 286-290). Je
   n'ai pas trouvé de trace que P3 ait été réécrit ensuite d'après H : je ne sais pas si H a servi à un réglage.
4. **Le découpage de la v4 « réglé sur A »** (ton état des lieux) : je n'en ai pas trouvé la trace écrite dans les
   fichiers lus. Les profils de découpage nommés au catalogue sont ceux de B, C, D ; A n'en a pas (règles générales).
5. **Les pages de la mise au point de M3** : `protocole_tirage.md` § 1 dit que les 25 pages de structure ont servi à
   la mise au point de M3, sans dire lesquelles ont réellement changé une règle de M3 (`m3_mise_au_point.md` non
   relu ici).
6. **Les pages « montrées au classement »** (453 pages en tout, plus les 21 retenues : les 474 pages tirées) : Stéphane a vu leur image pour leur donner un niveau ;
   rien n'a été réglé d'après elles selon le protocole. La définition du 23 déc. 2026 le dit : Stéphane peut ouvrir
   un document, mais ces pages ont aussi été lues par la première passe ; elles sont donc vues.

## 5. Deux constats hors de la carte

- Le message du commit `24cc517` (18 nov. 2026) contient le vrai nom d'un assureur. C'est dans l'historique Git ; le
  corriger demanderait de réécrire l'historique.
- Deux dossiers vides, non versionnés, sous `regles/propositions/`, portent un vrai nom d'assureur. Vides : rien n'y
  est, et Git ne les voit pas. Les supprimer demande ton accord.

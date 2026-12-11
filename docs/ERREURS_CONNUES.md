# Erreurs connues

Liste validée par Stéphane : Claude propose une entrée, Stéphane décide si elle entre. Une erreur ne sort jamais de
la liste : corrigée, elle change d'état et cite le commit de la correction. Le tableau de bord (`couverture tableau`)
compte les erreurs par rubrique, par gravité et par état (premier mot de la colonne « État » : « ouverte » ou
« corrigée »). Les numéros ne changent jamais.

## Gravité (critères écrits avant le classement, 10 déc. 2026)

- **haute** : peut changer une décision de couverture, ou rend une mesure impossible à montrer comme preuve à un
  expert ;
- **moyenne** : empêche une vérification (d'une décision, d'une mesure, d'un coût) ;
- **basse** : sans effet démontré sur une décision ni sur une vérification.

## Refonte

| N° | Constat | Erreur | Gravité | Source | État |
|---|---|---|---|---|---|
| 10 | 9 déc. 2026 | Aucun outil mesuré ne lit correctement les tableaux ni les titres : au mieux 7 tableaux réussis sur 14 (M2), 12 faux titres (M2 ; 13 à l'origine, correction après coup du 10 déc. 2026, vérification n° 1), aucun titre pour M1. La v3 est close sans correction | haute | `docs/METRIQUES.md`, partie 5, mesure du 9 déc. | ouverte |
| 12 | 10 déc. 2026 | Une ligne ajoutée à une lecture peut, par `section.page_id`, `section.ligne_titre_id`, `entree_sommaire.ligne_id`, `entree_sommaire.section_id` ou `renvoi.section_cible_id`, viser un élément d'une **autre** lecture : rien ne l'empêche dans la base, et cela casse la traçabilité. Le problème existait avant la 010 | haute | `docs/VERIFICATIONS.md`, n° 3 | ouverte ; **échéance : à fermer avant l'ingestion de vraies données** |
| 13 | 10 déc. 2026 | Les scripts de contrôle de Claude se connectent à la vraie base avec l'utilisateur qui a tous les droits. Le 10 déc. 2026, un contrôle après `--migrer` a tourné sans la protection prévue (mise en lecture seule arrivée trop tard) ; il n'a fait que lire. Une discipline ne suffit pas pour une règle de sécurité. Correction prévue : un utilisateur `lecteur` qui n'a que le droit de lire (décision 39, migration 011 ; plan validé par Stéphane le 10 déc. 2026, à faire plus tard) | moyenne | `docs/VERIFICATIONS.md`, n° 3 (Application) | ouverte ; en attendant, `cx.read_only = True` à l'ouverture |
| 14 | 11 déc. 2026 | Les tests partagent le serveur PostgreSQL de la vraie base ; un objet du serveur (comme un rôle) créé par un test touche aussi le serveur de la vraie base (constaté avec la migration 011 : le rôle `lecteur` est créé sur ce serveur par les tests, avec l'accord de Stéphane) | moyenne | migration 011, tests de `tests/test_bdd_011.py` | ouverte |

## Mesure (commune à la v4 et à la refonte : les jeux de cas sont partagés)

| N° | Constat | Erreur | Gravité | Source | État |
|---|---|---|---|---|---|
| 8 | 18 nov. 2026 | Les réponses du golden set sont proposées, pas validées : les mesures qui s'y appuient reposent sur des réponses que personne du métier n'a relues | haute | `docs/METRIQUES.md`, partie 8, point 2 | ouverte |
| 11 | 10 déc. 2026 | La vérité de la mesure v3 contient au moins 31 fautes de saisie (18 lignes, 6 cases, 7 titres) et omet une fusion (F-13) : des écarts de la vérité sont comptés comme des erreurs des outils ; L en N3 pourrait être rendu en échec à tort pour les quatre outils (recalcul indicatif, vérifié par le relecteur) | haute | `docs/VERIFICATIONS.md`, n° 1 | ouverte : rendue comme une limite de la v3 (précision 16), non corrigeable |
| 9 | 10 déc. 2026 | Le coût des bancs et des passes `juger` n'est gardé nulle part : le journal ne compte que les analyses | moyenne | premier tableau de bord | ouverte |

## v4 (archivée) : leçons pour la couche métier

Ces erreurs ne seront pas corrigées dans la v4. Elles disent ce que la couche métier de la refonte devra éviter.

| N° | Constat | Erreur | Gravité | Source | État |
|---|---|---|---|---|---|
| 1 | 9 déc. 2026 | Couverts à tort par raisonnement : la clause qui décide est au dossier, texte intact, et le modèle la juge « sans effet » (20 cas distincts, 41 occurrences sur 53 couverts à tort passés) | haute | `essais/2026-12-05-extraction-v3/couverts_a_tort_causes.md` ; DEMARCHE 7.282, 7.283 | ouverte |
| 2 | 9 déc. 2026 | Une seconde garantie ou une extension « couvre » trop largement : la logique fixe efface l'exclusion ou la question posée sur la garantie principale (s-b18, s-d06, s-d08, t-a10, t-a16…) | haute | idem ; DEMARCHE 7.245 | ouverte |
| 3 | 9 déc. 2026 | Un titre trompeur donne un mauvais type de clause, qui fausse la logique fixe (t-d05, contrat D, vérifié à la source) | haute | `couverts_a_tort_causes.md` | ouverte |
| 4 | 9 déc. 2026 | Les définitions ne sont jamais tranchées : versées au dossier « sans jugement » (n-a04, h-b08, s-b14, des couverts à tort) | haute | `couverts_a_tort_causes.md` | ouverte |
| 5 | 9 déc. 2026 | Les renvois aux conditions particulières, document absent, ne peuvent pas être suivis (h-b08, s-d09, s-d06, s-d08, des couverts à tort) | haute | `couverts_a_tort_causes.md` | ouverte |
| 6 | 9 déc. 2026 | Contrat A : 10 renvois rattachés alors que 22 clauses citent un article ; cause non expliquée, lien avec t-a10 et t-a16 soupçonné, pas démontré | moyenne | `essais/2026-12-05-extraction-v3/comptes_a_b.md` ; `couverts_a_tort_causes.md` | ouverte |
| 7 | 9 déc. 2026 | Contrat B : toutes les clauses sont rangées sous un faux titre racine, sans effet démontré | basse | `couverts_a_tort_causes.md` | ouverte |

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
- Pour une migration, **chaque test de refus nomme la contrainte ou le message attendu** ; un refus pour une autre
  raison compte comme un échec (leçon de la vérification n° 2).
- Les désaccords sont rapportés tels quels. Stéphane tranche.

**Limite** : le vérificateur est un modèle de la même famille que Claude. Le tirage de Stéphane et la comparaison des
chiffres sont là pour la compenser.

| N° | Date | Résultat vérifié | Vérificateur | Verdict | Décision de Stéphane | État |
|---|---|---|---|---|---|---|
| 1 | 10 déc. 2026 | Mesure v3 de l'extraction (9 déc.) | session Claude Code séparée, lancée par Stéphane hors du projet | 64 verdicts sur 64 identiques ; 2 écarts de chiffres, 1 ambiguïté des critères ; la vérité a 1 fusion manquante et 31 fautes de saisie (recalcul indicatif, vérifié : 4 verdicts de L changent) | voir n° 1 | close |
| 2 | 10 déc. 2026 | Migration 009 (appliquée le 10 déc.) | session Claude Code séparée, lancée par Stéphane hors du projet, sur une base PostgreSQL jetable | 309 tests écrits d'après la seule spécification : 299 passent, 2 échouent (un seul écart), 8 observations ; couvrent les règles des 26 tests de Claude | voir n° 2 | close |
| 3 | 10 déc. 2026 | Migration 010 (appliquée le 10 déc., après la vérification) | session Claude Code séparée, lancée par Stéphane hors du projet, sur une base PostgreSQL jetable | 72 tests écrits d'après la seule spécification, tous passent ; chaque refus comparé à son message mot pour mot, et selon le cas à son code d'erreur et à sa contrainte ; couvrent les règles des 33 tests de Claude | voir n° 3 | close |
| 4 | 11 déc. 2026 | Migration 011 (utilisateur `lecteur`), appliquée le 11 déc., après la vérification | session Claude Code séparée, lancée par Stéphane hors du projet, sur une base PostgreSQL jetable, avec une vraie connexion comme `lecteur` | 216 tests écrits d'après la seule spécification : 197 réussis, 0 échoué, 19 signalés ; les deux barrières prouvées chacune seule ; une voie d'écriture hors des droits (objets larges) ; couvrent les règles des 12 tests de Claude | voir n° 4 | close |

## Sans vérification

Résultats importants pas encore vérifiés. Tenue comme les erreurs connues : Claude propose une ligne, Stéphane décide si
elle entre. État : « à vérifier », « vérifié (n° X) » ou « exempté par Stéphane », avec la raison. Le tableau de bord
les compte.

| Date | Résultat important | Catégorie | Pourquoi | État |
|---|---|---|---|---|
| 10 déc. 2026 | Migrations 006 à 008 appliquées à la vraie base | migration | appliquées avant la règle | à vérifier |
| 10 déc. 2026 | Migration 009 appliquée à la vraie base | migration | appliquée avant la règle | vérifié (n° 2) |
| 10 déc. 2026 | Migration 010 appliquée à la vraie base | migration | vérifiée avant `--migrer` | vérifié (n° 3) |
| 11 déc. 2026 | Migration 011 appliquée à la vraie base | migration | vérifiée avant `--migrer` | vérifié (n° 4) |
| 11 déc. 2026 | Erreur n° 13 corrigée : toute lecture de la vraie base passe par `lecteur` | erreur corrigée | vérification n° 5 à faire | à vérifier |
| 11 déc. 2026 | Migration 012 (objets larges : constat a de la n° 4 ; `ALTER ROLE` de `lecteur` sur lui-même : constat C de la n° 5) | migration | en préparation ; vérification à faire avant `--migrer` | à vérifier |
| 10 déc. 2026 | `docs/ARCHITECTURE.md` et son garde-fou `tests/test_architecture.py` (couches, cinq interdits, six exceptions de la v4) | règle d'architecture | écrits avant la règle | à vérifier |
| avant le 10 déc. 2026 | Mesures de `docs/METRIQUES.md` antérieures au 10 déc. (sauf la mesure v3, n° 1) | mesure | antérieures à la règle ; à ne pas présenter comme preuve sans vérification | à vérifier |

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
| Fautes de saisie de la vérité (signal du relecteur) | 31 textes (18 lignes, 6 cases, 7 titres) où les quatre outils rendent le même texte et où seule la vérité diffère | la vérité | confirmées une à une par Stéphane ; rendues comme une limite (précision 16) ; recalcul indicatif, biaisé en faveur des outils (vérité corrigée dans un seul sens), refait par le relecteur avec son propre calcul : mêmes changements (44 valeurs sur 44 hors répartition rien rendu / mal rendu, déjà tranchée) ; L en N3 passe d'échec à réussite pour les quatre outils ; la consigne reçue portait encore le chiffre 28 |

**Tirage de Stéphane** (graine 20261210, univers de 332 éléments outil × page × mesure) :

1. M1, F-13, G : vu ;
2. M2, F-71, T : vu ;
3. M3, E-98, O : vu ; chiffres justes (les 3 caractères d'écart sont des fautes de la vérité) ;
4. M1-max, I-47, L : vu ; chiffres justes ;
5. M3, A-11, L : vu ; chiffres justes (les 5 caractères d'écart sont des fautes de la vérité).

**Recalcul indicatif par le relecteur** (10 déc., dossier `C:\Users\gonza\Foyer\verification-mesure-v3-recalcul`,
liste validée par Stéphane ; `tirage_stephane\` et les résultats de Claude non envoyés) : les 16 fichiers de la
vérification n° 1, identiques (mêmes empreintes, dont son `calcul_verification.py` `589175bdc5ed2e37` et son
`choix_verification.md` `a4c67b76d95c4345`), plus `verite-corrigee-indicative.prive.json` `ff820efa7762f4ff` et
`corrections.json` `85bb13a0ae9e08ed` (35 champs, sans chiffre du recalcul de Claude). Le relecteur a vérifié que la
copie ne diffère de la vérité verrouillée que par ces 35 champs, et que chaque texte remplacé est rendu tel quel par
les quatre outils (35 sur 35). Il a ajouté un mode `--indicatif` à son calcul (contrôle du verrou désactivé et noté
dans sa sortie) ; relancé sur la vérité verrouillée, son calcul redonne ses résultats de la vérification n° 1. Il
compte 32 éléments touchés pour 31 fautes : une case qui dépend d'un en-tête corrigé est touchée sans être une faute.

**Signal du relecteur, examiné** : les lignes fausses chez les quatre outils à chaque niveau étaient toutes des fautes
de la vérité ; parmi les cases ratées par les quatre en N3, 3 le sont aussi. Voir la ligne « Fautes de saisie »
ci-dessus. Seules les fautes sur lesquelles les quatre outils s'accordent ont pu être trouvées ainsi.

## N° 2 : migration 009 (appliquée le 10 déc. 2026)

**Vérificateur** : une session Claude Code lancée par Stéphane dans `C:\Users\gonza\Foyer\verification-migration-009`,
hors du projet, sans accès à cette conversation ni à la vraie base. Base PostgreSQL jetable (conteneur lancé par
Stéphane, port 5440, même image que la vraie base, sans volume). Consigne validée par Stéphane, donnée mot pour mot :
dresser les règles de la 009 d'après la seule spécification, écrire un test par règle, tester la reprise des données
(000 à 008, données fictives, puis 009), rapporter des faits, signaler sans trancher ce qui est ambigu ou muet.

**État de la vraie base avant 009** (relevé en lecture seule du 10 déc. à 12 h 59, heure de Paris, juste avant `--migrer` ; la 009 est inscrite à 12 h 00 UTC, soit 13 h 00 à Paris) : vide, toutes
les tables à 0 ligne, migrations 000 à 005 inscrites. La reprise des données n'a donc jamais tourné sur de vraies
données : elle est vérifiée sur la base jetable, pas sur la vraie base.

**Envoyé** (liste validée par Stéphane ; empreintes SHA-256, 16 premiers caractères) :

- `migrations/000_vector.sql` à `009_controle_relecture.sql`, copies exactes (009 : `97c3d7495308c200`) ;
- `SCHEMA.md` `95f0951c70aea997` : copie de `bdd/SCHEMA.md` sans ses constats (état « créée : migrations 000 à 009
  appliquées » de la couche 1 ; « les tests de schéma les vérifient » ; « Un test vérifie les deux cas… » ; « et chacun
  a son test » ; le paragraphe « Les tests » ; la fin de la décision 36, « Construit le 10 déc. 2026… » ; la colonne
  « État » du tableau des migrations).

**Non envoyé** : les tests de Claude (`tests/test_bdd_*.py`), `pg.py`, `migrations.py`, `schema_base.py`, le résultat de
`pg --comparer`, `docker-compose.yml`, tout `.env`.

**Comparaison** : entrées intactes après la session (11 empreintes revérifiées). Le vérificateur a écrit `regles.md`
(chaque règle et sa phrase source), `tests_009.py` et `resultats.json` : **309 tests, 299 passent, 2 échouent, 8
observations**. Ses tests couvrent toutes les règles des 26 tests de Claude ; les tests de Claude ne vérifiaient ni le
texte de la raison de reprise ni le cas d'une lecture active incomplète.

| Écart ou silence | Constat | Décision de Stéphane |
|---|---|---|
| Raison de la reprise (P05, P05b) | `SCHEMA.md` annonçait « reprise de `lecture.active`, migration 009 » ; la migration écrit « reprise de lecture.active (migration 009) » ; sans effet (base vide) | la spécification s'aligne sur la migration appliquée, avec un erratum dans `SCHEMA.md` |
| Lecture active incomplète (P09) | la reprise l'inscrirait au journal, contre la décision 2 (contrôlée seulement par le code avant 009) ; sans effet (base vide) | une phrase dans `SCHEMA.md` |
| Ajouts à une lecture enregistrée (point 7) | la base refuse de modifier ou supprimer ce qu'une lecture a produit, mais laisse y ajouter des pages, blocs, lignes… | Stéphane penche pour interdire ; trois approches demandées à Claude, puis décision ; une migration 010 passerait par une vérification |
| `document` et `reponse_outil` (point 9) | hors du tableau « une lecture ne change plus » : leur modification n'est pas bloquée | idem |
| Autres silences | moment où l'unicité de `entree_sommaire.section_id` est vérifiée (tout de suite ; la clé étrangère, en fin de transaction) ; deux clés étrangères sur `activation` ; index de la clé à deux colonnes ; auteur et date des inscriptions de reprise ; contenu des tables nouvelles après reprise | à préciser dans `SCHEMA.md` avec la 010 |

**Tirage de Stéphane** (graine 20261210, la même que pour le n° 1 ; 3 au hasard parmi les 299 tests réussis, 2 parmi les
écarts) : P13-ligne (reprise : lignes identiques avant et après 009) ; K03 (un signal à sept cibles est refusé) ; E07
(relecture avec une correction « texte » permise) ; P05 (raison de la reprise) ; P09 (lecture active incomplète).
**Tirage regardé par Stéphane** (10 déc. 2026, page locale `tirage_stephane/tirage_n2.html` : règle, description du
vérificateur, code brut et résultat brut, sans avis de Claude) : P13-ligne conforme, données non vides ; K03 conforme,
bonne contrainte nommée ; E07 conforme ; P05 échec attendu (écart 1) ; P09 observation attendue (écart 2). Claude les
avait lus de son côté (lecture de modèle, qui ne remplace pas ce contrôle) dans `regles.md`, `tests_009.py` et `resultats.json` : chaque test vérifie
bien la phrase qu'il cite. K03 est refusé par la bonne contrainte (`controle_document_une_cible`, message relevé) ;
E07 insère une relecture avec `correction = 'texte'`, acceptée ; P13-ligne compare toutes les lignes, colonne par
colonne, relevées avant 009 (le jeu en contient : le test n'est pas vide) et après ; P05 lit la raison écrite par la
reprise et la compare au texte de la spécification ; P09 compte une inscription pour une lecture active de 3 pages
sur 5. 
**Limite de la vérification n° 2.** Le programme du vérificateur compte toute erreur de la base comme un refus réussi :
un test de refus peut donc passer pour une mauvaise raison (une faute de frappe dans le SQL, par exemple). Seul K03 a
été lu avec son message (`controle_document_une_cible`) : c'est le seul refus prouvé. Les autres tests de refus ne
prouvent qu'« une erreur », pas la bonne. Règle pour les vérifications suivantes (« Comment », ci-dessus).

## N° 3 : migration 010 (vérifiée, puis appliquée le 10 déc. 2026)

**Vérificateur** : une session Claude Code lancée par Stéphane dans `C:\Users\gonza\Foyer\verification-migration-010`,
hors du projet, sans accès à cette conversation ni à la vraie base. Base PostgreSQL jetable (conteneur lancé par
Stéphane, port 5440, même image que la vraie base, sans volume). Consigne validée par Stéphane, donnée mot pour mot :
dresser les règles de la 010 d'après la seule spécification, écrire un test par règle, **chaque test de refus nommant
la contrainte ou le message attendu** (règle tirée de la limite de la n° 2), faire réellement les transactions
successives, tester les lectures déjà présentes (000 à 009, données fictives, puis 010) et l'issue de secours,
rapporter des faits, signaler sans trancher ce qui est ambigu ou muet.

**Fichiers envoyés** (liste montrée à Stéphane et validée avant l'envoi) : `migrations/000` à `010` (copies exactes ;
010 : `ff2047439b04e9be…`) et `SCHEMA.md` (copie sans les constats, `2fc20b5afcad0366…`). Empreintes revérifiées
après la session : inchangées. Non envoyés : les tests de Claude (dont `tests/test_bdd_010.py`), le code de `src/`,
les résultats de la suite, les fichiers de la n° 2.

**Retirés de la copie de `SCHEMA.md`** : les 7 constats retirés pour la n° 2 ; la phrase de l'issue de secours « Les
tests de la migration 010 vérifient la procédure… » ; la fin de la décision 38 « Spécifiée le 10 déc. 2026 ;
migration 010 prévue, vérifiée avant d'être appliquée. »

**Résultat** : 72 tests, tous passent. Chaque refus est comparé à son message mot pour mot (`message_primary`), et
selon le cas à son code d'erreur (`P0001`, `23001`, `0A000`) et au nom de sa contrainte ; un refus pour une autre
raison compte comme un échec. Aucun désaccord avec les 33 tests de Claude, dont il couvre toutes les règles. En plus :
une valeur NULL fournie pour `transaction`, une modification qui ne change rien, un document qui n'a qu'une réponse,
`INSERT … SELECT` et `COPY`, une lecture interrompue, une lecture refaite en entier qui réutilise une réponse, des
données intactes après la 010, une lecture ancienne sans contenu, une autre session pendant une correction (elle
attend), des corrections de `reponse_outil` et de `ligne`, une correction qui toucherait 2 lignes. Non testé par lui :
le vrai programme `migrer` (absent du dossier, imité avec sa table `migration_appliquee`) ; les tests de Claude passent
par `migrer`.

| Écart ou silence | Constat | Décision de Stéphane |
|---|---|---|
| Journal `activation` (point 1) | un document inscrit au journal sans lecture ni réponse ne se supprime pas (`activation_document_id_fkey`) ; la spécification ne citait que lecture et réponse | la base a raison : la phrase de `SCHEMA.md` est complétée |
| Quel déclencheur désactiver (point 2) | « le déclencheur de la table », au singulier, alors que plusieurs tables en ont plusieurs | seulement celui qui refuse la modification (`BEFORE UPDATE`), sur la seule table corrigée ; `lecture.transaction` ne se corrige jamais par cette voie |
| Numéro d'une correction qui échoue (point 3) | la spécification était muette | elle n'est pas inscrite au suivi ; on corrige le fichier sous le même numéro |
| Renvois vers une autre lecture (point 4) | une ligne ajoutée peut viser, par `section.page_id`, `entree_sommaire.ligne_id`, `renvoi.section_cible_id`…, un élément d'une autre lecture ; non contrôlé par la base, antérieur à la 010 ; non testé | limite connue : erreur n° 12, **à fermer avant l'ingestion de vraies données** |
| Remarques sans décision | messages écrits pour une seule table d'exemple ; code `23001` (et non `23503`) pour une clé `RESTRICT` ; `controle_document` dans le tableau des parents mais hors des tables refusées ; dans des points de reprise, `pg_current_xact_id()` rend la transaction principale ; une autre session attend pendant une correction | aucune |

**Tirage** (graine 202612103 ; 3 au hasard parmi les 67 tests qui ne sont pas des écarts, 2 au hasard parmi les 5
écarts ou remarques testés ; le point 4, sans test, ne pouvait pas être tiré ; page locale
`tirage_stephane/tirage_n3.html` : règle, attendu, obtenu, code brut, sans avis de Claude).
**Tirage regardé par Stéphane** (10 déc. 2026) ; **ses cinq verdicts, tous « conforme »** :
**R11-close-La-ligne** conforme (attendu et obtenu : même message mot pour mot, même code `P0001` ; le refus vient du
déclencheur de la décision 38, pas d'une autre erreur) ; **R8-document-delete-libre** conforme (« Obtenu : {} » est
normal, le contrôle est le compte à 0 après la suppression) ; **R4-meme-transaction** conforme (`lecture.transaction`
= `pg_current_xact_id()` = 877 ; un seul des neuf ajouts refusé aurait fait échouer le test) ; **R12-ligne** conforme
(« Artcle 1 » devient « Article 1 », déclencheur réactivé, trace inscrite ; le fichier suit l'ordre de la
spécification ; son commentaire dit « décidé par : personne (essai) ») ; **R13-correction_ancienne_valeur_absente.sql**
conforme (message attendu, valeur inchangée, déclencheur actif, 14 traces avant et après : l'échec non silencieux
demandé). **Précision de Claude, après le tirage** : pour R8, le compte à 0 est à la ligne 371 de `tests_010.py`
(Stéphane avait noté la ligne 115), repris comme verdict par `reussite` (lignes 98 à 108) ; le verdict n'en change pas.

**Limite de la vérification n° 3.** R8-document-delete-libre crée et supprime le document dans la même transaction :
il ne prouve pas qu'un document enregistré plus tôt se supprime plus tard ; ce cas est couvert par le test de Claude
`test_document_sans_lecture_supprimable`. L'issue de secours n'a été vérifiée par le relecteur qu'avec un suivi imité.
La 010 a été vérifiée avant d'être appliquée.

**Application** : `--migrer` lancé par Stéphane le 10 déc. 2026 ; la 010 est inscrite à 20 h 46 UTC, soit 21 h 46 à
Paris (`pg --etat` affiche l'heure UTC sans le dire). Contrôle de Claude juste après, par des `SELECT` seulement :
11 migrations appliquées, aucune en attente ; empreinte de la 010 en base identique au fichier vérifié ; 15
déclencheurs de la 010 sur 15 présents et actifs ; `lecture.transaction` en `xid8`, obligatoire, sans valeur par
défaut ; 16 tables, toutes vides (aucune lecture n'a reçu le `0` de la reprise). Ce contrôle n'était pas protégé :
la mise en lecture seule de la session est arrivée trop tard (« lecture seule : off ») ; seul le second relevé, celui
de l'heure, a tourné en lecture seule. Voir l'erreur connue n° 13 (`docs/ERREURS_CONNUES.md`).

## N° 4 : migration 011 (vérifiée, puis appliquée le 11 déc. 2026)

**Vérificateur** : une session Claude Code lancée par Stéphane dans `C:\Users\gonza\Foyer\verification-migration-011`,
hors du projet, sans accès à cette conversation ni à la vraie base. Base PostgreSQL jetable (conteneur lancé par
Stéphane, port 5440, même image que la vraie base, sans volume). Consigne validée par Stéphane, donnée mot pour mot,
complétée par lui de deux interdictions (aucun fichier hors du dossier, aucune commande docker) : dresser les règles
de la 011 d'après la seule spécification, écrire un test par règle, chaque refus comparé à son code et à son message
mot pour mot, tester les deux barrières chacune seule, les rôles déjà existants, une deuxième base du même serveur et
les voies d'écriture indirectes, faire une **vraie connexion** comme `lecteur` sur le serveur jetable avec un mot de
passe inventé, noté nulle part.

**Fichiers envoyés** (liste validée par Stéphane avant l'envoi ; empreintes SHA-256, 16 premiers caractères) :
`migrations/000` à `011`, copies exactes (011 : `d195819a593a43ce`) ; `SCHEMA.md` `d90849c2fa92ae49`, copie de
`bdd/SCHEMA.md` (`25a47b7af7f916f4`) sans les constats retirés pour la n° 3, sans la fin de la décision 38
(« Spécifiée… vérifiée (n° 3), puis appliquée… ») et sans celle de la décision 39 (« Spécifiée le 11 déc. 2026 ;
migration 011 prévue… »). Empreintes revérifiées après la session : inchangées. Non envoyés : les tests de Claude
(`tests/test_bdd_011.py`), le code de `src/`, les résultats de la suite, tout `.env`.

**Résultat** : 216 tests, **197 réussis, 0 échoué, 19 signalés** (un fait relevé sans verdict, la spécification ne
disant pas ce qui est attendu). Cinq scénarios : rôle absent (A) ; deuxième base du même serveur (B) ; rôle déjà
existant avec des pouvoirs (C, D) ; rôle déjà existant membre de `pg_write_all_data`, avec un réglage par base (E).
31 tests par vraie connexion (`session_user` = `lecteur`). Les deux barrières prouvées séparément : `25006`
« cannot execute INSERT in a read-only transaction », puis, la lecture seule levée, `42501` « permission denied for
table document » ; un `INSERT` donné par erreur à `lecteur` reste refusé par la seule lecture seule. Aucun désaccord
avec les 12 tests de Claude, dont il couvre toutes les règles ; ceux-ci, par `SET ROLE`, ne testaient que les droits
(`SET ROLE` n'applique pas la lecture seule du rôle). Le mot de passe inventé n'apparaît dans aucun de ses fichiers ;
`lecteur` remis en `NOLOGIN PASSWORD NULL` à la fin.

| Écart ou silence | Constat | Décision de Stéphane |
|---|---|---|
| a. Objets larges | la lecture seule levée par la session, `lecteur` crée et écrit un objet large (`lo_from_bytea`) : les droits ne l'en empêchent pas, contre « les droits suffisent » | empêcher (retrait de l'usage des fonctions de création) et détecter (0 objet large, dans `--comparer` et le tableau de bord), dans une **nouvelle migration 012** ; la 011 reste telle qu'elle a été vérifiée ; d'abord des tests qui essaient vraiment chaque voie de création, fastpath compris, puis la règle dans `SCHEMA.md` |
| b. Rôle déjà existant mal réglé | la 011 ne retire ni l'appartenance à `pg_write_all_data` ni un réglage par base qui lève la lecture seule (scénario E) | limite connue : la 011 ne corrige pas un rôle déjà mal réglé ; son état est vérifié avant chaque application |
| c. `INHERIT` | le rôle est créé `NOINHERIT` ; un rôle déjà existant garde `INHERIT` | limite connue, comme b |
| d. Table temporaire sous la lecture seule | refusée (`25006`) : l'exception ne vaut qu'après avoir levé la seconde barrière | la phrase de la décision 39 est corrigée : objets temporaires possibles seulement si la session lève sa lecture seule |
| e. Autres objets temporaires | vue, séquence et fonction temporaires acceptées, la lecture seule levée | comme d |
| f. Séquences | aucun droit ; même la lecture de `last_value` est refusée | limite connue |
| g. Autres bases | `lecteur` se connecte à `postgres` (`CONNECT` donné à `PUBLIC`), en lecture seule | limite connue |
| h. Fonctions | 125 exécutables par `PUBLIC` ; 0 `SECURITY DEFINER` | aucune |
| Remarque | `ALTER ROLE … NOSUPERUSER` exige que `couverture` soit superutilisateur | aucune |

**Tirage** (graine 202612114 ; 3 au hasard parmi les 197 tests réussis, 2 au hasard parmi les 19 signalés ; page
locale `tirage_stephane/tirage_n4.html` : règle, attendu, obtenu, code brut, sans avis de Claude). **Tirage regardé
par Stéphane** (11 déc. 2026) ; ses cinq verdicts : **R-B-R1-lecture-vue** conforme, vraie connexion vérifiée ;
**A-R5-insert** conforme, bonne cause ; **A-R1-ligne** conforme ; **R-A-R16-temp-lecture-seule** écart attendu
(constat d) ; **R-postgres-connexion** écart attendu (constat g). En préparant la page, Claude a corrigé un extrait de
code mal placé (`A-R1-ligne`, identifiant construit dans une boucle) ; page refaite avec la même graine, même tirage.

**Limite de la vérification n° 4.** « Jamais de repli sur `couverture` » est une règle du code : non testée. Le
constat a reste ouvert jusqu'à la 012. La 011 a été vérifiée avant d'être appliquée.

**Application** : état du rôle `lecteur` sur le serveur de la vraie base vérifié par Stéphane avant `--migrer`, dans
`psql`, en session en lecture seule (`SET default_transaction_read_only = on`) : sorties conformes aux valeurs
attendues (pas de droit de connexion, `NOINHERIT`, aucun pouvoir, pas de mot de passe, seul réglage
`default_transaction_read_only=on`, aucune appartenance, aucun réglage par base, rien possédé, aucun droit dans la
vraie base, 11 migrations, 000 à 010) ; Claude n'a pas vu ces sorties. Le constat b ne s'applique donc pas à ce
serveur. `--migrer` lancé par Stéphane le 11 déc. 2026 ; la 011 est inscrite à 13 h 13 UTC, soit 14 h 13 à Paris.
Stéphane donne ensuite à `lecteur` le droit de connexion et son mot de passe, à la main, hors de Claude Code, et
range le mot de passe dans `.env`. Contrôle de Claude juste après, **en vraie connexion comme `lecteur`** (première
connexion de ce rôle à la vraie base ; mot de passe lu dans `.env` par le script, avec l'accord de Stéphane, jamais
affiché) : `session_user` = `lecteur`, lecture seule `on` dès l'ouverture ; 12 migrations, aucune en attente, aucun
problème ; empreinte de la 011 en base identique au fichier vérifié (`d195819a593a43ce`) ; `SELECT` permis sur
`document` et sur la vue `table_des_matieres` (0 ligne : la base est vide) ; `INSERT` refusé par la lecture seule
(`25006`, « cannot execute INSERT in a read-only transaction »), puis, la lecture seule levée dans la session, par
les droits (`42501`, « permission denied for table migration_appliquee ») ; rien d'écrit (essais dans des
transactions annulées, 0 ligne d'essai dans le suivi).

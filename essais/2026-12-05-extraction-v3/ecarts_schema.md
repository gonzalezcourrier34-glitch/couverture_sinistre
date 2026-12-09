# Écarts entre les réponses de faisabilité et le schéma de la couche document (point de départ de l'étape 3)

9 déc. 2026. Comparaison faite par Claude entre les réponses de Stéphane (`questions_faisabilite.md`, Q1 à Q17) et
`bdd/SCHEMA.md` (couche document : tables, décisions 1 à 30, questions ouvertes ; migrations 000 à 005 appliquées,
006 à 008 écrites). Rien n'est modifié dans le schéma ni dans les migrations : les choix de structure sont à
Stéphane.

## Le constat principal

La moitié des exigences relève de la **couche métier**, pas de la couche document. Le schéma le pose dès sa première
page : « La couche document ne sait rien des contrats » ; le bloc décrit la forme, pas le sens (une garantie ou une
exclusion sont des interprétations, couche 2). Le partage protège ce qui a été lu des erreurs d'interprétation ;
l'étape 3 doit dire ce qu'elle prend en charge.

## 1. Déjà couvert par la couche document

| Exigence | Où dans le schéma |
|---|---|
| Adresse : document, page, article (Q1) | `document` (empreinte), `page`, `section.numero`, coordonnées de chaque ligne et case |
| Texte source mot pour mot (Q1) | `ligne.texte` « exactement tel que lu » (décision 8) ; la ligne est l'unité de citation |
| Tableaux cellule par cellule (plan, étape 3) | `cellule` : grille sans trou, fusions, cases vides gardées (décisions 19, 20) |
| Ligne entière d'un tableau (Q5) | Se calcule à partir de `cellule.rangee` |
| Outil et provenance (plan) | `bloc.outil`, `version_outil`, `source_texte` ; `reponse_outil` (prix, durée, réglages) |
| Titre parent d'une puce (Q5) | `section` : arbre du plan (`parent_id`) |
| Renvois explicites, dont aux conditions particulières (Q6, Q17) | `renvoi`, `type_cible = externe` pour les CP (décisions 21, 22) |
| Caractère de contrôle des puces de B (vérification 1) | Gardé tel quel dans `ligne.texte` : voulu, la correction se fait ailleurs |

## 2. Ce qui manque à la couche document (travail de l'étape 3)

1. **Le résultat des contrôles** (plan, étape 8 ; Q16). Aucune table ne garde un signal. Il faudrait par exemple une
   table `controle` : élément visé (bloc, ligne, case ou renvoi), règle et sa version, résultat, date. C'est la
   condition du « zéro erreur silencieuse » (Q14).
2. **La décision de l'expert** (étape 11) : valider, corriger ou rejeter un élément, avec sa raison. Aucune table.
3. **La décision d'aiguillage** (étapes 6 et 10). `bloc.type_bloc` dit texte, image ou tableau, mais ni pourquoi ni
   par quelle règle. Les 7 listes d'exclusions encadrées de B seraient enregistrées `tableau` sans que l'erreur se
   voie. Pour mesurer l'erreur d'aiguillage, il faut garder la règle qui a décidé.
4. **Un renvoi rattaché mais douteux.** Le renvoi de A 5.4 vers « 2.4 » serait rattaché à la section 2.4 sans signal,
   alors que la bonne cible est sans doute 5.4. Un contrôle (point 1) peut le signaler ; le schéma n'a pas d'état
   « rattachement à vérifier ».
5. **L'en-tête d'une case.** `cellule.entete` dit seulement oui ou non : ni rangée ou colonne, ni lequel s'applique à
   une case. La mesure v3 a montré que c'est là que les outils se trompent (précision 14 bis).
6. **La puce ou l'alinéa** (Q5). Le schéma a la ligne (trop petite) et le bloc (parfois trop gros) ; il marque les
   puces du texte reconnu (`marque`, nature `liste`), pas celles du texte natif. **À trancher** : l'alinéa est-il une
   forme (couche document) ou une clause (couche métier) ?

S'y ajoutent les questions ouvertes du schéma, toujours valables : tableau coupé sur deux pages ; renvois vers un
tableau ou une page non rattachés (le « page 8 » du lexique de A en est un).

## 3. Ce qui relève de la couche métier (étape 12)

- la valeur typée : montant, unité, périmètre, indexation (Q1, Q5) ;
- le type de clause : garantie, exclusion, limite, franchise, condition (Q1) ;
- les familles ajoutées : exceptions aux exclusions, indexation, mode d'évaluation (Q4) ;
- les liens de Q6 : montant → garantie → formule, exclusion → exception, terme → définition applicable selon la
  section ;
- la marque « conditionné aux conditions particulières » (Q17) ;
- le rattachement des exclusions générales à chaque garantie (Q12).

Tout cela pointera vers les lignes et les cases de la couche document, avec des liens qui empêchent de supprimer ce
qui est cité (prévu par le schéma, décision 4).

## Décisions de Stéphane (9 déc. 2026)

**Périmètre : option 2**, la garde et la provenance complète : écarts 1 (contrôles), 2 (relecture), 3 (aiguillage),
4 (renvoi douteux, comme contrôle) et 5 (en-têtes de case). L'écart 6 (l'alinéa) est renvoyé à la couche métier.

Les sept points validés :

1. **Les blocs ne sont jamais modifiés** : un nouvel aiguillage crée une nouvelle lecture, l'ancienne reste pour
   comparer. **Une règle dans la base refuse toute modification** des tables d'une lecture : page, bloc, ligne,
   segment, marque, cellule, section, entrée de sommaire, renvoi.
2. **`bloc.regle_aiguillage`**, obligatoire : la branche de la règle qui a décidé du type du bloc. La version de la
   règle reste dans `lecture.methode` (elle vaut pour toute la lecture).
3. **`controle_document`** dans la couche 1, ne visant que des éléments de la couche document (une colonne facultative
   par sorte d'élément, exactement une remplie : `num_nonnulls(...) = 1`) ; plus tard `controle_metier` dans la
   couche 2. Raison : la couche document ne sait rien des contrats.
4. **`relecture`** au-dessus des couches : elle vise les contrôles de n'importe quelle couche (une couche haute peut
   pointer vers une couche basse, jamais l'inverse).
5. **Les règles versionnées dans le code**, comme les consignes : une version écrite dans le code, l'empreinte du code
   notée dans un manifeste, un test qui échoue si le code change sans que la version monte. Pas le commit seul : un
   essai peut tourner sur du code non commité.
6. **L'hésitation d'une règle est un contrôle** (« aiguillage hésitant », avec le second choix dans son résultat),
   pas une colonne de `bloc`.
7. **L'en-tête de case** (écart 5) attend l'essai de Docling (étape 7) avant d'être figé.

**Migration** : une nouvelle migration 009 ; les migrations 006 à 008, écrites mais non appliquées, restent telles
qu'elles ont été relues.

**Suppression des lectures** (remarque de Stéphane) : une lecture citée par un contrôle, une relecture ou la couche
métier ne peut pas être supprimée, et c'est voulu. Mais supprimer une ancienne lecture efface de quoi comparer deux
versions d'une règle : **en général, on désactive une lecture plutôt que de la supprimer.**

**Précisé ensuite par Stéphane (9 déc.)** :
- **Suppression d'une lecture : l'habitude, plus une garde.** La base refuse de supprimer une lecture qui a été active
  un jour (une colonne garde la trace « a été active ») ; une lecture ratée, jamais utilisée, peut être effacée. Une
  lecture citée reste protégée par les liens.
- **Exceptions au refus de modification** : `lecture.active` peut changer (pour désactiver) ; les rattachements faits
  après coup (`entree_sommaire.section_id`, `renvoi.section_cible_id`) peuvent changer, **et chaque changement est
  journalisé** (ancienne cible, nouvelle, date, raison). Corriger un renvoi mal rattaché, comme celui de A 5.4, ne
  demande pas de relire tout le document. Aucune autre colonne des tables d'une lecture ne change.

## Restait à décider (avant le 9 déc.)

- ~~Le périmètre de l'étape 3~~ : option 2.
- ~~Le point 6 : l'alinéa~~ : renvoyé à la couche métier.
- ~~La forme et la place des tables `controle` et `relecture`~~ : une table de contrôles par couche, la relecture
  au-dessus des couches.

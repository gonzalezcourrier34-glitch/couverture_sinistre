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

## À décider par Stéphane

- Le périmètre de l'étape 3 : les points 1 à 6 ci-dessus, ou une partie.
- Le point 6 : l'alinéa, forme ou clause.
- La forme des tables `controle` et `relecture`, et leur place (couche document, ou à côté de toutes les couches).

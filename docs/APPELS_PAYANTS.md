# Appels payants : critères et témoins prévus

Écrits le 21 déc. 2026, avant tout code d'appel, pour la phase 3 de la Partie 2 (banc d'essai), quand ce code existera
(`docs/FEUILLE_DE_ROUTE.md`, phase 0 : « un critère et un témoin "jamais deux appels payés pour la même réussite" » ;
« le coût de chaque appel gardé dès le premier », erreur connue n° 9). Rien n'est codé ici. Chaque critère aura son
test, et chaque test son **témoin** : le même test lancé sur une version du code privée de la règle doit échouer, sinon
le test ne prouve rien.

Le côté base est déjà écrit dans `bdd/SCHEMA.md` (table `reponse_outil`, migrations 008 et 014) : une seule réponse
retenue par appel, toutes les tentatives gardées, `prix` et `duree_ms` obligatoires. La base garde la trace ; elle
n'empêche pas de payer. Ces critères portent sur le code qui appelle.

Tous les tests utilisent un **faux service** : il compte ses appels, peut échouer, être lent ou facturer un échec, et
ne coûte rien. Aucun test n'appelle Mistral.

## J : jamais deux appels payés pour la même réussite

L'**appel** est la clé du verrou de `reponse_outil` : document, page, empreinte de l'image, outil, version de l'outil,
réglages normalisés.

| N° | Critère | Test prévu | Témoin |
|---|---|---|---|
| J1 | Avant tout appel payant, le code cherche dans la base une réponse retenue (réussie, pas un doublon) pour le même appel ; s'il la trouve, il la réutilise et n'appelle pas le service. | Une lecture interrompue puis refaite : le faux service compte **zéro** appel pour les pages déjà reconnues (critère déjà écrit dans `SCHEMA.md`, `reponse_outil`). | Même test avec la recherche retirée : le compteur dépasse zéro, le test échoue. |
| J2 | La recherche se fait sur les réglages passés par la fonction de normalisation unique, la même qu'à l'enregistrement. | Deux écritures de même sens (une valeur égale au défaut de la version, l'ordre des clés) : zéro appel. Des réglages vraiment différents : un appel, c'est un autre appel. | Recherche sur les réglages bruts : la première moitié du test échoue (un appel de trop). |
| J3 | Après un échec, un nouvel appel est permis ; après une réussite, jamais. | Le faux service échoue puis réussit : deux appels ; une troisième lecture : zéro appel. | Recherche qui compte aussi les échecs comme retenus : la réussite n'est jamais tentée, le test échoue. |
| J4 | Deux ingestions simultanées paient au plus un doublon, gardé avec son prix et signalé ; un verrou viendra si les doublons deviennent fréquents (règle de `SCHEMA.md`, `reponse_outil`, décision de Stéphane du 21 déc. 2026). | Deux processus, faux service lent, même page : au plus deux appels ; dans la base, une réponse retenue et au plus un doublon (`doublon_de` vers elle), avec son prix et sa durée ; l'ingestion signale le doublon à l'écran. | Seconde réussite perdue, ou rangée en erreur, ou non signalée : le test échoue. |
| J5 | Chaque réponse est enregistrée tout de suite après l'appel, dans sa propre transaction, réussie ou non, avant la lecture qui s'en sert. | La lecture est refusée après l'appel : la réponse reste dans la base, et une nouvelle lecture compte zéro appel. | Réponse enregistrée dans la transaction de la lecture : elle disparaît avec le refus, et la relance repaie. |

## K : le coût de chaque appel gardé dès le premier (erreur n° 9)

| N° | Critère | Test prévu | Témoin |
|---|---|---|---|
| K1 | Chaque appel payant, réussi ou non, laisse son prix (dollars US, `numeric`) et sa durée dans `reponse_outil`, dès le premier appel. Un échec facturé garde son prix. | Le faux service facture un échec : la ligne existe, en erreur, avec son prix. | Échec non enregistré : la ligne manque, le test échoue. Un appel enregistré sans coût est refusé (critère C12 de la feuille de route). |
| K2 | Le prix vient de ce que le service renvoie (pages ou unités facturées) multiplié par un tarif écrit dans le code, avec sa source et sa date. Il n'est jamais estimé après coup. | Le faux service renvoie 3 pages facturées : le prix vaut 3 × le tarif. | Prix calculé sur le nombre de pages demandées et non facturées : écart, le test échoue. |
| K3 | Avant un lot, l'estimation est annoncée (règle de `CLAUDE.md`) ; après le lot, le total réel se lit dans la base et se compare à l'estimation. | Un lot fictif : le total affiché égale la somme des lignes du lot, échecs et doublons compris. | Total qui ignore les échecs : écart, le test échoue. |
| K4 | Le coût de toute la Partie 2 se calcule depuis la base seule, et le tableau de bord l'affiche. | Base jetable avec des lignes connues : le tableau de bord donne le total exact. | Tableau de bord qui lit le journal des analyses de la v4 : écart, le test échoue. |

**Erreur n° 9** (décision de Stéphane, 21 déc. 2026). Elle se fermera avec K1 à K4 pour la refonte. Sa part
de la v4 (le coût des bancs et des passes `juger`, gardé nulle part) devient une limite notée : la v4 est archivée.

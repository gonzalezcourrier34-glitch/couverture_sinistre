# Observation pendant le tirage : les CG sont presque toutes faites de N2

Note du 5 déc. 2026, écrite **pendant** le tirage, à la demande de Stéphane. Elle ne change rien à la mesure v3 :
les définitions des niveaux (`criteres_extraction_v3.md`) et le protocole (`protocole_tirage.md`) restent tels
quels, et le classement continue avec les mêmes définitions. Les chiffres définitifs iront dans `docs/METRIQUES.md`,
dans le compte rendu de la mesure v3.

## Ce qui a été vu
Comptes tirés de `tirage.json` après **89 pages classées** (dernière réponse à 19 h 46) :

| Réponse | N1 | N2 | N3 | N4 | rien à lire |
|---|---|---|---|---|---|
| Pages | 5 | **76** | 3 | 3 | 2 |

Soit **85 % de N2** parmi les pages montrées. Stéphane : « beaucoup de N2, c'est quasi la base ». La cause tient à
la définition : une page est N2 dès qu'elle contient une puce, une énumération, un retrait ou un encadré ; or une CG
range presque tout en listes (garanties, exclusions, conditions, obligations). Une page de texte sans aucune liste
(N1) est rare ; une page avec un tableau (N3, N4) l'est plus encore.

## Suite, le 6 déc. 2026 : N4 est bien plus fréquent que N3
Après **278 pages classées** : N1 7 (3 %), N2 234 (84 %), N3 4 (1 %), **N4 27 (10 %)**, rien à lire 6 (2 %).
N2 reste la base. Et contre l'attente (le protocole pensait N4 rare), **un tableau de ces CG a presque toujours une
case fusionnée** : les tableaux sans fusion (N3) sont dix fois moins nombreux que les autres. C'est la lecture des
cases fusionnées qui compte pour les tableaux, donc pour l'argent (plafonds, franchises). À la demande de Stéphane,
une lecture des résultats pondérée par ces parts est écrite avant toute annotation (`lecture_ponderee.md`).

## Pistes pour la suite (aucune ne s'applique à la mesure en cours)
1. **Les listes sont la forme de base d'une CG.** Pour l'étage 2 (la couche métier), c'est sans doute la structure à
   lire le mieux : une exclusion, une condition, une garantie sont souvent un élément de liste.
2. **La v3 ne mesure pas les listes comme telles** : elle mesure les lettres (L), l'ordre (O) et les titres (T), pas le
   découpage en éléments ni leur imbrication. Une version future des critères pourrait le faire, et découper N2 en
   sous-niveaux (listes simples, listes imbriquées, encadrés, deux colonnes).
3. **Le plus fréquent n'est pas le plus important.** Les tableaux (N3, N4) sont rares mais portent l'argent
   (plafonds, franchises). Les résultats par niveau pourront se lire de deux façons : pondérés par la fréquence (ce
   qu'un outil donne sur une vraie CG) et pondérés par le risque (une erreur sur un plafond coûte plus qu'une erreur
   dans un paragraphe).
4. **La part de chaque niveau décrit le corpus.** Elle peut servir à choisir les pages des mesures futures, par
   exemple en tirant davantage dans les niveaux rares (tirage stratifié), annoncé avant le tirage.
5. **Pourquoi des puces et des tirets ?** Question de Stéphane : « pourquoi un document d'assureur est quasiment
   toujours pensé avec des puces ou des tirets ? ». Réponses possibles, **hypothèses à vérifier** avant d'en faire une
   affirmation du projet :
   - **le droit pousse à découper** : le Code des assurances veut des exclusions « formelles et limitées »
     (art. L113-1), et la jurisprudence écarte une exclusion qu'il faut interpréter ; il veut aussi les exclusions et
     déchéances en « caractères très apparents » (art. L112-4). Une exclusion par tiret se cite seule ;
   - **la liste porte une logique** : « sont exclus : – … – … » se lit « l'un ou l'autre » ; « la garantie
     s'applique si : – … – … » se lit souvent « tous à la fois ». La mise en page encode des « et » et des « ou », ce
     que la chaîne de règles de la v4 traduisait en conditions Prolog ;
   - **les contrats s'écrivent par morceaux** : une bibliothèque de clauses où l'on ajoute ou retire un tiret d'une
     édition à l'autre (à vérifier en comparant deux éditions d'une même CG) ;
   - **la lisibilité est une exigence** : le document d'information normalisé (IPID, règlement d'exécution (UE)
     2017/1469) est bâti en rubriques à puces (« Qu'est-ce qui est assuré ? », « Qu'est-ce qui n'est pas assuré ? »).

   **Ce que cela ouvre** : si un élément de liste est une unité de sens (une exclusion, une condition), le **trajet
   de l'expert** (étage 5) passe d'élément en élément : pour chaque exclusion de la liste, s'applique-t-elle au
   sinistre ? L'unité de pas du trajet serait l'élément de liste plutôt que la clause entière. Questions mesurables :
   quelle part des éléments de liste sont des exclusions, des conditions, des garanties ? Le « et » ou le « ou »
   d'une liste est-il toujours écrit, ou faut-il le déduire ?
6. **Un niveau « schéma »** (fin du tirage, 6 déc. 2026). Aucun niveau des critères v3 ne couvre les schémas ;
   Stéphane en a relevé **6, tous dans la CG F** (`schemas.json`), classés N2 pour les trois premiers et N4 pour les
   trois suivants (la façon de faire a changé entre le 301ᵉ et le 334ᵉ rang). Aucun n'est parmi les 21 pages
   retenues ; Stéphane a vérifié que les 6 pages N4 retenues ont toutes de vrais tableaux (plus de 6 tableaux en
   tout). Ce que ces schémas montrent :
   - **un seul assureur** les emploie : F explique par des dessins ce que les autres CG expliquent par du texte ; la
     part des schémas dépend donc de l'assureur, pas des CG en général ;
   - **trois sens de lecture** : de gauche à droite (F-92, F-78, F-86, F-22), circulaire avec une information au centre
     et d'autres autour (F-7), en chemin, de gauche à droite puis vers le bas puis retour (F-62) ;
   - la mesure de l'**ordre (O)**, pensée pour une page lue de haut en bas, ne s'y applique pas : un niveau « schéma »
     devra dire quel ordre est le bon, ou mesurer autre chose (chaque information reste-t-elle reliée à la bonne ?) ;
   - **pour l'étage 5** : F-62 est un trajet dessiné par l'assureur lui-même (des étapes à enchaîner), et F-7 une
     notion centrale avec ses dépendances. Ces pages pourraient servir de modèles de trajets.

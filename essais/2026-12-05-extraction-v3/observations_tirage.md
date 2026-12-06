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

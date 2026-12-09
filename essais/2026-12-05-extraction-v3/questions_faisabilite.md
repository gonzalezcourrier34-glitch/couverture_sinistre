# Étape 2 du plan : questions de faisabilité (A et B)

Questions proposées par Claude le 9 déc. 2026, pour écrire, avant toute mesure, ce qu'il faut extraire, où ça se
trouve et quel seuil j'accepte. Les réponses sont à écrire par Stéphane. Quand une note apporte déjà un élément de
réponse, elle est indiquée sous la question.

## A. Ce que l'extraction doit servir

1. Qui se sert de ce que tu extrais : la chaîne de règles, la lecture des clauses, l'expert qui relit, ou les trois ?
   Chacun a-t-il besoin de la même chose ?

   *Réponse :*

2. Quelle question d'expert l'extraction doit-elle permettre de trancher ? « Ce sinistre est-il couvert ? »,
   « Jusqu'à combien ? », « Avec quelle franchise ? »

   *Réponse :*

3. Quel est le **service minimum** : ce dont tu ne peux pas te passer pour qu'un « couvert » soit défendable devant
   un gestionnaire ?

   *Réponse :*

## B. La liste des informations

4. Pour A et pour B, quelles familles retiens-tu ? Garanties, exclusions, franchises, plafonds, définitions,
   conditions (de garantie, de déclaration, de délai), renvois aux conditions particulières, autre ?

   *Réponse :*

5. Pour chaque famille, quelle est la **plus petite unité utile** : la clause entière, la phrase, la case d'un
   tableau, le montant seul ?

   *Réponse :*

6. Une information peut-elle exister sans son contexte ? Par exemple, un plafond n'a de sens qu'avec sa garantie, et
   une exclusion qu'avec ce qu'elle exclut. Quels **liens** doivent survivre à l'extraction ?

   *Réponse :*

## C. Où ça se trouve

7. Pour chaque famille, dans A puis dans B : est-elle en prose, dans un tableau, dans une annexe, ou en renvoi
   (« voir article 12 », « selon le tableau des garanties ») ?

   Éléments : `comptes_a_b.md` (tableaux, renvois).

   *Réponse :*

8. Une même information est-elle écrite **deux fois** (prose et tableau) ? Si les deux disent des choses
   différentes, laquelle fait foi ?

   *Réponse :*

9. Les montants et les pourcentages : sont-ils surtout dans les tableaux, ou aussi dans la prose ?

   Éléments : `comptes_a_b.md` (A : 40 montants dans un tableau, 43 en prose, écrits « EUR » ; B : 22 et 71).

   *Réponse :*

10. Qu'est-ce qui est **propre à A ou à B** et risque de ne pas se retrouver dans un autre contrat ?

    Éléments : `comptes_a_b.md` (« EUR » dans A ; peu de renvois rattachés dans A ; faux titre racine dans B).

    *Réponse :*

## D. Ce qui coûte cher

11. Parmi tes « couverts à tort » passés, combien viennent d'une information **mal lue ou manquante** ? Combien
    d'un mauvais raisonnement sur une information bien lue ? Seuls les premiers concernent l'extraction.

    Éléments : `couverts_a_tort_causes.md` (27 cas : aucun texte mal lu ; R 20, V 5, E1 1, E2 1 ; en cause, la
    structure : type des clauses, définitions, renvois).

    *Réponse :*

12. Quelle erreur d'extraction produirait un « couvert à tort » ? Une exclusion manquée, une condition perdue, un
    plafond lu trop haut, une case rattachée à la mauvaise garantie ?

    Éléments : `couverts_a_tort_causes.md` (« Ce qui touche quand même l'extraction »).

    *Réponse :*

13. Et à l'inverse, quelles erreurs ne coûtent presque rien : un titre mal classé, un saut de ligne, l'ordre de deux
    paragraphes ?

    *Réponse :*

## E. Le seuil

14. Pour les familles coûteuses, quel seuil acceptes-tu ? Zéro erreur, ou un taux, avec relecture humaine de tout le
    reste ?

    *Réponse :*

15. Quelle part de **relecture** acceptes-tu ? Une extraction qui envoie 30 % des éléments à l'expert est sûre, mais
    elle est chère en temps. Où places-tu la limite ?

    *Réponse :*

16. Comment saurais-tu, **sans vérité**, qu'un élément est douteux et doit partir en relecture ? Ce sont les futurs
    contrôles de l'étape 8.

    *Réponse :*

## F. Ce que tu ne fais pas

17. Qu'est-ce que tu laisses volontairement de côté pour cette étape : schémas, pages scannées, conditions
    particulières, éditions successives ?

    *Réponse :*

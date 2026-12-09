# Étape 2 du plan : questions de faisabilité (A et B)

Questions proposées par Claude le 9 déc. 2026, pour écrire, avant toute mesure, ce qu'il faut extraire, où ça se
trouve et quel seuil j'accepte.

**Statut des réponses.** Rédigées d'abord comme propositions par Claude, dans une autre conversation, après relecture
des deux textes : A (48 p., 2025) et B (109 p., 2017). **Relues et adoptées par Stéphane le 9 déc. 2026 : ce sont ses
réponses.** Les constats des parties C et D (ce que disent les textes, et où) ont été vérifiés sur les PDF par Claude
le même jour : voir « Vérification des constats » à la fin. Deux points y sont précisés, signalés par
*[vérification n]* dans les réponses. Les noms des formules de B sont remplacés par « formule 1 » (la plus haute) et
« formule 2 », pour ne pas identifier le produit.

## A. Ce que l'extraction doit servir

1. Qui se sert de ce que tu extrais : la chaîne de règles, la lecture des clauses, l'expert qui relit, ou les trois ?
   Chacun a-t-il besoin de la même chose ?

   *Réponse :* Les trois, mais ils n'ont pas besoin de la même chose.
   - La chaîne de règles a besoin de valeurs typées : le montant, son unité, sa base d'indexation, la garantie à
     laquelle il est rattaché et le type de la clause (garantie, exclusion, limite, franchise, condition).
   - La lecture des clauses a besoin du texte complet de la clause, avec son contexte : le titre parent, les
     définitions qu'elle utilise et les renvois qu'elle fait.
   - L'expert a besoin de pouvoir vérifier : la page, le numéro d'article et le texte d'origine, mot pour mot.

   Conséquence : chaque élément extrait garde trois couches, la valeur typée, le texte source et l'adresse (document,
   page, article). Si l'une des trois manque, l'élément n'est utile qu'à une partie des utilisateurs.

2. Quelle question d'expert l'extraction doit-elle permettre de trancher ? « Ce sinistre est-il couvert ? »,
   « Jusqu'à combien ? », « Avec quelle franchise ? »

   *Réponse :* La question 1, « couvert ou non », passe en premier : c'est elle qui produit les « couverts à tort ».
   Les questions « jusqu'à combien » et « avec quelle franchise » viennent ensuite, mais il faut les extraire dès
   maintenant. Dans les deux contrats, un plafond ou un seuil peut en effet changer la réponse sur la couverture
   elle-même :
   - A, Défense et Recours (2.14) : les dommages inférieurs à 250 EUR sont exclus ;
   - B, Matériel multimédia (3.1.7.2.13) : les dommages inférieurs à 60 € sont exclus.

3. Quel est le **service minimum** : ce dont tu ne peux pas te passer pour qu'un « couvert » soit défendable devant
   un gestionnaire ?

   *Réponse :* Pour une garantie donnée, il faut au minimum :
   - la clause qui accorde la garantie ;
   - toutes ses exclusions, les exclusions propres à la garantie et les exclusions générales ;
   - ses conditions : prévention, délai de déclaration, plainte à déposer ;
   - les définitions des termes qui délimitent la garantie (« vol », « effraction », « tempête », « contenu »…) ;
   - la mention éventuelle « applicable si les conditions particulières le mentionnent » ;
   - pour chaque élément, la page et l'article, pour que le gestionnaire puisse vérifier.

   Sans l'un de ces six points, un « couvert » n'est pas défendable. Les montants (plafond, franchise) ne sont pas
   indispensables pour dire « couvert », sauf quand ils font office de seuil (voir la question 2).

## B. La liste des informations

4. Pour A et pour B, quelles familles retiens-tu ? Garanties, exclusions, franchises, plafonds, définitions,
   conditions (de garantie, de déclaration, de délai), renvois aux conditions particulières, autre ?

   *Réponse :* Toutes les familles citées, plus trois autres que les textes rendent nécessaires :
   - **Exceptions aux exclusions** (des « sauf » à l'intérieur d'une exclusion). B, Tempête (3.1.2.2) : les objets
     non fixés à l'extérieur sont exclus, à l'exception du mobilier de jardin, couvert jusqu'à 5.000 €. Une exclusion
     peut donc porter elle-même une couverture et un plafond.
   - **Règles d'indexation.** A combine trois bases : l'ABEX 775 pour les limites (§ 8), l'ABEX 654 pour les seuils
     « objet de valeur » (lexique) et l'indice des prix de mai 2018 (249,70) pour la franchise et la RC (5.1, 7.7).
     B indexe ses franchises et ses limites sur un indice de référence (2.6.1.2).
   - **Mode d'évaluation** (valeur à neuf, valeur réelle, vétusté) : A 7.4, avec un tableau ; B 2.12.

   La famille des « renvois aux conditions particulières » est essentielle pour B : presque toutes les garanties
   commencent par « applicables si les conditions particulières mentionnent que la garantie … est accordée ».
   Plusieurs plafonds de B changent aussi selon la formule choisie (formule 1 ou formule 2), indiquée dans les
   conditions particulières (3.1.6.3, 3.1.7.1).

5. Pour chaque famille, quelle est la **plus petite unité utile** : la clause entière, la phrase, la case d'un
   tableau, le montant seul ?

   *Réponse :*
   - Garanties, exclusions, conditions : la puce ou l'alinéa, avec son titre parent. La phrase entière ne suffit pas :
     beaucoup d'exclusions sont des listes à puces sous une seule phrase d'introduction (« Nous ne couvrons pas : »),
     et c'est cette introduction qui donne leur sens aux puces.
   - Plafonds et franchises : le montant, plus son unité, son périmètre (« par sinistre », « par jour »…), sa base
     d'indexation et sa garantie de rattachement. Le montant seul n'est jamais une unité utile : 1.500 EUR dans A est
     tantôt un seuil de définition (« bijoux », « objet de valeur »), tantôt une limite.
   - Tableaux : la ligne entière (libellé et valeur), pas la case seule.
   - Définitions : le terme et son texte complet, avec la portée de la définition (voir la question 6).

6. Une information peut-elle exister sans son contexte ? Par exemple, un plafond n'a de sens qu'avec sa garantie, et
   une exclusion qu'avec ce qu'elle exclut. Quels **liens** doivent survivre à l'extraction ?

   *Réponse :* Non. Les liens qui doivent survivre, d'après les deux textes :
   - montant → garantie → formule, quand le plafond dépend de la formule (B : formule 1, 10.000 € ; formule 2,
     5.000 € pour le multimédia, 3.1.7.1) ;
   - exclusion → garantie visée, et exclusion → exception → plafond de l'exception ;
   - terme → la définition applicable. B redéfinit localement certains termes : « Par dérogation à l'article 1.1 des
     définitions communes, on entend par accident… » (RC immeuble 3.1.10.2, option RC et protection juridique
     4.1.1.2.1). Le même mot a donc deux sens selon la section ;
   - plafond caché dans une définition → garantie concernée. B, lexique 1.9 : les collections sont limitées à
     15.000 € par sinistre ; lexique 1.8.2 : le chômage immobilier est limité à 24 mois ;
   - garantie → condition « si les conditions particulières le mentionnent » ;
   - limite globale → limites particulières. Dans A, le vol a sa propre table par nombre de chambres (2.10 : 17.500 /
     25.000 / 37.500 EUR), distincte de la table du contenu (7.4 : 35.000 / 50.000 / 75.000 EUR). Toutes deux
     dépendent du nombre de chambres inscrit dans les conditions particulières.

## C. Où ça se trouve

7. Pour chaque famille, dans A puis dans B : est-elle en prose, dans un tableau, dans une annexe, ou en renvoi
   (« voir article 12 », « selon le tableau des garanties ») ?

   Éléments : `comptes_a_b.md` (tableaux, renvois).

   *Réponse :*

   | Famille | A (2025) | B (2017) |
   |---|---|---|
   | Garanties | Prose et puces, chapitres 2 à 6 | Prose numérotée (3.1.x.x), puces « n » |
   | Exclusions | Puces sous « Exclusions », générales en 1.4 et 5.10 | Puces numérotées, générales en 2.10 |
   | Plafonds | Petits tableaux « Limites d'indemnisation » + prose (assistance, extensions § 3, frais § 4) | Presque tout en prose, dans le corps de la garantie ou de l'exclusion |
   | Franchise | Prose, 7.7 (258,70 EUR indexés) et 5.1 (RC) | Pas de franchise générale dans les conditions générales ; franchises particulières en prose (3.2.1.3 : 10 %, minimum 1.500 € ; 3.2.2.3 : 1.500 €) ; le reste figure sans doute dans les conditions particulières |
   | Définitions | Lexique en fin de document (§ 12), termes en bleu italique | Lexique en début de document (§ 1), termes en gras, plus des redéfinitions locales |
   | Conditions | Prose : « Obligations de prévention » dans chaque garantie, déclaration en 7.1 | Prose : 2.11 (déclaration), mesures de sécurité par garantie (3.1.6.4) |
   | Conditions particulières | Préambule 1.1, Pack multimédia 6.1, tables par nombre de chambres | En tête de presque chaque garantie, formules 1 et 2, zone inondable |
   | Tableaux | Limites, vol par chambres, contenu par chambres, mode d'évaluation (7.4), barème d'expertise (§ 4) | Très peu de vrais tableaux *[vérification 2]* |

8. Une même information est-elle écrite **deux fois** (prose et tableau) ? Si les deux disent des choses
   différentes, laquelle fait foi ?

   *Réponse :* Oui, dans A. Exemples :
   - Vol chez un réparateur : la prose dit « pendant max. 30 jours », sans montant ; le tableau dit 500 EUR. Les deux
     se complètent : il faut lire les deux.
   - Biens déplacés : 5.000 EUR dans la prose des extensions (§ 3) et dans le tableau vol (2.10). Les deux
     concordent.
   - Contradiction apparente dans la RC vie privée : 5.1 donne 24.763.874,96 EUR (corporels) et 7.131.995,99 EUR
     (matériels) ; 5.9, intitulé « Limites d'indemnisation », donne 250.000,00 EUR. La place de 5.9, juste après 5.8
     « assistance bénévole », laisse penser qu'il ne vise que 5.8. Mais le titre est au même niveau que les autres et
     ne le dit pas.

   Qui fait foi : le contrat lui-même le dit, les conditions particulières priment sur les conditions générales (A,
   9.2 : elles les complètent « et les abrogent dans la mesure où elles leur seraient contraires »). Entre prose et
   tableau, aucun des deux textes ne tranche. Je ne tranche pas automatiquement : quand la prose et le tableau
   divergent, l'élément part en relecture. Le cas 5.1 / 5.9 en est le prototype.

9. Les montants et les pourcentages : sont-ils surtout dans les tableaux, ou aussi dans la prose ?

   Éléments : `comptes_a_b.md` (A : 40 montants dans un tableau, 43 en prose, écrits « EUR » ; B : 22 et 71).

   *Réponse :* Dans les deux, et majoritairement en prose dans B (71 contre 22). Une extraction qui ne lit que les
   tableaux manquerait la moitié des montants de A et les trois quarts de ceux de B. Les montants en prose de A sont
   surtout dans l'assistance (2.13 : 250 EUR, 40 EUR/heure, 120 EUR/jour, 150 EUR/nuit, 300 EUR serrurier), les
   extensions (§ 3) et les frais (§ 4). Pour les pourcentages : barème d'expertise et vétusté dans A ; 40 % du contenu
   pour les objets de valeur et franchise de 10 % dans B.

10. Qu'est-ce qui est **propre à A ou à B** et risque de ne pas se retrouver dans un autre contrat ?

    Éléments : `comptes_a_b.md` (« EUR » dans A ; peu de renvois rattachés dans A ; faux titre racine dans B).

    *Réponse :*
    - **A** : la devise s'écrit « EUR » ; les montants dépendent du nombre de chambres ; il y a trois bases
      d'indexation. Surtout, plusieurs renvois internes sont faux : la RC vie privée renvoie aux points 2.4 et 2.5
      (5.4), « 2.2., 2.3. et 2.4. » (5.10) et « 2.6 » (5.7), alors que ces points visent manifestement 5.x ; le
      lexique renvoie à la « page 8 » pour « Nous ». Un renvoi résolu mécaniquement pointerait donc vers la mauvaise
      clause. Le texte est aussi mal rédigé par endroits : 2.7 commence ses exclusions par « Nous ne couvrons pas sauf
      les dégâts causés : », dont le sens logique est ambigu ; la même garantie renvoie aux mesures de prévention
      « reprises ci-dessous » alors qu'elles sont au-dessus.
    - **B** : la devise s'écrit « € » ; deux formules (1 et 2) modulent les plafonds ; il y a une distinction zone
      inondable / hors zone (hors zone 250.000 €, en zone 20.000 € avec une franchise de 1.500 €) ; on trouve des
      redéfinitions locales (« Par dérogation à l'article 1.x ») ; les puces « n » sont collées au texte à
      l'extraction *[vérification 1]*.
    - Commun aux deux, donc probablement général : des exclusions avec exceptions, des plafonds dans les
      définitions, et une couverture qui dépend des conditions particulières.

## D. Ce qui coûte cher

11. Parmi tes « couverts à tort » passés, combien viennent d'une information **mal lue ou manquante** ? Combien
    d'un mauvais raisonnement sur une information bien lue ? Seuls les premiers concernent l'extraction.

    Éléments : `couverts_a_tort_causes.md` (27 cas : aucun texte mal lu ; R 20, V 5, E1 1, E2 1 ; en cause, la
    structure : type des clauses, définitions, renvois).

    *Réponse :* D'après `couverts_a_tort_causes.md`, aucun des 27 cas ne vient d'un texte mal lu. La lecture
    caractère par caractère n'est donc pas, jusqu'ici, la cause des erreurs. En revanche, la structure est en cause :
    type de la clause, définitions, renvois. Ce sont précisément les liens de la question 6. Conclusion : le travail
    de l'étape 2 porte sur la structure (rattachements, types, portée des définitions), pas sur la reconnaissance du
    texte.

12. Quelle erreur d'extraction produirait un « couvert à tort » ? Une exclusion manquée, une condition perdue, un
    plafond lu trop haut, une case rattachée à la mauvaise garantie ?

    Éléments : `couverts_a_tort_causes.md` (« Ce qui touche quand même l'extraction »).

    *Réponse :* Par ordre de gravité, avec un exemple réel pour chaque cas :
    1. Exclusion manquée ou mal typée. Une puce d'exclusion lue comme une garantie, ou le « sauf » de A 2.7 lu dans le
       mauvais sens.
    2. Exclusion générale non rattachée. A 1.4 et B 2.10 s'appliquent à toutes les garanties, mais se trouvent loin
       d'elles dans le texte.
    3. Condition perdue. Le « si les conditions particulières mentionnent… » de B, la plainte obligatoire (B
       3.1.6.1), les mesures de sécurité (B 3.1.6.4), le délai de quinze jours (B 3.1.7.4).
    4. Définition mal choisie. Utiliser la définition commune d'« accident » ou d'« assuré » là où B la redéfinit.
    5. Renvoi résolu vers la mauvaise clause (les faux renvois de A, question 10).
    6. Plafond lu trop haut. 24,7 millions au lieu de 250.000 EUR (A 5.1 / 5.9) ; montant de B (3.1.7.1) mal recollé
       à sa puce *[vérification 1]* ; table du contenu (75.000) utilisée à la place de la table du vol (37.500) dans
       A.

13. Et à l'inverse, quelles erreurs ne coûtent presque rien : un titre mal classé, un saut de ligne, l'ordre de deux
    paragraphes ?

    *Réponse :* Les erreurs de mise en forme qui ne changent ni le type ni le rattachement : césures, sauts de ligne,
    espaces, en-têtes et pieds de page (nom du produit et numéro de page), ordre de deux puces dans une même liste,
    sections hors sinistre (données personnelles, résiliation, prime). Attention : un titre mal classé n'est bénin
    que s'il ne déplace pas des puces sous une autre garantie. Si « Exclusions » est rattaché au mauvais parent, on
    retombe dans le cas 2 de la question 12.

## E. Le seuil

14. Pour les familles coûteuses, quel seuil acceptes-tu ? Zéro erreur, ou un taux, avec relecture humaine de tout le
    reste ?

    *Réponse :* Zéro erreur silencieuse sur les exclusions, les conditions, les renvois aux conditions particulières
    et les plafonds qui font office de seuil. Cela ne veut pas dire zéro erreur : un élément douteux est permis, à
    condition qu'il soit signalé et envoyé en relecture, jamais affirmé. Pour les familles peu coûteuses (montants
    d'assistance, frais), un taux d'erreur mesuré sur un échantillon relu suffit.

15. Quelle part de **relecture** acceptes-tu ? Une extraction qui envoie 30 % des éléments à l'expert est sûre, mais
    elle est chère en temps. Où places-tu la limite ?

    *Réponse :* Pas de chiffre avant la mesure. Je mesure d'abord la part de relecture par famille sur A et B, puis
    je fixe la limite. Une piste : une relecture concentrée sur les familles coûteuses est acceptable même si elle est
    élevée, parce qu'elle porte sur peu d'éléments. Sur A, les exclusions et conditions représentent quelques
    dizaines de puces. Une relecture élevée sur les montants d'assistance, en revanche, serait du temps perdu.

16. Comment saurais-tu, **sans vérité**, qu'un élément est douteux et doit partir en relecture ? Ce sont les futurs
    contrôles de l'étape 8.

    *Réponse :* Signaux observables sans vérité, tous tirés de cas réels de A et B :
    - divergence prose / tableau sur un même objet (A 5.1 / 5.9) ;
    - renvoi qui ne se résout pas, ou qui pointe hors de la section attendue (A 5.4 → « 2.4 ») ;
    - montant mal formé : caractère de contrôle collé au montant, glyphe de police à la place du symbole « € »
      *[vérification 1]*, montant sans unité ou sans périmètre ;
    - négation ambiguë : « sauf » à l'intérieur d'une exclusion, double négation (A 2.7) ;
    - terme défini sans définition rattachée, ou défini deux fois (« Par dérogation » dans B) ;
    - garantie sans exclusions générales rattachées ;
    - comptages qui ne bouclent pas : nombre de montants dans le texte brut et nombre de montants extraits (on
      s'appuiera sur les comptes de `comptes_a_b.md`) ;
    - désaccord entre deux méthodes d'extraction indépendantes, sur le type ou le rattachement d'un élément.

## F. Ce que tu ne fais pas

17. Qu'est-ce que tu laisses volontairement de côté pour cette étape : schémas, pages scannées, conditions
    particulières, éditions successives ?

    *Réponse :*
    - Conditions particulières : on n'en a pas pour A ni pour B. On ne les extrait donc pas, mais on marque chaque
      élément qui en dépend (« conditionné aux conditions particulières »). Sans cette marque, un « couvert » sur B
      n'est jamais défendable.
    - Éditions successives : on les laisse de côté. A (2025) et B (2017) sont traités chacun comme une version unique.
    - Schémas et pages scannées : on les laisse de côté. Le texte des deux PDF s'extrait entièrement ; les seuls
      visuels sont des éléments décoratifs (couverture de B, carte des étendues territoriales de B p. 5). Attention
      toutefois : la carte p. 5 de B porte une information de couverture (Luxembourg ou monde entier selon la
      garantie). Elle est sous forme de liste à côté d'une image, et lisible en texte.
    - Sections hors sinistre (données personnelles, résiliation, prime, protection des données) : on les laisse de
      côté.
    - Options de B sans rapport avec l'habitation (voyage, protection en ligne) : on les laisse de côté pour cette
      étape.

## Vérification des constats (Claude, 9 déc. 2026)

Chaque constat des parties B, C et D a été recherché dans le texte des deux PDF extrait par PyMuPDF 2.2 (page,
numéro de section, montant). Aucun appel payant.

**Conformes** (trouvés à l'endroit indiqué) :
- A : 2.14 (seuil de 250 EUR) ; 5.1 (deux limites, franchise 258,70 EUR, indice 249,70) ; 5.9 (250.000,00 EUR,
  juste après 5.8) ; renvois de 5.4 (« point 2.4 », « point 2.5 »), 5.7 (« point 2.6 »), 5.10 (« 2.2., 2.3. et
  2.4. », « point 2.4 ») ; lexique (« page 8 », seuils de 1.500 EUR avec ABEX 654) ; 2.7 (« sauf les dégâts
  causés », prévention « ci-dessous » écrite au-dessus) ; 2.10 (vol chez un réparateur : prose 30 jours et tableau
  500 EUR ; table par chambres 17 500 / 25 000 / 37 500) ; chapitre 3 (biens déplacés 5.000 EUR) ; 2.13 (250, 40,
  120, 150, 300 EUR) ; 7.4 (table par chambres 35 000 / 50 000 / 75 000) ; 7.7 (franchise) ; chapitre 8 (ABEX 775) ;
  9.2 (les conditions particulières abrogent les conditions générales contraires) ; 1.1 Préambule, 1.4 et 5.10
  exclusions générales, 7.1 obligations, chapitre 4 (barème), chapitre 12 (lexique en fin de document).
- B : 3.1.7.2.13 (60 €) ; 3.1.2.2 (mobilier de jardin, 5.000 €) ; 2.6.1.2 (indice) ; 2.10 Exclusions ; 2.11
  Obligations en cas de sinistre ; 2.12 Estimation des dommages ; formules 1 et 2 en 3.1.6.1, 3.1.6.3, 3.1.7.1 ;
  multimédia 10.000 € / 5.000 € (3.1.7.1) ; 40 % du contenu (3.1.6.3) ; redéfinitions « Par dérogation » (3.1.10.2,
  4.1.1.2.1) ; lexique 1.9 (15.000 €) et 1.8.2 (24 mois) ; 3.2.1.3 (10 %, minimum 1.500 €) ; zone inondable
  (3.2.2.2 hors zone 250.000 €, 3.2.2.3 en zone 20.000 € et franchise 1.500 €) ; plainte (3.1.6.1) ; 3.1.6.4
  Mesures de sécurité ; 3.1.7.4 (délai écrit « quinze jours ») ; lexique en début de document (1.1).

**Précisés :**
1. **Puces de B.** Le texte d'origine disait : « "1 0.000 €" contient un caractère invisible » et « "nportes" ». Dans
   le texte rendu par PyMuPDF, le montant est intact (« 10.000 € ») et « nportes » n'apparaît pas. Ce qui est réel :
   la puce de B est la lettre « n » d'une police de symboles, suivie d'un caractère de contrôle (U+0007), placés
   juste avant le texte ou le montant (549 lignes contiennent ce caractère) ; une extraction qui retire le caractère
   de contrôle colle la puce au mot ou au nombre. Par ailleurs, dans un tableau de B (p. 91), le symbole « € »
   ressort comme la lettre « r » : un autre cas de montant mal formé.
2. **Tableaux de B.** `find_tables()` trouve 18 cadres sur 13 pages, mais 3 sont le sommaire et 7 sont des listes
   d'exclusions posées dans un cadre à deux colonnes (numéro, texte). Il reste environ 6 vrais tableaux (vétusté p. 18,
   résiliation p. 30-31, barème p. 49, montants de la protection juridique p. 91). « Très peu » est juste ; ces faux
   tableaux sont un piège pour l'aiguillage des régions (étape 6).

**Non vérifiés** : les mises en forme (termes en bleu italique dans A, en gras dans B) et le contenu de la carte
p. 5 de B (3 de ses 25 lignes de texte nomment un territoire).

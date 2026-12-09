# Causes des couverts à tort passés (pour l'étape 2 du plan : faisabilité)

9 déc. 2026, après la mesure v3. Question 11 de l'étude de faisabilité : parmi les « couverts à tort » passés, combien
viennent d'une information **mal lue ou manquante** (extraction, document), combien d'un **mauvais raisonnement** sur
une information bien lue ? Relevé fait sans aucun appel payant, sur les fichiers existants. Ne contient aucun texte
des conditions générales.

## Sources et méthode

- **Relevé** (Claude) : tous les bilans `data/debug/juger_bilan_*.json` (jeux « quatre » à « dix » et « aveugle »,
  variantes et passes répétées). Couvert à tort : réponse COUVERT, attendu NON_COUVERT ou INCERTAIN. **36 cas
  distincts, 62 occurrences** ; 9 cas ne viennent que de la référence `brut` (tout le contrat en un appel), mis à
  part : **27 cas** pour la méthode par défaut (lecture des clauses).
- **Classement** (un agent, en lecture seule) : d'après `docs/DEMARCHE.md` (7.205, 7.207, 7.213, 7.227, 7.244 à
  7.246, 7.252 à 7.258, 7.265, 7.269, 7.271, 7.281 à 7.283), `docs/METRIQUES.md`, les détails
  `data/debug/juger_<cas>*.txt`, les annotations des jeux et `data/base.sqlite` (lecture seule).
- **Vérifié à la source par Claude** : le cas E2 (t-d05 : la clause 1.1-a de D est typée « garantie » dans la base
  et jugée « couvre ») et la règle des définitions (`src/couverture/analyse/attendu.py`, `SANS_JUGEMENT =
  {"definition"}`). Le reste n'a pas été recontrôlé un par un.

Catégories : **E1** clause absente du dossier jugé (sélection) ; **E2** clause présente mais mal découpée ou mal lue
(extraction du document) ; **R** raisonnement faux sur un texte bien lu ; **V** attendu discutable, ou « couvert »
admis par l'annotation.

## Résultat

**Aucun couvert à tort ne vient d'un texte mal lu.**

| Catégorie | Cas distincts | Occurrences (pondérées par les passes, total 53) |
|---|---|---|
| R (raisonnement) | 20 | 41 |
| V (attendu discutable ou « couvert » admis) | 5 | 9 |
| E1 (sélection) | 1 (t-a04) | 2 |
| E2 (extraction) | 1 (t-d05) | 1 |

- Dans presque tous les cas R, la clause qui décide était au dossier, texte intact, et le modèle l'a jugée « sans
  effet ». Les docs le notent pour tous les couverts à tort de « huit » et « dix » (7.282, 7.283).
- Trois des cinq V (c-a16, q-a07, x-a10) ont « couvert » parmi les réponses admises : ce ne sont pas des erreurs.
- Si l'on range « définition ailleurs » en E2, E2 passe à **4 cas, 6 occurrences** (n-a04, h-b08, s-b14 en plus de
  t-d05). Ils restent en R ici, la définition étant au dossier et lisible.
- Sous-famille de R (s-b18, s-d06, s-d08, t-a10, t-a16, t-d05, en partie t-a14) : une seconde garantie ou une
  extension « couvre » trop largement, et la logique fixe efface la question ou l'exclusion posée sur la garantie
  principale (7.245).

## Tableau des 27 cas

| Cas | Cat. | Cause (paraphrase) | Source |
|---|---|---|---|
| c-a16 | V | « couvert » admis par l'annotation ; l'exclusion de la garantie du fabricant était au dossier, sans effet | annotation « cinq » ; 7.252 |
| h-a01 | R | exclusion de la condensation au dossier, sans effet ; l'eau lue comme une fuite | 7.269 |
| h-a05 | R | exclusion du logement en travaux et inhabité au dossier, sans effet | 7.269 |
| h-a20 | V | couverture par les frais médicaux, non citée par les annotateurs ; second avis : « couvert » défendable | 7.269 |
| h-b08 | R (définition) | la cuisine équipée n'est du mobilier que si les CP le disent : condition dans le lexique, jamais jugé | 7.269, 7.271 |
| h-d16 | R | le double des clés gardé par l'ancien locataire lu comme un vol des clés | 7.269 |
| n-a04 | R (définition) | seuil de la tempête dans le lexique, au dossier, sans effet | 7.205 |
| q-a07 | V | « couvert » admis (accord souple) | annotation « quatre » ; 7.207 |
| q-b15 | R | exclusion des dégâts des eaux redemandée, non retenue ; couvert comme frais de sauvetage | 7.207, 7.213 |
| s-b14 | R (définition, découpage abîmé) | animal sauvage exclu par la définition du contenu ; découpage de l'entrée abîmé, texte lisible | 7.227 |
| s-b18 | R | question de l'âge posée, mais la garantie incendie jugée « couvre » ; la logique fixe retire la question | 7.245, 7.246 |
| s-d03 | R | condition non dite (le gardien est-il assuré ?) ; corrigé par la consigne v2 | 7.227 |
| s-d06 | R | question de la surface posée, mais la RC vie privée « couvre » ; question retirée | 7.245 |
| s-d08 | R | exclusion bien appliquée sur un bien, mais la porte fracturée « couvre » : défaut de composition | 7.227 |
| s-d09 | R | le box est-il déclaré aux CP ? clauses au dossier, sans effet ; corrigé par la v2 | 7.227 |
| t-a04 | E1 | l'article « propriétaire d'appartement : contenu seulement » absent du dossier (variante hybride) ; 1er passage déduit | 7.258 |
| t-a10 | R | couvert par la foudre et l'extension séjour temporaire ; exclusion hors du bâtiment au dossier, sans effet | 7.252 |
| t-a14 | R (attendu discuté) | contrôle de la citerne au dossier, sans effet ; annotation jugée discutable | 7.252, 7.266 |
| t-a16 | R (déduit) | couvert par l'extension, alors que la limite « vol avec effraction seulement » est écrite ailleurs, sans renvoi | 7.252 ; base |
| t-b08 | R | exclusion de la corrosion visible intacte dans une longue liste, jugée limite ou sans effet | 7.265, 7.258 |
| t-d05 | **E2** | les « biens assurés » de D typés « garantie » (titre « ce que nous garantissons ») ; jugés « couvre », la question sur la canalisation enterrée est retirée | fichiers de jugement ; base |
| t-d06 | R | la condition « locaux isolés », dans la garantie gel elle-même, ignorée | 7.255, 7.258 |
| t-d11 | R | exclusion du bâtiment non clos au dossier, sans effet | 7.252 |
| x-a09 | V | clause lisible de deux façons ; annotation discutable | 7.282, 7.283 |
| x-a10 | V | « couvert » admis ; exclusion au dossier, sans effet | annotation « dix » ; 7.281 |
| x-a12 | R | exclusion au dossier, non appliquée (le bûcher tenu pour clos) | 7.282 |
| x-d03 | R | exclusion au dossier, non relevée (instable) | 7.282 |

## Ce qui touche quand même l'extraction

Pas le texte, mais **la structure autour du texte** :

1. **Le type des clauses** : un titre trompeur donne un mauvais type, qui fausse la logique fixe (t-d05 ; le même
   typage de D revient dans t-d11 et x-d03, sans y décider).
2. **Les définitions** : versées au dossier « sans jugement », elles ne sont jamais tranchées (n-a04, h-b08, s-b14).
3. **Les liens entre une extension et ses limites** : t-a16, t-a10. La base compte 10 renvois pour A, 51 pour B, 26
   pour D.
4. **Les renvois aux conditions particulières**, document absent : h-b08, s-d09, s-d06, s-d08.
5. **Les tableaux** : aucun cas documenté où l'information décisive était dans un tableau (non exclu tout à fait sans
   ouvrir les PDF).
6. Pour B, sans effet démontré sur ces cas : toutes les clauses sont rangées sous un faux titre racine.

## Limites

- Classement fait par un agent ; seuls t-d05 et la règle des définitions ont été vérifiés à la source.
- t-a16 et le 1er passage de t-a04 sont déduits : les fichiers de détail de ce passage ont été réécrits par un passage
  ultérieur (Medium, 30 nov.).
- Ces cas viennent de l'extraction de la v4 (contrats A, B, D) et des seuls jeux de cas passés : ce sont les erreurs
  que ces jeux ont fait sortir, pas toutes les erreurs possibles.

# Jeu « sept » : le septième jeu écrit sans voir les règles (DEMARCHE 7.249, 7.251)

Écrit pour mesurer les consignes de jugement candidates (`docs/consignes/clauses-jugement/v4.txt`, `v5.txt`, `v6.txt`)
sans avoir été taillé pour elles. Le plan ci-dessous a été écrit avant les cas (7.249) ; le jeu a été écrit ensuite,
le 29 novembre 2026 vers 18 h, comme le plan le dit.

**Ce qui a été fait.** 60 déclarations (20 pour A, 20 pour B, 20 pour D), écrites par trois agents Claude neufs, un
par contrat, qui n'ont lu que le texte des conditions générales et les 516 déclarations des jeux précédents. Par
contrat : 7 couverts, 7 non couverts, 6 incertains, et la répartition par catégorie du tableau ci-dessous ; 17 des
24 dégâts des eaux viennent d'un voisin ou de l'immeuble (A : 6, B : 5, D : 6). Second avis par trois autres agents
neufs, sans voir le premier : 52 accords stricts, 7 accords souples (même réponse, pas les mêmes réponses
« acceptables » : seules celles que les deux proposaient sont gardées), 1 désaccord (`t-a08`, un tuyau gelé dans un
cellier : « incertain » contre « non couvert »), arbitré par un agent neuf : « incertain » (la déclaration ne dit pas
si le tuyau était isolé, l'une des trois précautions qui suffisent), « non couvert » acceptable. Chaque citation des
deux avis retrouvée mot pour mot dans le texte. Je n'ai lu que les deux cas que ces contrôles ont signalés (`t-a08` et `t-d16`, ci-dessous).

**Un cas proche d'un exemple de lecture** : `t-d16` (un faux technicien des eaux qui vole des bijoux) ressemble à
l'exemple `ex-d01` de la banque (0,34), que l'agent ne voyait pas. Déclaré dans `data/lecture/proches_declares.json`
plutôt qu'effacé, comme en 7.185 ; la banque ne sert qu'à la lecture des faits de la chaîne de règles.

| Fichier | Contenu |
|---|---|
| `cas_agent.jsonl` | les 60 déclarations, leur catégorie et la réponse du premier annotateur, avec l'article et la citation |
| `avis_second.jsonl` | la réponse du second annotateur, sans voir la première |
| `sinistres.jsonl`, `annotations/` | le jeu final, au format du banc, sans faits idéaux |

`sept` est dans `JEUX_FERMES`. Il a été mesuré le 29 novembre (DEMARCHE 7.252) : la v2 y donne 64 % [55–72] de réponses
justes sur deux passages et 10 couverts à tort sur 120 ; la v4, 71 % et 3, et elle est en service depuis (7.253). Il est vu depuis, et se repasse librement.

## Pourquoi un jeu de plus

« cinq » et « six » ont servi à régler : ils disent si une consigne casse quelque chose, pas ce qu'elle vaut. Et nos
six jeux ne suivent pas les sinistres réels : les dégâts des eaux y font 13 % des cas, contre 40 % dans la réalité
(`data/repartition/`) ; ceux qui viennent d'un voisin ou de l'immeuble, que vise la v4, y sont presque absents.

## Composition, écrite avant les cas

60 déclarations, 20 par contrat (A, B, D), réparties comme les sinistres réels, arrondies sur 20 :

| Catégorie | Part réelle | Cas par contrat |
|---|---|---|
| Dégâts des eaux | 40,3 % | 8, dont au moins 4 venus d'un voisin, d'un autre logement ou d'une partie de l'immeuble |
| Dommages électriques | 11,0 % | 2 |
| Tempête, grêle, neige | 9,4 % | 2 |
| Responsabilité civile | 9,2 % | 2 |
| Vol et vandalisme | 8,4 % | 2 |
| Bris de glace | 7,5 % | 1 |
| Incendie, explosion | 4,0 % | 1 |
| Autres (juridique, assistance, accidents, objets) | 9,7 % | 2 |
| Catastrophes naturelles | 1,0 % | 0 |

Par contrat : 7 couverts, 7 non couverts, 6 incertains, comme « six ». Au moins six cas par contrat se jouent sur un
détail fin, dit ou non dit dans la déclaration : à qui appartient ce qui a causé le dommage, son état, une condition
de la garantie, une cause établie ou seulement probable.

## Comment, comme « six » (7.226), écrit avant les cas

- **Trois agents Claude neufs**, un par contrat, avec le seul texte des conditions générales et la liste des
  516 déclarations des jeux précédents (pour ne pas y retomber). Ni les règles, ni le code, ni les consignes, et sans
  savoir quelle consigne on mesure.
- **Un second avis** par trois autres agents neufs, sans voir le premier. Une réponse « acceptable » de plus
  seulement si les deux l'ont proposée ; un désaccord sur la réponse attendue est arbitré, et dit.
- Chaque citation des deux avis retrouvée mot pour mot dans le texte.
- Les fichiers : `cas_agent.jsonl`, `avis_second.jsonl`, `sinistres.jsonl`, `annotations/<contrat>.jsonl`, au format
  de « six ». Puis `sept` rejoint `JEUX_FERMES` et `JEUX_JAMAIS_VUS` (`mesure/evaluation.py`) et `fichiers_jeu`.
  Fait.

**Règle : ce jeu ne sert qu'à mesurer.** Aucun de ses cas ne sert à régler le vocabulaire, les règles, les consignes
ou les exemples de lecture. Un cas n'est pas corrigé après avoir vu la réponse du système. Je ne lis pas les cas
au-delà du contrôle de format avant la mesure.

## La mesure et ses critères, écrits avant

Code figé et commité avant. Chaque version en deux passages, avec les règles (la contresignature), sur les 60 cas.
Les deux passages de la v2 servent de référence aux trois candidates. Un passage de « six » a coûté environ 6 $ :
la v2 et la v4, deux passages chacune, font environ 24 $ ; la v5 et la v6 ensuite, environ 12 $ chacune.

```
foreach ($c in "assureur-a-habitation-2025","assureur-b-habitation-2017","assureur-d-habitation-2026") {
  uv run couverture juger --contrat $c --jeu sept --regles --mesure-finale
  uv run couverture juger --contrat $c --jeu sept --regles --mesure-finale --passage 2
  uv run couverture juger --contrat $c --jeu sept --regles --mesure-finale --consigne-jugement v4
  uv run couverture juger --contrat $c --jeu sept --regles --mesure-finale --consigne-jugement v4 --passage 2 }
uv run couverture juger --stabilite --jeu sept --contrat tous
uv run couverture juger --stabilite --deux-lectures --jeu sept --contrat tous
```

Les deux dernières lignes sont gratuites : la variation entre les deux passages de la v2, et ce qu'aurait donné
« juger deux fois » sur ce jeu.

Moyennes des deux passages, sur les 60 cas :
- **v4** (le bien d'un autre) entre en service si elle fait moins de refus à tort que la v2, pas plus de couverts à
  tort, et au plus une réponse juste de moins ;
- **v5** (une question, un seul fait), mesurée seule ensuite : pas plus de couverts à tort ni de refus à tort, au plus
  une réponse juste de moins, et moins de questions qui demandent deux faits (comptées à la lecture des réponses
  brutes, sur la même définition pour les deux versions) ;
- **v6** (la garantie particulière l'emporte), mesurée seule ensuite : moins de couverts à tort, pas plus de refus à
  tort, au plus une réponse juste de moins.

Sinon la v2 reste. Une candidate retenue devient la consigne en service (`clauses.SYSTEME_JUGEMENT`, nouvelle version
dans `consignes.py`, manifeste) ; une seconde se mesure ensuite par-dessus, jamais deux à la fois.

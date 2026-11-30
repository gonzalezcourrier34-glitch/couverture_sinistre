# Jeu « huit » : confirmer la consigne v4 (DEMARCHE 7.256)

Écrit le 30 novembre 2026 vers 0 h 30, exactement comme « sept » (`data/sept/LISEZMOI.md`), pour une seule question :
le gain de la consigne de jugement v4 sur les couverts à tort, vu sur « sept » (7.252, 7.253) puis mis en doute par la
v7 (7.255), est-il réel ? « sept » ne peut pas y répondre : la v4 a été choisie dessus.

**Ce qui a été fait.** 60 déclarations (20 pour A, B et D), réparties comme les sinistres réels (8 dégâts des eaux sur
20 par contrat, dont 18 sur 24 venus d'un voisin ou de l'immeuble), écrites par trois agents Claude neufs qui n'ont lu
que le texte des conditions générales et les 576 déclarations des jeux précédents. Second avis par trois autres agents
neufs, sans voir le premier : 50 accords stricts, 7 souples, 3 désaccords, tous chez A (`h-a05`, `h-a17`, `h-a18`),
arbitrés par un agent neuf : « incertain », « couvert », « incertain », l'autre réponse admise à chaque fois. A compte
donc 8 couverts, 7 non couverts et 5 incertains ; B et D 7, 7 et 6. Toutes les citations des deux avis retrouvées mot
pour mot. Je n'ai lu aucun cas au-delà de ces contrôles. Aucun cas ne ressemble à un exemple de la banque de lecture.

| Fichier | Contenu |
|---|---|
| `cas_agent.jsonl` | les 60 déclarations, leur catégorie et la réponse du premier annotateur |
| `avis_second.jsonl` | la réponse du second annotateur, sans voir la première |
| `sinistres.jsonl`, `annotations/` | le jeu final, au format du banc |

**Ce jeu a été passé le 30 nov. 2026, sur la branche `hybride`, pour une autre mesure que celle prévue ci-dessous :**
la cascade Mistral Medium puis Large, avec les règles corrigées, un passage chacun (DEMARCHE 7.267, 7.268). Il est
donc vu, et sorti de `JEUX_JAMAIS_VUS`. La confirmation v4 contre v2 décrite plus bas demandera un jeu neuf.

`huit` est dans `JEUX_FERMES`.

## La mesure et son critère, écrits avant

Code figé et commité avant. La v4 (en service) et la v2 (`--consigne-jugement v2`), **trois passages chacune**, avec
les règles, sur les 60 cas. Environ 6 $ par passage, donc environ 36 $, et cinq à six heures.

```
foreach ($c in "assureur-a-habitation-2025","assureur-b-habitation-2017","assureur-d-habitation-2026") {
  uv run couverture juger --contrat $c --jeu huit --regles --mesure-finale
  uv run couverture juger --contrat $c --jeu huit --regles --mesure-finale --passage 2
  uv run couverture juger --contrat $c --jeu huit --regles --mesure-finale --passage 3
  uv run couverture juger --contrat $c --jeu huit --regles --mesure-finale --consigne-jugement v2
  uv run couverture juger --contrat $c --jeu huit --regles --mesure-finale --consigne-jugement v2 --passage 2
  uv run couverture juger --contrat $c --jeu huit --regles --mesure-finale --consigne-jugement v2 --passage 3 }
uv run couverture juger --stabilite --jeu huit --contrat tous
uv run couverture juger --stabilite --deux-lectures --jeu huit --contrat tous
```

Le critère suit l'ordre du projet, les couverts à tort d'abord, sur les 180 analyses de chaque version :
- **gain confirmé** si la v4 fait moins de couverts à tort que la v2 au total, et si, parmi les cas où leur nombre de
  couverts à tort diffère, plus de cas sont en faveur de la v4 que de la v2 ;
- **v4 gardée, gain non confirmé** si elle en fait autant que la v2, ou moins sans que les cas suivent ;
- **retour à la v2** si la v4 en fait plus.
Les refus à tort et les réponses justes sont rapportés, et ne départagent qu'à couverts à tort égaux, dans cet ordre.

# Archive des règles de lecture

Chaque règle de lecture du projet (aiguillage, contrôles) est versionnée dans le code
(`src/couverture/document/regles/__init__.py`, décision 36 de `bdd/SCHEMA.md`), et chaque version
garde ici **son code**, dans `<règle>/<version>/<module>.py.txt` : le module de la règle et les
modules de code partagé qu'il déclare dans `FICHIERS`.

- Les fichiers sont écrits par `couverture versions --manifeste` et ne sont **jamais réécrits**.
- L'extension `.txt` empêche de les importer ou de les prendre pour du code en service.
- Un test (donc la CI) échoue si le code d'une version en service ne correspond plus à son archive :
  on ne modifie pas une version, on en crée une nouvelle.
- Une lecture cite ses règles avec leur version dans `lecture.methode` (« aiguillage v2 ») ; cette
  archive permet de relire le code exact qui l'a produite.

Aucune règle pour l'instant : l'aiguillage viendra à l'étape 6 du plan, les contrôles à l'étape 8.

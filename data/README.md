# data/ : ce que contient chaque dossier, et à quelle version il sert

Le site v4 est arrêté depuis le 5 déc. 2026 (archive : étiquette Git `v4-archive`) ; son code et ses données propres
(`v4/`) ont été retirés de la branche `refonte` le 23 déc. 2026 (étiquette `v4-finale`). Ce fichier classe les données en trois : **partagé** (sert à la v4 et servira à la refonte),
**refonte**, **v4 seulement**. Le rangement a été fait en cinq étapes le 5 déc. 2026 (`git mv`, aucune
suppression, un commit par étape) ; « reste (plus tard) » marque ce qui n'a pas encore bougé.

| Emplacement | Contenu | Classe | Suivi par Git | Destination |
|---|---|---|---|---|
| `contrats/` | `SOURCES.md`, `catalogue.json`, le contrat fictif (`fictif_habitat_serein.md`), `noms.exemple.json` ; les PDF des CG et les vrais noms (`*.prive.*`) ne sont pas versionnés | partagé | en partie | reste |
| `jeux_cas/mise_au_point/` | Jeu « mise au point » : les cas qui ont servi à écrire consignes et règles (A, et le contrat fictif) | partagé (jeu de cas) | oui | fait (étape 1) |
| `jeux_cas/golden/` | Le banc d'essai figé : cas étiquetés, seuils, version (les faits idéaux étaient dans `regles/cas/golden/`, retiré avec la v4 : étiquette `v4-finale`) | partagé (jeu de cas) | oui | fait (étape 1) |
| `jeux_cas/golden/partage.json` | Partage du golden set en apprentissage / test (la partie test ne sert jamais à corriger) | partagé (jeu de cas) | oui | fait (étape 1) |
| `jeux_cas/validation/`, `jeux_cas/redaction/` | Cas écrits après coup ; cas des garanties dont les règles sont rédigées par le modèle | partagé (jeu de cas) | oui | fait (étape 1) |
| `jeux_cas/` : `ferme/`, `aveugle/`, `quatre/`, `cinq/`, `six/`, `sept/`, `huit/`, `neuf/`, `dix/` | Jeux écrits à l'aveugle, chacun mesuré une fois puis vu (voir le `LISEZMOI.md` de chacun) | partagé (jeu de cas) | oui | fait (étape 1) |
| `jeux_cas/repartition/` | Répartition des vrais sinistres par catégorie, qui a servi à écrire `sept` et `dix` | partagé (jeu de cas) | oui | fait (étape 1) |
| `lecture/*.prive.*` | Vérités annotées par Stéphane pour la refonte (première passe, structure), critères, pages d'annotation | refonte | non (privé) | reste |
| `essais/` | Sorties des essais de la refonte (blocs lus, images de pages) ; les scripts sont dans `essais/` à la racine | refonte | non (privé) | reste |
| `v4/` | Rapports des bancs, profils de lecture, exemples, LegalBench, déclarations libres | v4 | — | retiré le 23 déc. 2026 (étiquette `v4-finale`) |
| `base.sqlite` | Base SQLite de la v4 | v4 | non | sortie du dépôt par Stéphane le 23 déc. 2026 (sauvegardes) |
| `debug/` | Échanges avec le modèle, gardés pour le débogage | v4 | non | reste (plus tard) |

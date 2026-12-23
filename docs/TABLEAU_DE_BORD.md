# Tableau de bord

Généré par `couverture tableau` le 2026-12-23 11:18, code `1b688a8 + modifications`. **Ne pas modifier à la main** : régénérer.

## Tests et couverture

Relevé du 2026-12-23T11:18, code `1b688a8 + modifications`.

| Réussis | Échoués | Sautés | Durée | Couverture des lignes |
|---|---|---|---|---|
| 1265 | 0 | 0 | 9 min 55 s | 93.3 % |

Couverture par paquet : `anonymisation` 84.4 %, `cli` 68.8 %, `config` 82.8 %, `document` 99.3 %, `migrations` 100.0 %, `pg` 99.4 %, `schema_base` 98.1 %, `tableau` 92.3 %.

## Garde-fous

| Garde-fou | État | Détail |
|---|---|---|
| Versions des règles de lecture | ok |  |
| Architecture (imports) | ok |  |
| Base PostgreSQL conforme à ses migrations | ok | migrations jusqu'à 014, aucune en attente |

## Coût Mistral

- **Console Mistral** : aucun relevé noté dans `docs/couts_mistral.md`.

## Erreurs connues

Dans `docs/ERREURS_CONNUES.md`, par rubrique :

| Rubrique | Ouvertes | dont haute | dont moyenne | dont basse | Corrigées |
|---|---|---|---|---|---|
| Refonte | 31 | 1 | 2 | 28 | 18 |
| Mesure | 3 | 2 | 1 | 0 | 0 |
| v4 | 8 | 5 | 1 | 2 | 0 |

## Vérifications indépendantes

Dans `docs/VERIFICATIONS.md` : 15 close(s), 0 en cours, 0 ouverte(s). Résultats importants sans vérification : **2 à vérifier**, 1 exempté(s).

- `docs/ARCHITECTURE.md` et son garde-fou `tests/test_architecture.py` (couches, cinq interdits, six exceptions de la v4)
- Mesures de `docs/METRIQUES.md` antérieures au 10 déc. (sauf la mesure v3, n° 1)

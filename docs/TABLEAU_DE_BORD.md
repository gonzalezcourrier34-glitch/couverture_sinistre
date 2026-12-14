# Tableau de bord

Généré par `couverture tableau` le 2026-12-14 14:32, code `cbf1756 + modifications`. **Ne pas modifier à la main** : régénérer.

## Tests et couverture

Relevé du 2026-12-14T14:05, code `cbf1756 + modifications`.

| Réussis | Échoués | Sautés | Durée | Couverture des lignes |
|---|---|---|---|---|
| 1302 | 0 | 0 | 8 min 36 s | 87.8 % |

Couverture par paquet : `analyse` 95.8 %, `api` 91.9 %, `cli` 54.5 %, `config` 100.0 %, `consignes` 68.4 %, `contrat` 91.1 %, `document` 99.3 %, `llm` 86.0 %, `mesure` 91.9 %, `migrations` 100.0 %, `models` 100.0 %, `pg` 100.0 %, `progression` 51.0 %, `redaction` 91.8 %, `schema_base` 98.6 %, `tableau` 93.1 %, `texte` 100.0 %.

## Garde-fous

| Garde-fou | État | Détail |
|---|---|---|
| Versions des consignes | ok |  |
| Versions des règles de lecture | ok |  |
| Architecture (imports) | ok |  |
| Base PostgreSQL conforme à ses migrations | ok | migrations jusqu'à 011, aucune en attente |

## Mesures

73 mesures dans `docs/METRIQUES.md` (partie 5). Les cinq dernières :

- 9 déc. 2026 : l'extraction, mesure v3 (M1, M1-max, M2, M3)
- 4 déc. 2026 : la structure des pages, PyMuPDF (M1) contre PaddleOCR-VL (M2)
- 4 déc. 2026 : la première passe vérifiée sur trois autres CG jamais vues (H, I, J)
- 3 déc. 2026, soir : la première passe vérifiée bloc par bloc sur trois CG jamais vues (E, F, G)
- 3 déc. 2026 : la première passe, natif ou à reconnaître (contrôles P1 à P4 de la décision 28 de `bdd/SCHEMA.md`)

## Coût Mistral

- **Console Mistral** : aucun relevé noté dans `docs/couts_mistral.md`.
- **Journal des analyses** : 234 analyses, 0.92 $ (ne compte ni les bancs ni les passes `juger`).

## Erreurs connues

Dans `docs/ERREURS_CONNUES.md`, par rubrique :

| Rubrique | Ouvertes | dont haute | dont moyenne | dont basse | Corrigées |
|---|---|---|---|---|---|
| Refonte | 23 | 2 | 1 | 20 | 1 |
| Mesure | 3 | 2 | 1 | 0 | 0 |
| v4 | 7 | 5 | 1 | 1 | 0 |

## Vérifications indépendantes

Dans `docs/VERIFICATIONS.md` : 8 close(s), 0 en cours, 0 ouverte(s). Résultats importants sans vérification : **5 à vérifier**, 0 exempté(s).

- Migrations 006 à 008 appliquées à la vraie base
- Migration 012 (objets larges : constat a de la n° 4 ; `ALTER ROLE` de `lecteur` sur lui-même : constat C de la n° 5)
- Erreur n° 14 corrigée : serveur de test séparé (`base_essais`, port 5434, marque `couverture-essais`) ; tests, `pg --comparer` et tableau de bord n'y créent plus rien sur le serveur de la vraie base ; deux garde-fous (critères S1 à S6)
- `docs/ARCHITECTURE.md` et son garde-fou `tests/test_architecture.py` (couches, cinq interdits, six exceptions de la v4)
- Mesures de `docs/METRIQUES.md` antérieures au 10 déc. (sauf la mesure v3, n° 1)

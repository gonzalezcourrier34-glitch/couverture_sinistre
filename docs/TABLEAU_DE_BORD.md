# Tableau de bord

Généré par `couverture tableau` le 2026-12-15 16:38, code `e495a6a + modifications`. **Ne pas modifier à la main** : régénérer.

## Tests et couverture

Relevé du 2026-12-15T16:38, code `e495a6a + modifications`.

| Réussis | Échoués | Sautés | Durée | Couverture des lignes |
|---|---|---|---|---|
| 1442 | 0 | 0 | 17 min 5 s | 87.9 % |

Couverture par paquet : `analyse` 95.8 %, `api` 91.9 %, `cli` 54.4 %, `config` 100.0 %, `consignes` 68.4 %, `contrat` 91.1 %, `document` 99.3 %, `llm` 86.0 %, `mesure` 91.9 %, `migrations` 100.0 %, `models` 100.0 %, `pg` 99.4 %, `progression` 51.0 %, `redaction` 91.8 %, `schema_base` 98.7 %, `tableau` 93.1 %, `texte` 100.0 %.

## Garde-fous

| Garde-fou | État | Détail |
|---|---|---|
| Versions des consignes | ok |  |
| Versions des règles de lecture | ok |  |
| Architecture (imports) | ok |  |
| Base PostgreSQL conforme à ses migrations | non vérifié | refus de lire comme « lecteur » : il peut se connecter à une autre base : postgres, template1 ; une lecture de la vraie base passe par un utilisateur qui ne peut que lire (décision 39). |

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
| Refonte | 27 | 2 | 0 | 25 | 3 |
| Mesure | 3 | 2 | 1 | 0 | 0 |
| v4 | 7 | 5 | 1 | 1 | 0 |

## Vérifications indépendantes

Dans `docs/VERIFICATIONS.md` : 9 close(s), 1 en cours, 0 ouverte(s). Résultats importants sans vérification : **4 à vérifier**, 0 exempté(s).

- Migrations 006 à 008 appliquées à la vraie base
- Migration 012 (objets larges : constat a de la n° 4 ; `ALTER ROLE` de `lecteur` sur lui-même : constat C de la n° 5)
- `docs/ARCHITECTURE.md` et son garde-fou `tests/test_architecture.py` (couches, cinq interdits, six exceptions de la v4)
- Mesures de `docs/METRIQUES.md` antérieures au 10 déc. (sauf la mesure v3, n° 1)

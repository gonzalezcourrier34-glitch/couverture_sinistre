# Tableau de bord

Généré par `couverture tableau` le 2026-12-18 12:53, code `07da4fb + modifications`. **Ne pas modifier à la main** : régénérer.

## Tests et couverture

Relevé du 2026-12-18T12:32, code `07da4fb + modifications`.

| Réussis | Échoués | Sautés | Durée | Couverture des lignes |
|---|---|---|---|---|
| 1620 | 0 | 0 | 29 min 38 s | 87.9 % |

Couverture par paquet : `analyse` 95.8 %, `api` 91.9 %, `cli` 54.4 %, `config` 100.0 %, `consignes` 68.4 %, `contrat` 91.1 %, `document` 99.3 %, `llm` 86.0 %, `mesure` 91.9 %, `migrations` 100.0 %, `models` 100.0 %, `pg` 99.4 %, `progression` 51.0 %, `redaction` 91.8 %, `schema_base` 98.7 %, `tableau` 93.1 %, `texte` 100.0 %.

## Garde-fous

| Garde-fou | État | Détail |
|---|---|---|
| Versions des consignes | ok |  |
| Versions des règles de lecture | ok |  |
| Architecture (imports) | ok |  |
| Base PostgreSQL conforme à ses migrations | ok | migrations jusqu'à 013, 1 en attente |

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
| Refonte | 36 | 1 | 3 | 32 | 5 |
| Mesure | 3 | 2 | 1 | 0 | 0 |
| v4 | 7 | 5 | 1 | 1 | 0 |

## Vérifications indépendantes

Dans `docs/VERIFICATIONS.md` : 13 close(s), 0 en cours, 0 ouverte(s). Résultats importants sans vérification : **4 à vérifier**, 1 exempté(s).

- Migration 008 appliquée à la vraie base (`reponse_outil`, « ne jamais payer deux fois », doublons, `marque`, vue `mise_en_forme`, `bloc.reponse_outil_id`)
- Migration 014 et erreurs n° 41, 44, 45, 47 et 51 corrigées : une réponse ne sert qu'à son appel, un bloc reconnu ne cite que la retenue de son document, de sa page et de son outil ; formes de nom « outil-version » sur `lecture`, `bloc` et `reponse_outil` ; réglages sans `null` et bornés à 1024 octets binaires (décision 43 ; 4 clés composées ; critères R1 à R13, `tests/test_bdd_014.py` ; L11 et L12 de la 013 acceptent l'une ou l'autre clé violée)
- `docs/ARCHITECTURE.md` et son garde-fou `tests/test_architecture.py` (couches, cinq interdits, six exceptions de la v4)
- Mesures de `docs/METRIQUES.md` antérieures au 10 déc. (sauf la mesure v3, n° 1)

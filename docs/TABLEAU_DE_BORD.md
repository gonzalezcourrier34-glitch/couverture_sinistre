# Tableau de bord

Généré par `couverture tableau` le 2026-12-21 19:59, code `f2363a3 + modifications`. **Ne pas modifier à la main** : régénérer.

## Tests et couverture

Relevé du 2026-12-21T19:27, code `f2363a3 + modifications`.

| Réussis | Échoués | Sautés | Durée | Couverture des lignes |
|---|---|---|---|---|
| 1673 | 0 | 0 | 19 min 38 s | 88.1 % |

Couverture par paquet : `analyse` 95.8 %, `api` 91.9 %, `cli` 56.4 %, `config` 100.0 %, `consignes` 68.4 %, `contrat` 91.4 %, `document` 99.3 %, `llm` 86.0 %, `mesure` 91.9 %, `migrations` 100.0 %, `models` 100.0 %, `pg` 99.4 %, `progression` 51.0 %, `redaction` 91.8 %, `schema_base` 98.1 %, `tableau` 93.1 %, `texte` 100.0 %.

## Garde-fous

| Garde-fou | État | Détail |
|---|---|---|
| Versions des consignes | ok |  |
| Versions des règles de lecture | ok |  |
| Architecture (imports) | ok |  |
| Base PostgreSQL conforme à ses migrations | ok | migrations jusqu'à 014, aucune en attente |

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
| Refonte | 32 | 1 | 2 | 29 | 17 |
| Mesure | 3 | 2 | 1 | 0 | 0 |
| v4 | 8 | 5 | 1 | 2 | 0 |

## Vérifications indépendantes

Dans `docs/VERIFICATIONS.md` : 15 close(s), 0 en cours, 0 ouverte(s). Résultats importants sans vérification : **4 à vérifier**, 1 exempté(s).

- Erreur n° 58 corrigée : garde-fou `filterwarnings = ["error"]` de pytest (tout avertissement fait échouer la suite et la CI) ; constat corrigé (opentelemetry-api 1.46 ne lève rien avec fastapi 0.168.4)
- Erreur n° 59 corrigée : `MoteurPermanent.fermer()` ferme le tuyau des réponses et le journal, sans fermer un tuyau encore lu
- `docs/ARCHITECTURE.md` et son garde-fou `tests/test_architecture.py` (couches, cinq interdits, six exceptions de la v4)
- Mesures de `docs/METRIQUES.md` antérieures au 10 déc. (sauf la mesure v3, n° 1)

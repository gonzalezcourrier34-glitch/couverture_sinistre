# Feuille de route

Ce document dit où en est le projet, d'où il vient et où il va, en une lecture. Il ne recopie pas les détails : il
renvoie aux documents qui les gardent.

| Document | Ce qu'on y trouve |
|---|---|
| `docs/COMPRENDRE.md` | L'histoire de la v4 racontée : la question, les deux méthodes, ce que j'ai appris |
| `docs/DEMARCHE.md` | Le journal détaillé de la v4 (sections 7.001 à 7.286), archivé |
| `docs/REFONTE.md` | Le journal de la refonte, à la première personne |
| `docs/METRIQUES.md` | Toutes les mesures, avec leurs chiffres et leurs limites |
| `bdd/SCHEMA.md` | La base en quatre couches et ses décisions (dont la 28 : lire tous les types de PDF) |
| `essais/` | Les critères, scripts et notes de chaque mesure de la refonte |

Mis à jour le 9 déc. 2026.

## 1. La question et la posture

**La question** (`COMPRENDRE.md` § 1) : un système peut-il dire, avec le gestionnaire et de façon vérifiable, si le
contrat couvre un sinistre ? Il rend la réponse (couvert, non couvert, à préciser), la preuve (la phrase exacte du
contrat, avec son article) et la question à poser quand la déclaration ne dit pas tout.

**La posture** (plan du 9 déc. 2026) : je construis un assistant qui amplifie l'expert sans le remplacer. Chaque
information extraite d'une condition générale doit être juste, traçable jusqu'à sa place dans la page, et obtenue
par l'outil le plus simple qui suffit. La décision finale reste à l'expert.

**L'erreur qui compte le plus** : le « couvert à tort », un sinistre déclaré couvert alors qu'il ne l'est pas.

## 2. Les cinq étages

Chaque étage s'appuie sur le précédent.

| Étage | Ce que c'est | Où on en est |
|---|---|---|
| 1. Le document | Une couche document fiable et mesurée : chaque élément du PDF avec sa page, sa place, son outil | **En cours** : schéma et migrations faits, extraction mesurée (v1 à v3), outil des tableaux à trouver |
| 2. Le métier | Garanties, exclusions, conditions, définitions, vocabulaire | La v4 l'a fait sans base (règles Prolog, clauses) ; à refaire en tables |
| 3. La situation | Contrats clients fictifs et sinistres | Jeux de cas de la v4 (`data/jeux_cas/`), partagés |
| 4. La lecture | Des vues au-dessus des couches (éditions qui changent dans le temps) | À faire |
| 5. Le mouvement | Les trajets d'expert, enregistrés et rejouables | À définir ; la trace du chemin de chaque élément (étage, outil, contrôle, relecture) en serait une première forme |

## 3. Ce qui a été fait

Une ligne par étape : **pourquoi**, ce qui a été **fait**, ce qu'on a **mesuré**, ce qu'on a **décidé**.

### La v4 (17 nov. → 5 déc. 2026)

Détail : `COMPRENDRE.md`, `DEMARCHE.md`, `METRIQUES.md` § 5.

| Période | Pourquoi | Fait | Mesuré | Décidé |
|---|---|---|---|---|
| 17-18 nov. | Avoir une première réponse vérifiable | Chaîne de règles : Mistral lit la déclaration en faits, un moteur Prolog décide sur les règles du contrat | Golden set de A : 87 à 91 % justes ; LegalBench 55 % | Garder la chaîne, mesurer chaque retouche |
| 18-24 nov. | Couvrir plus de garanties et de contrats | Règles rédigées par Mistral Large et contrôlées par le code ; contrats A, B, D ; lecture vérifiée par un second modèle | Jeux fermés : jusqu'à 92 à 100 % selon le contrat | **Découverte** : un jeu qui a servi à corriger ment (90 % devenus 58 % sur un jeu neuf) ; un jeu neuf à chaque mesure |
| 25-26 nov. | Une méthode qui lit le contrat au lieu de le traduire | Lecture des clauses : Mistral Large juge chaque clause, une logique fixe décide, les règles contresignent | Jeu « cinq » (jamais vu) : 53 sur 60, aucun couvert à tort, contre 40 sur 60 et 4,7 pour les règles | La lecture des clauses devient la méthode par défaut |
| 27-29 nov. | Réduire les couverts à tort | Consignes de jugement v2, v4, v7 (versionnées) | « six » et « sept » : v4 71 % et 3 couverts à tort sur 120, v2 64 % et 10 | v4 en service, retenue sur les couverts à tort |
| 30 nov. | Aller plus vite et moins cher | Moteur hybride, cascade Medium puis Large | « huit » : la cascade égale la v4 sans la dépasser | Non retenues (7.258, 7.268) |
| 1er déc. | Désigner les chapitres plus vite | Désignation par le sens (embeddings) | « dix » : aussi juste, 30 % plus rapide, un couvert à tort de plus | Branchée ; aucun couvert à tort de « dix » ne vient d'elle (7.282) |
| 5 déc. | Repartir sur une base explicable | Site v4 arrêté et archivé (`v4-archive`) | — | La refonte commence |

**Ce que la v4 laisse ouvert** (`COMPRENDRE.md` § 10) : les bonnes réponses n'ont pas été relues par un juriste ; les
jeux sont petits ; on ne dit rien du montant.

### La refonte (2 déc. 2026 → aujourd'hui)

Détail : `REFONTE.md`, `METRIQUES.md` § 5, `essais/`.

| Date | Pourquoi | Fait | Mesuré | Décidé |
|---|---|---|---|---|
| 2 déc. | Une base où chaque réponse se rattache au document | Base PostgreSQL et pgvector ; couche document conçue (`SCHEMA.md`) ; migrations 000 à 008 | Tests de schéma et de comportement | Une table à la fois, validée avant usage |
| 2 déc. | Ne pas refuser les PDF scannés | Décision 28 : tous les types de PDF, lus en deux passes, un outil par bloc | — | Remplace la décision 27 (natifs seulement) |
| 2-3 déc. | Lire les pages scannées | PaddleOCR-VL et PP-OCR sur les 7 scans de C | 1,2 à 3,4 % d'erreurs ; 46 s contre 2 s par page sur la carte graphique | Le désaccord des deux outils est un signal de contrôle (V3), pas un choix |
| 3-5 déc. | Savoir quoi envoyer en reconnaissance | Contrôles P1 à P4 (image, texte invisible, caractères abîmés, lettres isolées) | Scans 7 sur 7 trouvés, mais 65 pages natives classées à tort ; aucun texte abîmé sur dix CG | P1 et P4 réécrits, P3 retiré |
| 4-5 déc. | Lire la structure des pages | Mesure v2 : PyMuPDF (M1) contre PaddleOCR-VL (M2), 25 pages | Les tableaux cassent dans les deux | Aucune méthode retenue |
| 5-9 déc. | Mesurer plus finement, par niveau de difficulté | Mesure v3 : critères, tirage de 21 pages en 4 niveaux, vérité annotée à la main (7 h), 4 outils (M1, M1-max, M2, M3) | Texte bon partout ; tableaux au mieux 7 sur 14 réussis ; titres en échec sur N2 (87 % des pages) ; deux passes identiques | Sortie 3 ; **correction non faite** : le plan change d'approche pour les tableaux |
| 9 déc. | Savoir ce que l'extraction doit protéger | Relevé des 27 couverts à tort passés (`essais/2026-12-05-extraction-v3/couverts_a_tort_causes.md`) | Aucun ne vient d'un texte mal lu ; en cause : le type des clauses, les définitions, les renvois | Entrée de l'étape 2 du plan |

## 4. Ce qui reste : le plan en 13 étapes (9 déc. 2026)

Les étapes 2 et 3 sont prioritaires et écrites par moi : tout le reste en dépend.

| # | Étape | État |
|---|---|---|
| **Partie 1** | **Persistance et structure** | |
| 1 | La question de départ et la posture, dans mon carnet | À faire |
| 2 | Faisabilité sur A et B : informations à extraire, où elles se trouvent, service minimum, seuil réglé sur les couverts à tort | **En cours** : questions écrites, cause des couverts à tort relevée |
| 3 | Table de la couche document : page, position, type de région, étage, outil, contrôle ; tableaux cellule par cellule | En partie : `SCHEMA.md` et migrations 000 à 008 ; à revoir avec la provenance et le type de région |
| **Partie 2** | **Outils et évaluation** | |
| 4 | Vérité terrain annotée à la main, temps compté | Fait pour la v3 (21 pages, environ 7 h) ; à refaire sur des pages jamais vues pour la mesure finale |
| 5 | Tri des documents : numérique propre, numérique malformé, scanné | En partie : scans trouvés (P2) ; la classe « malformé » n'est pas mesurée |
| 6 | Tri des régions : prose, tableau, autre ; erreur d'aiguillage mesurée | À faire |
| 7 | Étage gratuit : PyMuPDF pour la prose, Docling pour les tableaux, Camelot lattice à essayer | Prose : PyMuPDF suffit (v3). Tableaux : à faire |
| 8 | Contrôles déterministes, chaque décision journalisée | En partie : contrôle d'une lecture avant enregistrement, signal V3 pour les scans |
| 9 | Étage payant sur les seuls échecs : Mistral pour les cas complexes, scannés ou en échec ; Claude Sonnet en dernier recours quand une erreur coûte cher | À concevoir ; petit lot annoncé avec son coût |
| 10 | Mesure : justesse des cellules, erreur d'aiguillage, provenance, coût par page, temps ; comparaison au seuil de l'étape 2 | À faire, sur la réserve C ou des pages neuves |
| **Partie 3** | **Intégration** | |
| 11 | File de relecture : l'expert valide, corrige ou rejette, sa décision est enregistrée | À faire |
| 12 | La couche document dans PostgreSQL, reliée à la couche métier | À faire |
| 13 | Écrire chaque étape dans REFONTE.md et le carnet, avec chiffres et limites | En continu |

**Ce qui reste ouvert depuis la v4** : faire relire les bonnes réponses par quelqu'un du métier.

## 5. Les règles de travail tirées des leçons

- **Les critères avant la mesure.** Seuils, règles de sortie et calcul sont écrits et gelés avant le premier passage
  d'outil (empreintes notées).
- **Un jeu vu ne sert pas de mesure.** Les pages ou cas qui ont servi à corriger ne servent plus qu'à mettre au point ;
  une réserve est gardée intacte pour vérifier.
- **La vérité est écrite par l'expert seul**, verrouillée ; toute correction passe par un erratum daté.
- **Le sens des erreurs compte plus que le score** : le couvert à tort d'abord.
- **L'outil le plus simple qui suffit**, et on monte seulement en cas d'échec mesuré.
- **Lire les sorties brutes avant de conclure** : une sortie étrange vient souvent du code de mesure.
- **Un appel payant s'annonce** avec son coût, et attend l'accord.

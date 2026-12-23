# Feuille de route

Ce document dit où en est le projet, d'où il vient et où il va, en une lecture. Il ne recopie pas les détails : il
renvoie aux documents qui les gardent.

| Document | Ce qu'on y trouve |
|---|---|
| `docs/v4/COMPRENDRE.md` | L'histoire de la v4 racontée : la question, les deux méthodes, ce que j'ai appris |
| `docs/DEMARCHE.md` | Le journal détaillé de la v4 (sections 7.001 à 7.286), archivé |
| `docs/REFONTE.md` | Le journal de la refonte, à la première personne |
| `docs/METRIQUES.md` | Toutes les mesures, avec leurs chiffres et leurs limites |
| `bdd/SCHEMA.md` | La base en quatre couches et ses décisions (dont la 28 : lire tous les types de PDF) |
| `essais/` | Les critères, scripts et notes de chaque mesure de la refonte |

Mis à jour le 21 déc. 2026.

## 1. La question et la posture

**La question** (`v4/COMPRENDRE.md` § 1) : un système peut-il dire, avec le gestionnaire et de façon vérifiable, si le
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

### Le départ (avant le journal)

Détail : `DEMARCHE.md` §§ 1 à 6.

| Étape | Pourquoi | Fait | Mesuré | Décidé |
|---|---|---|---|---|
| Comprendre la consigne (§ 1) | Savoir ce qui est vraiment évalué avant d'écrire du code | Relecture de la demande et de ses deux cas (le vélo, la bougie) | — | Le verdict compte moins que la façon d'y arriver : citer ses sources, admettre ses limites, ne pas faire « un PDF dans un chatbot », tenir des centaines de contrats |
| Écarter le RAG simple (§ 2) | Un contrat ne se lit pas par ressemblance | Analyse des échecs : l'exclusion ne ressemble pas à la question, le sens des mots est au lexique, chaque assureur rédige autrement | — | RAG simple écarté |
| Choisir une méthode (§ 3) | Comparer plutôt que parier | Cinq méthodes envisagées : document brut, RAG simple, RAG structuré, verdict direct, grille de conditions | — | **Le modèle établit des faits, le code décide** : le principe qui ne changera plus ; « brut » gardé comme référence à battre |
| Des données réelles (§ 4) | Tester sur autre chose que ce qu'on a écrit soi-même | Un contrat fictif et ses 14 sinistres, puis les vraies CG de A (48 pages) | Le vrai PDF casse le premier découpage (sommaire, lexique, puces) | Une correction et un test par cas ; profils d'assureur |
| Reprendre SortirIA (§ 5) | Gagner du temps avec des briques éprouvées | Recherche hybride, deux juges, MLflow, Grafana, consignes versionnées | — | Presque tout retiré ensuite, faute d'utilité mesurée ; restent les consignes versionnées, le journal, Grafana |
| Brancher Mistral (§ 6) | Appeler l'API de façon fiable | Paramètres, réponses en morceaux, réponses coupées | — | Erreurs explicites plutôt que silencieuses |

### La v4 (17 nov. → 5 déc. 2026)

Détail : `v4/COMPRENDRE.md`, `DEMARCHE.md` (les « quatorze tournants » en tête, puis les parties I à X du journal),
`METRIQUES.md` § 5.

| Période | Pourquoi | Fait | Mesuré | Décidé |
|---|---|---|---|---|
| 17 nov. (I) | Avoir une première réponse vérifiable | Grille de conditions remplie par le modèle, puis des fiches de questions compilées une fois par contrat | Quatre règles ajoutées en une matinée pour deux cas ; 13 « incertain » sur 14 | Ce qui appartient au contrat se calcule une fois ; mesurer avant de corriger (7.6, 7.11, 7.12) |
| 17-18 nov. (II) | Les fiches plafonnent | Le contrat traduit en règles Prolog, un moteur décide | Sur les mêmes 14 cas : fiches 74 % et 2 couverts à tort, règles 100 % et 0, en 3 à 4 s | Le contrat devient des règles (7.15, 7.16 bis) ; mais 15 cas neufs donnent 2 couverts à tort : jeu de référence figé et banc rejoué (7.17, 7.21) |
| 18 nov. (III) | Toutes les erreurs viennent de la lecture de la déclaration | Lecture vérifiée : chaque fait cite les mots de la déclaration, les faits décisifs sont confirmés | 87 → 90 % justes, 2,9 s ; LegalBench 55 % | Vérifier la lecture plutôt qu'allonger la consigne (7.26, 7.43 à 7.50) ; une seule méthode, un tiers du code retiré (7.36) |
| 18-20 nov. (IV) | La méthode tient-elle sur un autre contrat ? | Règles rédigées par Mistral Large et contrôlées par le code ; contrats B et D | Un jeu fermé, écrit sans voir les règles : A 70 % au lieu de 90, B 57 % au lieu de 76 | Corriger la méthode, pas le contrat (7.51 à 7.61) ; deux jeux : l'un pour mettre au point, l'autre fermé (7.79 à 7.83) |
| 20-22 nov. (V) | Ce que verrait un gestionnaire | L'écran, les questions posées, la fiche ; exemples validés pour la lecture | Trois corrections en une heure pour une même déclaration, aucune mesurée | **« Pas de rustine »** : une consigne ne contient que des principes ; celui qui lit n'est pas celui qui vérifie (7.133, 7.136) |
| 22 nov. (VI) | Répondre à la question des centaines de contrats | Un quatrième contrat ajouté à froid | 11 min de rédaction, 22 contrôles bloquants, une erreur qu'aucun contrôle n'a vue | Le coût d'un contrat est mesuré et écrit ; ce n'est pas un bouton (7.148 à 7.159) |
| 23-24 nov. (VII) | Qu'un inconnu puisse l'essayer | Mise en ligne, relecture la veille de la livraison | Décisions justes mais phrases hors sujet ; une correction de lecture fait couvrir à tort un cas six fois sur six | La réponse ne parle que du sinistre ; la correction est retirée (7.164 à 7.167) |
| 24-25 nov. (VIII) | Les règles tiennent-elles sur des cas jamais vus ? | A et B traduits en entier ; jeux écrits sans voir les règles | 38 sur 60 et 7 couverts à tort ; deux tours de corrections n'y changent rien | **Découverte** : un jeu qui a servi à corriger ment (90 % devenus 58 % sur un jeu neuf) ; une seconde hypothèse |
| 25-26 nov. (IX) | Une méthode qui lit le contrat au lieu de le traduire | Lecture des clauses : Mistral Large juge chaque clause, une logique fixe décide, les règles contresignent | Jeu « cinq » (jamais vu) : 53 sur 60, aucun couvert à tort, contre 40 sur 60 et 4,7 pour les règles | La lecture des clauses devient la méthode par défaut |
| 26-28 nov. (X) | Ce que valent les chiffres | Passes répétées ; un seul appel avec tout le contrat, en comparaison | 53 à la 1re passe, 51 en moyenne sur quatre, 11 cas sur 60 changent ; le seul appel : 52 sur 60 mais 7 couverts à tort et la moitié des citations introuvables | Annoncer la moyenne avec sa marge ; la construction se justifie par la prudence et la preuve (7.221, 7.236 à 7.238) |
| 27-29 nov. | Réduire les couverts à tort | Consignes de jugement v2, v4, v7 (versionnées) | « six » et « sept » : v4 71 % et 3 couverts à tort sur 120, v2 64 % et 10 | v4 en service, retenue sur les couverts à tort |
| 30 nov. | Aller plus vite et moins cher | Moteur hybride, cascade Medium puis Large | « huit » : la cascade égale la v4 sans la dépasser | Non retenues (7.258, 7.268) |
| 1er déc. | Désigner les chapitres plus vite | Désignation par le sens (embeddings) | « dix » : aussi juste, 30 % plus rapide, un couvert à tort de plus | Branchée ; aucun couvert à tort de « dix » ne vient d'elle (7.282) |
| 5 déc. | Repartir sur une base explicable | Site v4 arrêté et archivé (`v4-archive`) | — | La refonte commence |
| 23 déc. | Ne plus entretenir la v4 | Code de la v4 retiré de `refonte` (gardé sous `v4-finale`) ; 1265 tests, CI en 3 min 30 s | — | La refonte seule dans la branche |

**Ce que la v4 laisse ouvert** (`v4/COMPRENDRE.md` § 10) : les bonnes réponses n'ont pas été relues par un juriste ; les
jeux sont petits ; on ne dit rien du montant.

### La refonte (2 déc. 2026 → aujourd'hui)

Détail : `REFONTE.md`, `METRIQUES.md` § 5, `essais/`.

| Date | Pourquoi | Fait | Mesuré | Décidé |
|---|---|---|---|---|
| 2 déc. | Travailler à deux sans perdre la main | CLAUDE.md : guide du dépôt et règles de travail (pas de commit par Claude, Docker et migrations sous accord, appels payants annoncés) ; REFONTE.md remplace DEMARCHE.md | — | Stéphane pilote, une étape à la fois |
| 2 déc. | Une base où chaque réponse se rattache au document | Base PostgreSQL et pgvector ; couche document conçue (`SCHEMA.md`) ; migrations 000 à 005 appliquées, 006 à 008 écrites (pas encore appliquées) | Tests de schéma et de comportement | Une table à la fois, validée avant usage |
| 2 déc. | Ne pas refuser les PDF scannés | Décision 28 : tous les types de PDF, lus en deux passes, un outil par bloc | — | Remplace la décision 27 (natifs seulement) |
| 2-3 déc. | Lire les pages scannées | PaddleOCR-VL et PP-OCR sur les 7 scans de C | 1,2 à 3,4 % d'erreurs ; 46 s contre 2 s par page sur la carte graphique | Le désaccord des deux outils est un signal de contrôle (V3), pas un choix |
| 3-5 déc. | Savoir quoi envoyer en reconnaissance | Contrôles P1 à P4 (image, texte invisible, caractères abîmés, lettres isolées) | Scans 7 sur 7 trouvés, mais 65 pages natives classées à tort ; aucun texte abîmé sur dix CG | P1 et P4 réécrits, P3 retiré |
| 4-5 déc. | Lire la structure des pages | Mesure v2 : PyMuPDF (M1) contre PaddleOCR-VL (M2), 25 pages | Les tableaux cassent dans les deux | Aucune méthode retenue |
| 5 déc. | Séparer ce qui sert à la refonte de ce qui reste de la v4 | Données rangées (`data/jeux_cas/`, `data/v4/`) ; trace des essais dans `essais/` (sorties privées hors Git) | — | Un classement écrit dans `data/README.md` |
| 5 déc. | Mesurer plus finement, par niveau de difficulté | Critères v3 : cinq mesures (L, O, G, C, T), seuils, niveaux N1 à N5 ; seuil GriTS-Top 0,95 vérifié sur des grilles d'essai | — | Critères validés par Stéphane, empreinte notée ; N5 non testé ; vérité écrite par Stéphane seul |
| 5 déc. | Essayer une chaîne d'outils, comme le propose la thèse d'Ahmad | M3 décrite, mise au point sur les 25 pages déjà vues (4 bogues corrigés, aucune règle touchée), puis gelée | — | M3 gelée **avant** le tirage, empreinte notée |
| 5-6 déc. | Des pages représentatives, sans choisir soi-même | Protocole écrit avant ; ordre des 474 pages fixé (graine 20261205) ; classement page par page | 85 % de N2 ; 21 pages retenues (N1 5, N2 6, N3 4, N4 6), N1 et N3 incomplets ; lecture pondérée par la part de chaque niveau | Erratum du protocole : C exclue à tort, ses 46 pages natives gardées en **réserve** ; piste notée : pourquoi les CG sont écrites en listes, et ce que cela ouvre pour les trajets d'expert |
| 6-9 déc. | Une vérité juste et rejouable | Page d'annotation (image seule, repères tirés, titres, grilles, 5 cases tirées) ; 21 pages annotées par Stéphane | Environ 7 h, en 4 séances ; de quelques minutes à plus de 40 min par page | Précisions 1 à 18 décidées au fil des cas difficiles, avant d'y répondre ; aide de Claude notée à part ; bouton « Rouvrir » avec raison obligatoire |
| 9 déc. | Ne rien pouvoir ajuster après avoir vu les résultats | Règles de sortie ; écritures des symboles et des puces ; verrou de la vérité ; M1-max ; GriTS de référence (Microsoft) vérifiée identique ; calcul écrit et essayé | L'essai du calcul révèle des saisies contradictoires et des en-têtes imbriqués | **Erratum 1** : verrou levé une fois, 8 pages corrigées par Stéphane, précision 14 bis, verrou reposé ; calcul gelé |
| 9 déc. | Mesurer les outils | M1, M1-max, M2 (33 min sur la carte graphique), M3 ; stabilité sur 3 pages ; calcul | Texte bon partout ; tableaux au mieux 7 sur 14 réussis ; titres en échec sur N2 (87 % des pages) ; deux passes identiques | Sortie 3 ; **correction non faite** : le plan change d'approche pour les tableaux |
| 9 déc. | Savoir ce que l'extraction doit protéger | Relevé des 27 couverts à tort passés (`essais/2026-12-05-extraction-v3/couverts_a_tort_causes.md`) | Aucun ne vient d'un texte mal lu ; en cause : le type des clauses, les définitions, les renvois | Entrée de l'étape 2 du plan |
| 9-10 déc. | Une base où rien de ce qui a été lu ne change, et où chaque doute se trace (étape 3) | Écarts entre les réponses et le schéma ; décisions 31 à 37 ; migration 009 ; versionnage des règles (registre, manifeste, archive, refus à l'enregistrement) | 1029 tests dans des bases jetables ; une lecture jamais retenue se supprime encore en entier (clés de rattachement vérifiées en fin de transaction) | Ajouter, ne jamais écraser (comme Shi) ; choix de lecture et corrections de rattachement par journal ; une table de contrôles par couche, la relecture au-dessus ; une lecture faite avec du code non versionné n'entre pas dans la base |
| 9 déc. | Écrire, avant toute mesure, ce qu'il faut extraire, où, et avec quel seuil (étape 2) | Quatre comptes sur A et B ; 17 questions de faisabilité, réponses de Stéphane ; constats vérifiés sur les PDF | Montants surtout en prose dans B (71 contre 22) ; 4 faux renvois dans A ; puces de B suivies d'un caractère de contrôle ; 7 listes d'exclusions encadrées comme des tableaux dans B | Chaque élément garde valeur typée, texte source et adresse ; le travail porte sur la structure (types, liens, définitions), pas sur la lecture du texte ; zéro erreur silencieuse sur les familles coûteuses, le doute part en relecture |

## 4. Ce qui reste : le plan en 13 étapes (9 déc. 2026)

Les étapes 2 et 3 sont prioritaires et écrites par moi : tout le reste en dépend.

| # | Étape | État |
|---|---|---|
| **Partie 1** | **Persistance et structure** | |
| 1 | La question de départ et la posture, dans mon carnet | **Fait** : la question de départ et la posture dans mon carnet (« Ma question de départ », « Comment j'utilise l'IA », 6 au 10 déc.) et dans `perso/POSTURE_ET_PLAN.md` (9 déc.) ; constaté le 16 déc. |
| 2 | Faisabilité sur A et B : informations à extraire, où elles se trouvent, service minimum, seuil réglé sur les couverts à tort | **Fait** (9 déc.) : réponses aux 17 questions (`essais/2026-12-05-extraction-v3/questions_faisabilite.md`), avec `couverts_a_tort_causes.md` et `comptes_a_b.md` |
| 3 | Table de la couche document : page, position, type de région, étage, outil, contrôle ; tableaux cellule par cellule | **Fait** (10 déc.) : migration 009 (lecture figée, journal des activations, `regle_aiguillage`, signaux, corrections de rattachement, relecture) ; règles de lecture versionnées dans le code. Migrations 000 à 009 appliquées, base conforme (`couverture pg --comparer`). Migration 010 (décision 38 : lecture close après sa transaction, `document` et `reponse_outil` figés) vérifiée (n° 3) et appliquée le 10 déc. (21 h 46, heure de Paris). Migration 011 (`lecteur`, lecture seule) appliquée le 11 déc. ; migration 012 (`lecteur` sans écriture, décision 41) et script de serveur 001 vérifiés (n° 10 et 11), 012 appliquée le 16 déc. (10 h 10, heure de Paris) ; migration 013 (une lecture ne vise qu'elle-même, ligne du titre sur sa page, décision 42) vérifiée (n° 12) et appliquée le 16 déc. (14 h 08, heure de Paris). Vraie base : 14 migrations, conforme, vide. **Partie 1 close le 16 déc. 2026.** Restent : l'en-tête de case (après l'essai de Docling), la relecture d'une seule page (plus tard), la vérification de la 008 avec l'erreur n° 41 (début de la Partie 2) |
| **Partie 2** | **Outils et évaluation** | |
| 4 | Vérité terrain annotée à la main, temps compté | Fait pour la v3 (21 pages, environ 7 h) ; à refaire sur des pages jamais vues pour la mesure finale. **Leçon de la vérification n° 1 (10 déc.)** : avant le verrou, comparer la vérité au texte natif du PDF ; la comparaison signale les écarts, Stéphane tranche chacun sur l'image ; ce contrôle utilise PyMuPDF, c'est-à-dire M1 : le noter dans les critères de la mesure suivante (avantage possible de M1). 31 fautes de saisie auraient été vues avant la mesure |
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

### Partie 2 : le plan retenu (16 déc. 2026)

Plan en neuf phases (0 à 8), retenu par Stéphane le 16 déc. 2026 avec trois retouches. Il couvre les étapes 4 à 10.
Deux jeux de pages : un **jeu de mise au point** (les 21 pages de la v3, déjà vues), sur lequel tout se règle ; un
**jeu de test**, scellé avant tout réglage, qui ne sert qu'à la mesure finale.

| Phase | Contenu |
|---|---|
| **0. Prérequis** | Vérification légère de la migration 008 avec l'erreur n° 41 ; un critère et un témoin « jamais deux appels payés pour la même réussite », vérifié par le code avant l'appel (la base garde la trace, elle n'empêche pas de payer) ; version de uv fixée (erreur n° 36) ; erreur n° 37 triée ; le coût de chaque appel gardé dès le premier (erreur n° 9) ; décisions de Stéphane : base jetable ou vraie base pour les mesures, budget, nouveaux PDF et droit de les utiliser, définition de « jamais vu » ; critères de sortie écrits par Stéphane (faites le 21 déc. 2026, voir plus bas) |
| **1. Les deux jeux** | « Jamais vu » : définition du 23 déc. 2026 (« Phase 0 : mes décisions », ci-dessous) ; jeu de test : nouvelles conditions générales d'assureurs absents du jeu de mise au point (la réserve C ne remplit pas la définition : ses pages ont été lues par des outils), au moins un scanné, tirage au sort avec une graine notée. **Inventaire léger, après le tirage et avant le scellé** : à l'œil, sans lancer aucun outil, le type de chaque page (natif, malformé, scanné) et le nombre de tableaux et de cases ; si le compte est insuffisant, le jeu est complété tout de suite. Puis scellé : fichiers rangés à part, empreintes et comptage notés. Jeu de mise au point : les 21 pages de la v3, avec une **copie corrigée de leur vérité, à faire** : les 31 fautes de saisie et la fusion F-13 omise (erreur n° 11), comparées au texte natif et tranchées sur l'image ; la vérité verrouillée de la v3 reste telle quelle |
| **2. Présélection sur le papier** | Contraintes d'abord : licence (usage commercial), carte graphique de 6 Go, coût par page ; bancs publics ensuite, en sachant qu'un outil a pu les voir à l'entraînement ; versions et licences vérifiées, sources à l'appui ; ligne de base : PyMuPDF, et Tesseract (à installer et régler) |
| **3. Banc d'essai, décidé avant tout outil** | Grain du fait : la ligne pour la prose, la cellule pour les tableaux, traités séparément ; règle d'alignement entre deux lectures du même endroit (chevauchement des boîtes, avec un seuil) ; grille de gravité des erreurs (critique, majeure, mineure, sans effet), un montant, un plafond, une franchise, une exclusion ou un renvoi mal lus étant critiques ; tout écrit avant de mesurer. Chaque passage écrit une lecture dans la base dès le premier ; la mesure se calcule depuis la base, selon quatre axes : position (document > page > bloc > ligne > cellule), lecture (outil, version, règle d'aiguillage), type de région, famille d'erreur. Calcul essayé puis gelé sur le jeu de mise au point |
| **4. Tri et étage gratuit** (étapes 5 à 8), sur le jeu de mise au point seulement | Tri des documents (natif propre, malformé, scanné) et des régions (prose, tableau, autre), erreur d'aiguillage ; prose avec PyMuPDF ; tableaux avec Docling et Camelot (erreur n° 10) ; contrôles déterministes, chaque décision journalisée. **Désaccord entre deux lectures** du même endroit (`lecture_id` et règle d'alignement) : prédit-il l'erreur ? Si oui, c'est un contrôle de la cascade en Partie 3 ; la question entre dans les critères avant le gel |
| **5. Étage payant** (étape 9) | Sur les seuls échecs du jeu de mise au point : Mistral pour les cas complexes, scannés ou en échec ; Claude Sonnet en dernier recours (Mistral et Claude Sonnet à confirmer par la présélection, phase 2) ; chaque lot annoncé avec son coût, dans le budget |
| **6. Gel** | Chaîne retenue (outils, versions, seuils, règles d'aiguillage) et critères de la mesure finale, avec leurs empreintes ; plus rien ne change |
| **7. Vérité du jeu de test** (étape 4) | Annotée par Stéphane, temps compté, après le gel et sans avoir vu aucune sortie d'outil sur ces pages ; comparée au texte natif pour les pages natives, chaque écart tranché sur l'image ; une autre méthode pour le scanné ; type de chaque document et de chaque région annoté aussi ; vérité verrouillée, puis vérifiée de façon indépendante |
| **8. Mesure finale** (étape 10) | Un seul passage : justesse des cellules et des lignes, erreur d'aiguillage, provenance, coût par page, temps, et le désaccord comme prédicteur d'erreur ; seuil de l'étape 2 : zéro erreur silencieuse sur les familles coûteuses, le doute parti en relecture ; mesure vérifiée de façon indépendante ; coût de toute la Partie 2 gardé |

L'erreur n° 8 (réponses du golden set non relues par le métier) relève de la couche métier, pas de la Partie 2.

#### Phase 0 : mes décisions (21 déc. 2026)

- Budget : Claude par l'API sur mes crédits mensuels du plan Max (100 $), rien de plus ; Mistral : 0 € sauf décision
  écrite ; au total, 0 € en plus de mon abonnement. Vérifié dans l'aide d'Anthropic : le plan Max 5x inclut 100 $ de
  crédits API par mois, à réclamer en reliant une organisation de la Console, et l'API s'arrête à leur épuisement.
  **Condition** : je confirme la liaison de l'organisation avant la phase 5.
- Base des mesures : la vraie base (les réponses payées doivent être gardées, critère C12 ; les lectures restent
  rejouables).
- Erreur n° 8 : couche métier (déjà notée).
- Nouveaux PDF : je les donnerai en phase 1.
- **« Jamais vu »** (défini le 23 déc. 2026) : un document est « jamais vu » s'il vient d'un assureur absent du jeu de
  mise au point (une autre édition, à une autre date, d'un assureur déjà présent compte comme vue), et si aucune de ses
  pages n'a été montrée à Claude ou à Claude Code, lue par un outil, ou utilisée pour écrire du code, une règle ou une
  consigne avant la mesure finale. Seul Stéphane peut l'ouvrir avant, pour l'annoter. La structure commune à tous les
  contrats habitation n'est pas une fuite. Le groupe de chaque document est noté, et les résultats des documents d'un
  groupe déjà vu sont présentés à part.
- **Décision ouverte, avant la phase 3** : quel rôle écrit les lectures des mesures dans la vraie base, et avec quel
  accord (aujourd'hui, seul `--migrer` y écrit, comme `couverture` ; tout le reste la lit comme `lecteur`).

#### Mes critères de sortie (21 déc. 2026, à geler avant toute mesure)

Ces critères sont écrits avant toute mesure, et ils ne changent plus ensuite. Les valeurs ont été fixées le 21 déc.
2026. Pour chacun : le critère, la preuve ou le test, et le témoin qui doit échouer.

##### A. La mesure est valable

**C1. Un jeu de test scellé avant tout réglage**
- Critère : au moins 30 tableaux et 300 cases, dont au moins 100 cases critiques (montants, plafonds, franchises,
  exclusions, renvois), au moins 10 tableaux par niveau de complexité (simple, moyen, complexe), et au moins un PDF
  scanné avec au moins 5 tableaux ; le tout tiré au sort avec une graine notée, et scellé (empreintes et date) avant le
  premier réglage d'un outil.
- Preuve : le fichier des empreintes, inscrit au registre avec sa date.
- Contrôle : on recalcule les empreintes au moment de la mesure finale ; elles doivent être identiques.
- Témoin : un fichier modifié d'un octet fait échouer le contrôle.

**C2. Une vérité verrouillée et vérifiée**
- Critère : la vérité du jeu de test est annotée selon mon guide d'annotation version 1, verrouillée par son empreinte,
  puis vérifiée de façon indépendante.
- Preuve : une vérification inscrite au registre.
- Contrôle : l'empreinte de la vérité au moment de la mesure est celle du verrou.
- Témoin : une cellule de la vérité changée fait échouer le contrôle.

**C3. Une grille de gravité et des critères de mesure gelés**
- Critère : la grille (critique, majeure, mineure, sans effet) et la requête de mesure sont écrites et gelées par leur
  empreinte avant le premier passage sur le jeu de test.
- Preuve : les fichiers, leur empreinte et leur date au registre.
- Contrôle : la date du gel est antérieure à celle du premier passage enregistré dans la base.
- Témoin : un passage daté avant le gel est signalé.

##### B. Le résultat

**C4. Un outil choisi pour chaque type**
- Critère : pour chaque type de page (natif, malformé, scanné) et de région (prose, tableau), un outil ou une
  combinaison est retenu, avec la raison écrite.
- Preuve : le tableau des choix dans METRIQUES.md.
- Contrôle : chaque type présent dans le jeu de test a une ligne, sans case vide.

**C5. Zéro erreur critique silencieuse**
- Critère : sur le jeu de test, chaque valeur critique (montant, plafond, franchise, exclusion, renvoi) est soit juste,
  soit marquée « à relire ». Aucune n'est fausse sans alerte.
- Test : une requête compare la lecture retenue à la vérité, cellule par cellule, et compte les cas « faux et non
  signalés » sur les familles critiques ; elle exige 0.
- Témoin : un montant faussé exprès, non marqué, fait échouer le test, qui nomme la cellule.

**C6. Des mesures standard, par niveau de complexité**
- Critère : F1 par cellule et GriTS, rapportés séparément pour les tableaux simples, moyens et complexes, à côté de la
  grille de gravité (d'après Ahmad).
- Test : le calcul est d'abord essayé sur des tableaux dont le score est connu à l'avance.
- Témoin : deux tableaux identiques donnent F1 = 1 ; un tableau avec une case changée donne le score attendu, plus bas.

**C7. La question du désaccord tranchée**
- Critère : je sais si le désaccord entre deux lectures du même endroit prédit l'erreur, avec les chiffres (un tableau
  à quatre cases : d'accord ou non, juste ou faux).
- Test : une requête croise désaccord et erreur sur le jeu de test.
- Témoin : sur des données fabriquées où le désaccord est tiré au hasard, la requête conclut « pas de lien ».

##### C. La traçabilité

**C8. La mesure se recalcule depuis la base**
- Critère : chaque passage est enregistré comme une lecture dans la base, et la mesure finale est le résultat de la
  requête gelée (C3).
- Test : on relance la requête ; elle redonne exactement les chiffres du rapport.
- Témoin : dans une copie de la base, une lecture supprimée change le chiffre et fait échouer la comparaison.

**C9. L'audit démontré**
- Critère : sur un tirage de 20 valeurs du jeu de test (graine notée), 10 parmi les cases critiques et 10 au hasard,
  chacune remonte à son document, sa page, sa zone (x, y), son outil, sa version et ses réglages, par une requête dans
  la base (d'après Shi : un système que l'expert ne peut pas auditer ne sera pas utilisé).
- Test : la requête rend ces six informations pour chaque valeur tirée, sans trou.
- Témoin : une valeur dont la lecture manque est signalée, pas ignorée.

**C10. La rejouabilité**
- Critère : un étage gratuit relancé donne exactement la même lecture ; un étage payant se rejoue depuis la réponse
  gardée, sans nouvel appel (d'après Shi, et ma décision 31).
- Test : deux passages gratuits sur la même page, puis comparaison des empreintes des blocs ; pour l'étage payant, on
  rejoue avec une doublure d'outil qui échoue si elle est appelée.
- Témoin : un étage auquel on ajoute exprès un élément aléatoire fait échouer la comparaison.

**C11. La mesure vérifiée de façon indépendante**
- Critère : une vérification indépendante de la mesure finale, avec un tirage, est inscrite au registre et close.
- Preuve : le registre.

##### D. Le coût

**C12. Un coût tenu, et jamais payé deux fois**
- Critère : le coût et le temps par page sont connus pour la chaîne retenue ; le coût de chaque appel payant est
  enregistré ; la somme de la Partie 2 est connue et reste dans mon budget (Claude par l'API : mes crédits mensuels du
  plan Max, 100 $, rien de plus ; Mistral : 0 €, sauf décision écrite de ma part ; au total, 0 € en plus de mon
  abonnement) ; aucun appel déjà réussi n'est rappelé.
- Test 1 : un appel fait avec une doublure qui annonce un coût retrouve ce coût dans la base.
- Test 2 : demander deux fois la même lecture donne 0 nouvel appel la seconde fois.
- Témoins : un appel enregistré sans coût est refusé ; un code qui ne regarde pas la table avant d'appeler fait passer
  le compteur à 1, et le test échoue.
- Détail des tests et des témoins : `docs/APPELS_PAYANTS.md` (J1 à J5, K1 à K4), qui en est la seule source.

##### E. Les erreurs connues

- Les erreurs n° 9, 10, 11 et 54 sont fermées, ou reportées par écrit avec leur raison, dans ERREURS_CONNUES.md.

##### Valeurs fixées (21 déc. 2026)

- Taille du jeu de test : au moins 30 tableaux (un tableau pèse environ 3 points, contre 7 dans la v3), 300 cases dont
  100 critiques (pour que « zéro erreur critique silencieuse » ait un sens), 10 tableaux par niveau de complexité, un
  PDF scanné avec au moins 5 tableaux. Coût : deux à trois fois le temps d'annotation de la v3, sur plusieurs jours.
- Guide d'annotation : version 1, le premier guide écrit ; s'il change, il passe en version 2.
- Audit : 20 valeurs, 10 parmi les cases critiques et 10 au hasard.
- Budget : Claude par l'API sur mes crédits mensuels (100 $, l'API s'arrête seule quand ils sont épuisés) ; Mistral à
  0 € sauf décision écrite ; rien en plus de l'abonnement.
- Ce que j'enlève : rien pour l'instant.

**Avant l'ingestion de vraies données** (11 déc. 2026, Stéphane ; tant que la base est vide, c'est le moment le moins cher) :

- fermer l'erreur n° 12 : une ligne ajoutée ne doit pas viser un élément d'une autre lecture ; **Fait** le 16 déc. 2026 : migration 013, des clés étrangères composées (décision 42), vérification n° 12.
- un **serveur PostgreSQL séparé pour les tests** (erreur n° 14) : un second conteneur, même image épinglée, sans volume ; `conftest.py` refuse de tourner sur le serveur de la vraie base ; `--comparer` et le tableau de bord y créent aussi leurs bases jetables. **Condition de Stéphane, à écrire dans la spécification : si ce serveur est absent, les tests de base échouent, ils ne sont jamais sautés** (même logique que « jamais de repli » pour `lecteur`, décision 39). **Fait** le 14 déc. 2026 : service `base_essais`, port 5434, marque `couverture-essais`, tests de base jamais sautés (erreur n° 14 fermée, vérification n° 9, CI #237).

**Ce qui reste ouvert depuis la v4** : faire relire les bonnes réponses par quelqu'un du métier.

### Les rôles (10 déc. 2026, vérité définitive)

Stéphane est l'architecte et le chef d'orchestre : il ne code pas, mais rien ne se décide ni ne s'accepte sans lui. Claude code, propose et vérifie. Le tableau des cinq domaines (architecture logicielle, architecture de la base, confiance dans Claude Code, métriques générales, orchestration), avec l'outil de contrôle de chacun, est dans `CLAUDE.md` (« Règles de travail »).

Outils de contrôle qui manquent encore, chacun une étape à venir :

- ~~`docs/ARCHITECTURE.md`~~ fait le 10 déc. : décisions de Stéphane, cinq interdits, exceptions connues de la v4, garde-fou `tests/test_architecture.py` ;
- le tableau de bord : couverture des tests et liste des erreurs connues à créer ; tests, mesures v3 et coût Mistral existent déjà (METRIQUES.md, journal des analyses) ;
- ~~la vérification indépendante des résultats importants~~ faite le 10 déc. : `docs/VERIFICATIONS.md` (règles, registre, partie « Sans vérification »), n° 1 close ; comptée par le tableau de bord ;
- ~~la comparaison de `SCHEMA.md` à la vraie base~~ faite le 10 déc. : `couverture pg --comparer` compare la vraie base, en lecture seule, à une base jetable qui a reçu les mêmes migrations ; `SCHEMA.md` est comparé à la base jetable complète par les tests.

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

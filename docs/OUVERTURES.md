# Ouvertures possibles

*Des pistes que je n'ai pas construites, au 1er décembre 2026. Aucune n'est mesurée : ce document dit ce que chacune
apporterait, ce qu'elle risque, et comment je la mesurerais avant de la garder. Le reste à faire, dans l'ordre où je
le ferais, est dans [la démarche, section 8](DEMARCHE.md) et [le document de conception, § 6](CONCEPTION.md).*

Deux pistes ici : ce que des embeddings pourraient apporter, et des règles qui s'améliorent à partir des désaccords
entre mes deux méthodes. Elles partent du même constat : la lecture des clauses est sûre mais lente et chère (167 s et
8 centimes en médiane), la chaîne de règles rapide mais aussi fidèle que sa traduction, et une règle peut être bien
formée tout en disant moins que le contrat.

---

## 1. Les embeddings : trouver ce qui ressemble

Un embedding transforme un texte en vecteur ; deux textes proches par le sens ont des vecteurs proches. C'est un outil
pour **trouver ce qui ressemble**. Tout ce qui suit découle de cette phrase, y compris ce qu'il ne faut pas lui
demander.

### Ce que j'ai déjà fait, et ce que j'en ai appris

- **Une recherche hybride** (BM25 et embeddings, fusion RRF) servait ma toute première méthode, qui cherchait dans le
  contrat les passages liés au sinistre. Elle a été retirée avec cette méthode, le 18 novembre, quand les mesures ont
  tranché pour les règles ([démarche 7.36](DEMARCHE.md)). Les règles examinent toutes les garanties traduites : une
  exclusion ne peut pas être manquée parce qu'elle était mal classée par la recherche.
- **Une banque d'exemples de lecture** pour la chaîne de règles ([7.107, 7.108](DEMARCHE.md)) : `mistral-embed` donne
  un vecteur à chaque déclaration de mise au point, et la lecture reçoit les exemples les plus proches (similarité
  cosinus, seuil 0,85 calibré sur 2 701 paires, diversité par MMR, pas de base vectorielle : quelques centaines de
  vecteurs se comparent en Python). Gain mesuré chez A ; mais montrés à la première étape, le modèle les recopiait
  (des denrées ajoutées à un congélateur grillé). Ils ne servent plus qu'à l'étape vérifiée.

La leçon : un exemple proche aide le modèle à lire, mais il peut aussi lui souffler des faits que la déclaration ne
dit pas. Une piste par embeddings se juge sur ce qu'elle apporte **et** sur ce qu'elle fait inventer.

### Les pistes

| Piste | Ce qu'elle apporterait | Ce qu'elle risque | Comment je la mesurerais |
|---|---|---|---|
| **Renforcer la désignation** : proposer des chapitres proches de la déclaration, en plus de ceux du modèle et des règles | Moins de garanties oubliées, la cause de réponses perdues en 7.245 | Des chapitres de trop : plus de tokens, plus de clauses à juger, plus de « à préciser » | Sur un jeu neuf, la part des garanties attendues présentes au dossier, avec et sans ; puis les réponses, couverts à tort d'abord |
| **Retrouver la même clause d'un contrat à l'autre** (l'exclusion des parties communes, écrite autrement par chaque assureur) | Réemployer des règles et un vocabulaire déjà relus : la traduction d'un contrat nouveau irait plus vite | Deux clauses proches qui ne disent pas la même chose (un délai, une condition) : une règle réemployée à tort | Sur un contrat jamais traduit : la part des propositions acceptées telles quelles par le relecteur, et le temps de relecture |
| **Repérer les doublons du vocabulaire** : comparer la question d'une variable nouvelle à celles qui existent, avant de l'accepter | Un vocabulaire qui grandit moins vite ; aujourd'hui une variable sur sept serait fusionnable, et la relecture des doublons est manuelle ([7.140](DEMARCHE.md)) | Fusionner deux variables qui ne sont pas équivalentes pour le contrat | Le nombre de doublons trouvés sur les 70 variables propres, contre ma relecture manuelle |
| **Montrer des précédents au gestionnaire** : trois sinistres proches déjà traités, et leur décision | Une aide à la relecture, une cohérence entre gestionnaires | Recopier une décision sans relire le contrat : deux sinistres proches ne sont pas forcément couverts pareil | Avec des gestionnaires : le temps de relecture et l'accord avec la décision, avec et sans les précédents |
| **Surveiller la dérive** : comparer les déclarations reçues à celles des jeux de mesure | Savoir quand mes jeux ne représentent plus les vrais sinistres (ils avaient 13 % de dégâts des eaux contre 40 % dans la réalité) | Une alerte de trop, sans conséquence sur les réponses | Sur des déclarations réelles : la distance aux jeux, semaine par semaine, comme la dérive comparée chaque nuit dans SortirIA |

### Ce que je ne leur demanderais pas

- **Être la seule source du dossier.** L'exclusion qui décide ne ressemble pas à la déclaration : un vélo volé dans le
  hall relève des « parties communes du bâtiment ».
- **Trouver ce qui manque.** Une absence ne se trouve pas par similarité ; c'est le rôle des clauses attendues, écrites
  d'avance et vérifiées par une jointure.
- **Décider.** Ce qui se ressemble pour un vecteur n'est pas équivalent pour le contrat : un cadenas et une serrure de
  sûreté sont proches, et le contrat les sépare.

---

## 2. Des règles qui apprennent des désaccords

### L'idée

Les deux méthodes tournent sur chaque déclaration, et l'écran affiche déjà leur désaccord. Un désaccord montre où une
règle dit autre chose que le contrat. Exemple du vestiaire de tennis chez A : l'exclusion des casiers (2.10-a) est
traduite, mais attachée aux seules garanties vol, alors que le texte vise tout vol du contenu d'un casier ; les règles
répondaient « à préciser », la lecture des clauses « non couvert », citation à l'appui.

Si chaque désaccord devient une correction relue, les règles gagnent en fidélité avec le temps. Elles pourraient alors
répondre seules sur les garanties où elles ont fait leurs preuves, et l'appel cher, le jugement par Mistral Large, ne
servirait plus qu'aux cas difficiles.

### Pourquoi pas une mise à jour automatique

J'ai les preuves, dans ce projet même, qu'une règle ne doit pas entrer en service sans relecture ni mesure :

- **Une règle trop étroite passe tous les contrôles.** Chez C, les deux rédactions du modèle réduisaient les « objets
  de valeur » aux bijoux : une règle bien formée, qu'aucun contrôle ne voyait.
- **Une correction raisonnable peut casser autre chose.** La définition des valeurs de « auteur » passait les tests et
  trois bancs sur quatre, et faisait couvrir à tort un cas du jeu fermé six fois sur six ([7.166](DEMARCHE.md)).
- **Corriger sur les cas vus n'apprend rien.** Deux tours de corrections n'ont pas fait monter un jeu neuf ; c'est ce
  qui m'a fait changer d'hypothèse.
- **Le modèle rédige mal plusieurs articles d'un coup.** Le 24 novembre, neuf articles de B donnés ensemble : un échec
  et huit propositions arrêtées par les contrôles, avec 6 à 43 points bloquants chacune.
- **Ma propre relecture s'est trompée.** Deux biens exclus déclarés ensemble sont devenus « couverts » pendant une
  heure ; seule une comparaison des décisions avant et après, sur des faits tirés au hasard, l'a montré.

### La boucle que je construirais

1. **Une file des désaccords.** Chaque analyse où les deux méthodes divergent y entre, avec la clause citée par la
   lecture et la règle qui a conclu autrement.
2. **Mistral Large propose** la correction de la règle ou du vocabulaire, avec la phrase du contrat qui la justifie,
   mot pour mot. Une correction est une règle générale, pas un cas particulier.
3. **Le code contrôle** la proposition comme aujourd'hui (vocabulaire, citations, cohérence), puis la rejoue sur des
   milliers de faits tirés au hasard et liste les décisions qu'elle change.
4. **Un relecteur métier** valide ou refuse, en voyant le texte, la règle avant et après, et les décisions changées.
5. **Une mesure sur un jeu neuf** avant la mise en service, avec un critère écrit avant : pas plus de couverts à tort,
   puis pas plus de refus à tort, puis les réponses justes.

### Ce qu'elle économiserait, et ce qu'elle n'économiserait pas

- La lecture de la déclaration par Mistral Medium et Small reste nécessaire : les règles ont besoin de faits.
- Ce qui baisserait, c'est le jugement par Mistral Large, l'essentiel des 8 centimes et des 2 à 3 minutes.
- Une garantie ne passerait aux règles seules qu'après preuve : sur des cas neufs, la chaîne de règles fait encore
  4,7 couverts à tort sur 60 au jeu « cinq ». Le critère serait écrit par garantie, sur un jeu qui la contient assez
  souvent pour la juger.

### Comment je la mesurerais

Sur un contrat entièrement traduit (A ou B) : passer un jeu neuf, collecter les désaccords, faire relire les
corrections, puis passer un second jeu neuf. La boucle vaut quelque chose si, sur le second jeu, les désaccords
baissent sans que les couverts à tort de la chaîne de règles montent, et si le temps de relecture d'une correction
reste raisonnable pour un gestionnaire. Sinon, elle ne fait que déplacer le travail vers le relecteur.

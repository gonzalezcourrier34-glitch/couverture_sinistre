# Lecture pondérée des résultats (complément aux critères v3)

Écrite le 6 déc. 2026, à la demande de Stéphane, **pendant le tirage et avant toute annotation, tout passage d'outil
et tout calcul**. Elle ajoute une façon de lire les résultats ; elle ne change ni les critères v3
(`criteres_extraction_v3.md`, figés), ni les seuils, ni le protocole du tirage.

**Pourquoi.** Le tirage montre que les CG sont surtout faites de N2 (84 % des pages après 278 pages classées ;
`observations_tirage.md`). Les résultats par niveau, à 6 pages par niveau, disent comment un outil se comporte sur
chaque sorte de page ; ils ne disent pas ce qu'il donnerait sur une vraie CG, où N2 domine. La lecture pondérée le
dit.

## La règle
1. **Les poids** : la part de chaque niveau parmi **toutes les pages montrées** pendant le tirage (retenues et
   écartées), classées N1 à N4. Les réponses « rien à lire » et « scannée » ne comptent pas. Les poids sont calculés
   **une fois, à la fin du tirage**, à partir de `tirage.json`, et notés avant le calcul des résultats.
2. **Le résultat pondéré** d'une mesure = la somme, sur les niveaux, du poids du niveau × le résultat de ce niveau
   (tel que les critères v3 le calculent).
3. **Les mesures concernées** :
   - L (lettres), O (ordre), T (titres) : sur N1 à N4, avec les poids des quatre niveaux ;
   - G (grille) et C (cases) : sur N3 et N4 seulement (les seules pages à tableaux), avec leurs poids ramenés à leur
     somme (par exemple N3 1 % et N4 10 % deviennent 1/11 et 10/11).
   - Les comptes « rien rendu » et « mal rendu » sont pondérés de la même façon.
4. **Un niveau resté incomplet** (moins de 6 pages) garde son poids ; son résultat est marqué « peu de pages », et le
   résultat pondéré aussi s'il en dépend pour plus de 10 % de son poids.
5. **Un niveau sans aucune page retenue** : pas de résultat ; le résultat pondéré est calculé sur les autres niveaux
   (poids ramenés à leur somme) et la part du corpus non mesurée est écrite à côté.
6. **Les pages de schéma** (ajout du 6 déc. 2026, avant tout calcul, avec l'accord de Stéphane) : aucun niveau des
   critères ne couvre les schémas ; pendant le tirage, Stéphane a répondu N2 pour les premiers et N4 pour les suivants.
   Les pages listées dans `schemas.json` (6 pages, toutes de F, aucune retenue) **sortent de leur niveau** : elles ne
   comptent ni dans le poids de N2 ni dans celui de N4, et forment une part à elles, rendue à côté sous le nom
   « schéma, non mesuré ».
7. **Pas de seuil pondéré.** Les seuils restent ceux des critères v3, par niveau. Le résultat pondéré est rendu
   **à côté** des résultats par niveau, jamais à leur place, pour chaque outil (M1, M1-max, M2, M3).

## Ce qu'elle ne fait pas
- Elle ne pondère pas par le **risque** (une erreur sur un plafond coûte plus qu'une erreur dans un paragraphe) : ce
  serait une autre règle, à écrire avant une mesure future (`observations_tirage.md`, piste 3).
- Elle ne corrige pas le hasard de l'échantillon : avec 6 pages par niveau, un résultat pondéré reste une indication,
  pas une estimation fine.

# Écritures acceptées pour les symboles (précision 15 d'annotation)

Écrit le 9 déc. 2026, **après l'annotation et avant tout passage d'outil** : aucune sortie d'outil n'a été vue sur
les 21 pages. Annoncé par la précision 15 (`annotation_precisions.md`). Il complète la partie « Normalisation » des
critères v3 (`criteres_extraction_v3.md`, figés) pour les seuls symboles, sans changer le reste.

**Ce qui est en jeu.** Dans la vérité, un symbole est noté par un mot entre crochets. Les symboles n'apparaissent
que dans des cases de tableau : **3 cases tirées sur 64**, toutes de F-13, toutes `[coche]` seule. Aucune ligne,
aucun titre, aucun en-tête n'en contient.

## La règle
1. **Où** : seulement pour la mesure C, et seulement quand le texte **de la vérité** pour ce champ contient un mot
   entre crochets. On compare alors le texte rendu par l'outil pour la case (celle qu'on trouve par ses en-têtes,
   comme le disent les critères) à ce texte de la vérité. Partout ailleurs (autres cases, en-têtes, L, O, T), rien
   n'est remplacé : sans cette limite, la puce « • » d'une case en liste serait prise pour un rond.
2. **Quand** : **avant** la normalisation des critères. Sans cela, un rond « ● » rendu en début de case serait
   retiré comme une puce.
3. **Comment** : chaque écriture acceptée, rendue par l'outil **comme un mot à part** (en début ou en fin de case,
   ou entourée d'espaces), est remplacée par le mot entre crochets. « ✔ si RP » devient `[coche] si RP`. Une
   écriture collée à des lettres ou à des chiffres n'est pas remplacée (« 1-2 » reste « 1-2 »).
4. **Rien d'autre n'est accepté.** En particulier :
   - un caractère de la **zone privée d'Unicode** (U+E000 à U+F8FF, comme les glyphes d'une police à symboles
     extraits tels quels) n'est pas accepté : la case est **mal rendue** ;
   - une case rendue vide à la place d'un symbole est **rien rendu** ;
   - un symbole d'une autre forme (une croix pour une coche) est **mal rendu**.
5. **Une seule correspondance par écriture** : aucune écriture n'est acceptée pour deux mots, pour qu'un outil ne
   puisse pas avoir juste par hasard.

## Les écritures acceptées

| Mot | Symbole vu | Écritures acceptées (point de code Unicode) |
|---|---|---|
| `[coche]` | ✔ | ✔ (U+2714), ✓ (U+2713), √ (U+221A), ☑ (U+2611), ✅ (U+2705), 🗸 (U+1F5F8) ; `\checkmark`, `$\checkmark$` (écriture LaTeX) |
| `[rectangle]` | petit rectangle creux | ▭ (U+25AD), ▯ (U+25AF), □ (U+25A1), ▢ (U+25A2), ☐ (U+2610) |
| `[rond]` | ● | ● (U+25CF), ⬤ (U+2B24), ⚫ (U+26AB), • (U+2022), ∙ (U+2219), ◉ (U+25C9) ; `\bullet`, `$\bullet$` |
| `[triangle]` | ▲ | ▲ (U+25B2), ▴ (U+25B4), △ (U+25B3), ▵ (U+25B5), ⏶ (U+23F6) ; `\blacktriangle`, `$\blacktriangle$`, `$\triangle$` |
| `[barre]` | ▬ | ▬ (U+25AC), ━ (U+2501), ─ (U+2500), — (U+2014), – (U+2013), - (U+002D), ■ (U+25A0) |

Choix faits et leurs raisons :
- **On accepte les formes voisines** (coche fine ou épaisse, rond plein de toute taille) : ce qui compte est que la
  case dise la même chose, et la légende de la page fait de chaque forme un sens (compris, en option, non couvert).
- **`[rectangle]` (creux) et `[barre]` (pleine) ne partagent aucune écriture** : sur F-13 le rectangle creux et sur
  G-5 la barre pleine sont deux symboles distincts. Le carré plein ■ va à la barre (symbole plein) ; les formes
  creuses vont au rectangle.
- **Le tiret simple « - » est accepté pour `[barre]` seulement comme mot à part** (règle 3) : une case qui ne
  contient qu'un tiret dit « non couvert », comme la barre. Les trois tirets (-, –, —) sont la façon ordinaire
  d'écrire une barre en texte.
- **Le point « • » est accepté pour `[rond]`** : c'est la façon ordinaire d'écrire un rond plein en texte.

## Puces et retours à la ligne dans une case (ajout du même jour, avant le verrou)
**Pourquoi.** Dans la vérité, toutes les cases tirées sont écrites sur une seule ligne, sans puce, même quand la case
est une liste sur l'image (précision 9 : une puce ne se recopie pas). Un outil rendra souvent une telle case avec des
retours à la ligne et des puces (« • a ↵ • b »). Les critères ne retirent une puce qu'en début de ligne et ne disent
rien des retours à la ligne : une case aux mots justes serait comptée fausse pour sa seule façon d'écrire une liste.

**La règle**, pour la mesure C seulement, appliquée **des deux côtés** (vérité et outil), avant la normalisation des
critères :
1. un retour à la ligne dans une case devient une espace ;
2. une puce (• ● ▪ ◦ ‣ ⁃ ∙ · - – — *) en début de case ou entourée d'espaces est retirée ;
3. elle ne s'applique **pas** aux cases dont la vérité contient un mot entre crochets : là, seule la règle des
   symboles ci-dessus joue (sinon un « ● » rendu pour `[rond]`, ou un « – » rendu pour `[barre]`, serait effacé).

Appliquée des deux côtés, elle ne rend pas juste une case aux mots faux ; elle empêche seulement qu'une façon d'écrire
une liste fasse échouer la case. Décidé par Stéphane le 9 déc. 2026, avant le verrou et avant tout passage d'outil.

## Une fois écrit
Ce fichier ne change plus. Son empreinte SHA-256 est notée avec le verrou définitif de la vérité, avant le premier
passage d'un outil. Le script de calcul lit le tableau ci-dessus tel quel.

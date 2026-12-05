"""Vérification du seuil GriTS-Top (critères v3, G) sur des grilles d'essai écrites à la main, sans texte de CG.
GriTS d'après Smock, Pesala, Abraham, « GriTS: Grid table similarity metric for table structure recognition »
(ICDAR 2023), et son code de référence (table-transformer, grits.py) : alignement factorisé des rangées puis des
colonnes (2D-MSS approché), récompense = IoU des étendues relatives des cases (GriTS-Top).
Usage : python grits_essai.py"""


def grille_top(cases, n_rang, n_col):
    """Chaque position (r, c) reçoit l'étendue relative de la case qui la couvre : [c0-c, r0-r, c1-c, r1-r]
    (bornes de fin exclues). `cases` : liste de (r0, c0, r1, c1), fins exclues."""
    g = [[None] * n_col for _ in range(n_rang)]
    for r0, c0, r1, c1 in cases:
        for r in range(r0, r1):
            for c in range(c0, c1):
                assert g[r][c] is None, "deux cases se chevauchent"
                g[r][c] = [c0 - c, r0 - r, c1 - c, r1 - r]
    assert all(v is not None for ligne in g for v in ligne), "position non couverte"
    return g


def iou(a, b):
    lx, ly = max(a[0], b[0]), max(a[1], b[1])
    hx, hy = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, hx - lx) * max(0, hy - ly)
    aire = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / aire if aire else 0.0


def aligner(n, m, recompense):
    """Alignement 1D monotone maximisant la somme des récompenses (sans pénalité de trou) ; rend les paires."""
    s = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s[i][j] = max(s[i - 1][j], s[i][j - 1], s[i - 1][j - 1] + recompense(i - 1, j - 1))
    paires, i, j = [], n, m
    while i > 0 and j > 0:
        if s[i][j] == s[i - 1][j - 1] + recompense(i - 1, j - 1):
            paires.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif s[i][j] == s[i - 1][j]:
            i -= 1
        else:
            j -= 1
    return paires[::-1]


def grits_top(vraie, rendue):
    A, B = vraie, rendue
    na, ma, nb, mb = len(A), len(A[0]), len(B), len(B[0])

    def rangees(i, j):
        return sum(iou(A[i][x], B[j][y]) for x, y in aligner(ma, mb, lambda x, y: iou(A[i][x], B[j][y])))

    def colonnes(x, y):
        return sum(iou(A[i][x], B[j][y]) for i, j in aligner(na, nb, lambda i, j: iou(A[i][x], B[j][y])))

    pr = aligner(na, nb, rangees)
    pc = aligner(ma, mb, colonnes)
    score = sum(iou(A[i][x], B[j][y]) for i, j in pr for x, y in pc)
    return 2 * score / (na * ma + nb * mb)


def simples(n_rang, n_col, sauf=()):
    """Toutes les cases 1 × 1, sauf les positions couvertes par les cases fusionnées `sauf`."""
    pris = {(r, c) for r0, c0, r1, c1 in sauf for r in range(r0, r1) for c in range(c0, c1)}
    return list(sauf) + [(r, c, r + 1, c + 1) for r in range(n_rang) for c in range(n_col) if (r, c) not in pris]


# La grille vraie : 5 rangées × 6 colonnes, comme un tableau de garanties ; deux cases fusionnées :
# en-tête d'une formule sur 2 colonnes (rangée 0, colonnes 4-5), une garantie sur 2 rangées (rangées 3-4, colonne 0).
FUSIONS = [(0, 4, 1, 6), (3, 0, 5, 1)]
VRAIE = grille_top(simples(5, 6, FUSIONS), 5, 6)

ESSAIS = {
    "1. copie exacte (doit donner 1)": (grille_top(simples(5, 6, FUSIONS), 5, 6), "= 1"),
    "2. une case fusionnée ratée : l'en-tête sur 2 colonnes rendu en 2 cases (doit passer)":
        (grille_top(simples(5, 6, [(3, 0, 5, 1)]), 5, 6), ">= 0,95"),
    "3. une rangée décalée : la frontière entre les rangées 1 et 2 est perdue, les deux n'en font qu'une (doit échouer)":
        (grille_top(simples(4, 6, [(0, 4, 1, 6), (2, 0, 4, 1)]), 4, 6), "< 0,95"),
    "3 bis. une rangée décalée : la garantie sur 2 rangées est rendue une rangée trop haut (doit échouer)":
        (grille_top(simples(5, 6, [(0, 4, 1, 6), (2, 0, 4, 1)]), 5, 6), "< 0,95"),
}

SEUIL = 0.95
for nom, (rendue, attendu) in ESSAIS.items():
    v = grits_top(VRAIE, rendue)
    ok = {"= 1": abs(v - 1) < 1e-9, ">= 0,95": v >= SEUIL, "< 0,95": v < SEUIL}[attendu]
    print(f"{nom}\n   GriTS-Top = {v:.3f} (attendu {attendu}) -> {'conforme' if ok else 'NON CONFORME'}")

# Hors des 3 essais prévus, pour situer le seuil : la même erreur que l'essai 2 sur une case plus large.
print("\nPour situer le seuil (hors critère) :")
for largeur in (2, 3, 6):
    vraie = grille_top(simples(5, 6, [(0, 6 - largeur, 1, 6)]), 5, 6)
    v = grits_top(vraie, grille_top(simples(5, 6), 5, 6))
    print(f"   case d'en-tête sur {largeur} colonnes rendue en {largeur} cases : GriTS-Top = {v:.3f}")

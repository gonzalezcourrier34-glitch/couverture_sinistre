"""La couche document de la base PostgreSQL (bdd/SCHEMA.md, « Couche 1 : document ») : un PDF lu, tel quel.

    modele.py   la forme d'une lecture en mémoire (pages, blocs, lignes, segments, cellules), sans outil ni base
    controle.py contrôle une lecture avant tout enregistrement : anomalies (refus) et signalements (affichés)
    enregistrement.py   écrit une lecture contrôlée, en une transaction (document compris) ; retient une lecture
                        (journal `activation`)

Un lecteur (choisi par l'évaluation de la phase 1) produit une lecture en mémoire ; l'enregistrement la contrôle, puis
l'écrit dans la base, en entier ou pas du tout.
"""

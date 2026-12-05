from pathlib import Path

p = Path("bdd/SCHEMA.md")
t = p.read_text(encoding="utf-8")


def rep(old, new):
    global t
    assert t.count(old) == 1, old
    t = t.replace(old, new)


rep('''    **L'outil payant.** Seules les pages qui ont un bloc à reconnaître sont envoyées à Mistral OCR, en entier (son prix se compte par page) ; on ne garde que les blocs qu'il rend dans les zones à reconnaître, le reste de la page étant lu en natif. Avant tout envoi, une estimation du coût est annoncée et l'accord de Stéphane attendu. Chaque réponse est gardée : on ne paie jamais deux fois la même page.''',
    '''    **Les outils de reconnaissance, en cascade.** Le texte visible est lu par PyMuPDF. Un bloc à reconnaître est lu, en local, par PaddleOCR-VL (gratuit). Une fois le site déployé, s'il faut lire tout de suite un PDF déposé, il est lu par Mistral OCR, payé à la page : pour un faible volume, c'est moins cher que de louer une carte graphique en permanence. Avant tout envoi à Mistral, on annonce une estimation du coût et on attend l'accord de Stéphane ; chaque réponse est gardée, pour ne jamais payer deux fois la même page.

    Une page qui a un bloc à reconnaître est donnée en entier à l'outil de reconnaissance (Mistral OCR compte son prix par page) ; on ne garde que les blocs qu'il rend dans les zones à reconnaître, le reste de la page étant lu en natif.''')
rep('''celui du PDF C est mauvais (« C o n diti o n s »), et ces pages sont reconnues par Mistral OCR.''',
    '''celui du PDF C est mauvais (« C o n diti o n s »), et ces pages sont reconnues par l'outil de reconnaissance.''')
rep('''L'outil de reconnaissance (Mistral OCR) rend le texte et un rectangle par paragraphe, pas par ligne.''',
    '''Un outil de reconnaissance comme Mistral OCR ou PaddleOCR-VL rend le texte et un rectangle par bloc (paragraphe, titre…), pas par ligne.''')
p.write_text(t, encoding="utf-8", newline="\n")

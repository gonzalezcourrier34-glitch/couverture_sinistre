"""Suite des corrections après coup : M1 sur D-20 (0 trouvé) et grilles de la Page 12."""
import json, sys
S = sys.argv[1] + "/structure/corrections.json"
c = json.load(open(S, encoding="utf-8"))
ap = c["apres_coup"]
ap["trouves"]["Page 12 · Lecture B"] = 0
ap["grilles"] = {"Page 12 · Lecture A": {"4": "juste", "5": "juste"},
                 "Page 12 · Lecture B": {"4": "fusionne"}}
ap["notes"]["Page 12 · Lecture B"] = ("D-20, M1 : un seul bloc tableau qui couvre les deux tableaux : 0 trouvé, grille "
                                      "« fusionne » (deux tableaux réunis), comptée fausse (réponse de Stéphane).")
ap["notes"]["Page 12 · Lecture A (grilles)"] = "D-20, M2 : les deux grilles marquées « coupé » sont deux vrais tableaux : justes."
json.dump(c, open(S, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

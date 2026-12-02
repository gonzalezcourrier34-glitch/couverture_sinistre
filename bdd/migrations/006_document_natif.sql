-- 006 : d'où vient le fichier (bdd/SCHEMA.md, « Table `document` », décision 27 : PDF natifs seulement).
-- Lus dans le fichier : ils aident à juger qu'un PDF est natif. On ne stocke ni auteur, ni titre, ni sujet,
-- ni mots-clés. Contrôlé par le code d'insertion : une valeur vide ou faite d'espaces est enregistrée NULL.
ALTER TABLE document
    ADD COLUMN producteur text CHECK (producteur ~ '\S'),           -- logiciel qui a fabriqué le PDF, facultatif
    ADD COLUMN createur   text CHECK (createur ~ '\S'),             -- logiciel du document d'origine, facultatif
    ADD COLUMN chiffre    boolean NOT NULL DEFAULT false;           -- le PDF est protégé (chiffré)

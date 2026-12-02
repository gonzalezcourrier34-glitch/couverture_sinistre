-- 007 : chaque bloc dit quel outil l'a lu et d'où vient son texte (bdd/SCHEMA.md, « Table `bloc` », décision 28 :
-- tous les types de PDF, lecture en deux passes, un outil par bloc).
ALTER TABLE bloc
    ADD COLUMN outil         text CHECK (outil ~ '\S'),                 -- l'outil qui a lu le bloc (2e passe)
    ADD COLUMN version_outil text CHECK (version_outil ~ '\S'),
    ADD COLUMN source_texte  text CHECK (source_texte IN ('natif', 'invisible', 'reconnu'));

-- Les blocs déjà enregistrés ont été lus par l'outil de leur lecture, dans le texte natif du PDF (décision 27).
UPDATE bloc b
   SET outil = l.outil,
       version_outil = l.version_outil,
       source_texte = CASE WHEN b.type_bloc = 'image' THEN NULL ELSE 'natif' END
  FROM page p JOIN lecture l ON l.id = p.lecture_id
 WHERE p.id = b.page_id;

ALTER TABLE bloc
    ALTER COLUMN outil SET NOT NULL,
    ALTER COLUMN version_outil SET NOT NULL,
    -- Une image n'a pas de source de texte ; tout autre bloc en a une.
    ADD CONSTRAINT bloc_source_selon_type CHECK ((type_bloc = 'image') = (source_texte IS NULL));

-- Exécuté par l'image PostgreSQL au premier démarrage seulement (volume pgdata vide).
-- Active pgvector dans la base « couverture ». Sans effet si l'extension existe déjà.
CREATE EXTENSION IF NOT EXISTS vector;

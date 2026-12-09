
ALTER TABLE matches
ADD COLUMN external_id TEXT;

ALTER TABLE matches
ADD COLUMN status TEXT NOT NULL DEFAULT 'finished';

ALTER TABLE matches
ADD COLUMN updated_at TEXT;

UPDATE matches
SET updated_at = CURRENT_TIMESTAMP;

CREATE UNIQUE INDEX idx_matches_external_id
ON matches(external_id);

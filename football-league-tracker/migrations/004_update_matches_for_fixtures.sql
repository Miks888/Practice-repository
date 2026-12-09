
CREATE TABLE matches_new (
    id INTEGER PRIMARY KEY,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    home_goals INTEGER CHECK (home_goals >= 0),
    away_goals INTEGER CHECK (away_goals >= 0),
    external_id TEXT,
    status TEXT NOT NULL DEFAULT 'finished',
    match_date TEXT,
    updated_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (home_team <> away_team),

    FOREIGN KEY (home_team) REFERENCES teams(name),
    FOREIGN KEY (away_team) REFERENCES teams(name)
);

INSERT INTO matches_new (
    id,
    home_team,
    away_team,
    home_goals,
    away_goals,
    external_id,
    status,
    updated_at,
    created_at
)
SELECT
    id,
    home_team,
    away_team,
    home_goals,
    away_goals,
    external_id,
    status,
    updated_at,
    created_at
FROM matches;

DROP TABLE matches;

ALTER TABLE matches_new RENAME TO matches;

CREATE UNIQUE INDEX idx_matches_external_id
ON matches(external_id);

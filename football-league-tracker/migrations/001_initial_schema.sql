CREATE TABLE teams (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE matches (
    id INTEGER PRIMARY KEY,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    home_goals INTEGER NOT NULL CHECK (home_goals >= 0),
    away_goals INTEGER NOT NULL CHECK (away_goals >= 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (home_team <> away_team),
    FOREIGN KEY (home_team) REFERENCES teams(name),
    FOREIGN KEY (away_team) REFERENCES teams(name)
);

CREATE TABLE app_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

INSERT INTO teams (name) VALUES
    ('Barcelona'),
    ('Real Madrid'),
    ('Atletico Madrid'),
    ('Athletic Club'),
    ('Real Sociedad'),
    ('Villarreal'),
    ('Real Betis'),
    ('Sevilla'),
    ('Valencia'),
    ('Girona'),
    ('Getafe'),
    ('Osasuna'),
    ('Celta Vigo'),
    ('Mallorca'),
    ('Rayo Vallecano'),
    ('Las Palmas'),
    ('Espanyol'),
    ('Leganes'),
    ('Real Valladolid'),
    ('Alaves');

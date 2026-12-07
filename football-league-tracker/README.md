# La Liga Football League Tracker

A Python desktop application for recording football match results and calculating league standings.

## Features

- Display a league table for 20 teams.
- Record home and away match results.
- Validate match scores and prevent teams from playing against themselves.
- Calculate played matches, wins, draws, losses, goals scored, goals conceded, goal difference, and points.
- Sort the table by points, goal difference, and goals scored.
- Store match results in a local SQLite database.
- Apply numbered SQL database migrations automatically when the application starts.
- Import existing `matches.json` data once, if that file exists.

## Requirements

- Python 3.10 or newer
- Tkinter (usually included with standard Python installations)
- SQLite (included with Python)

No third-party Python packages are required.

## How to Run

Open a terminal in the project folder and run:

```bash
python main.py
```

## Database and migrations

The application creates `matches.db` in the project folder on first launch.

SQL migration files are stored in the `migrations/` folder. Each migration is applied once and recorded in the `schema_migrations` table. To change the database structure in the future, add a new numbered SQL file; do not edit a migration that has already been applied.

If `matches.json` exists on first launch, its match results are imported into SQLite once. The import is recorded in `app_metadata`, so it will not be repeated on later launches. Keep a backup of the JSON file until you have confirmed that the imported results are present in the application.

## Project structure

```text
football-league-tracker/
├── main.py
├── database.py
├── matches.db              # created automatically
├── app.log                 # created automatically
├── migrations/
│   └── 001_initial_schema.sql
├── tests/
│   └── test_standings.py
├── .gitignore
└── README.md
```

## Scoring Rules

- Win: 3 points
- Draw: 1 point per team
- Loss: 0 points

## Project Status

This is an educational project. The initial team list is a demonstration list and may not match the current La Liga season.

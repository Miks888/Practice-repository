import json
import logging
import sqlite3
from pathlib import Path


LOGGER = logging.getLogger(__name__)

DEFAULT_TEAMS = [
    "Barcelona", "Real Madrid", "Atletico Madrid", "Athletic Club",
    "Real Sociedad", "Villarreal", "Real Betis", "Sevilla", "Valencia",
    "Girona", "Getafe", "Osasuna", "Celta Vigo", "Mallorca",
    "Rayo Vallecano", "Las Palmas", "Espanyol", "Leganes",
    "Real Valladolid", "Alaves",
]


class Database:
    """SQLite data access and versioned SQL migration management."""

    def __init__(self, database_path: Path, legacy_json_path: Path | None = None):
        self.database_path = Path(database_path)
        self.legacy_json_path = Path(legacy_json_path) if legacy_json_path else None
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

        self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")

        self.run_migrations()
        if self.legacy_json_path:
            self.import_legacy_json_once(self.legacy_json_path)

    def run_migrations(self):
        """Apply each numbered SQL migration once, in filename order."""
        migrations_dir = Path(__file__).with_name("migrations")
        with self.connection:
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

            for migration_file in sorted(migrations_dir.glob("[0-9][0-9][0-9]_*.sql")):
                version = migration_file.name
                already_applied = self.connection.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = ?",
                    (version,),
                ).fetchone()

                if already_applied:
                    continue

                sql = migration_file.read_text(encoding="utf-8")
                self.connection.executescript(sql)
                self.connection.execute(
                    "INSERT INTO schema_migrations (version) VALUES (?)",
                    (version,),
                )
                LOGGER.info("Applied database migration: %s", version)

    def import_legacy_json_once(self, json_path: Path):
        """Import old matches.json data once, without overwriting SQLite data."""
        with self.connection:
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS app_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            imported = self.connection.execute(
                "SELECT value FROM app_metadata WHERE key = 'legacy_json_imported'"
            ).fetchone()
            if imported:
                return

            if json_path.exists():
                try:
                    data = json.loads(json_path.read_text(encoding="utf-8"))
                    if not isinstance(data, list):
                        raise ValueError("JSON root must be a list.")

                    for match in data:
                        if not isinstance(match, dict):
                            raise ValueError("A match entry is not an object.")

                        home = match.get("home")
                        away = match.get("away")
                        home_goals = match.get("home_goals")
                        away_goals = match.get("away_goals")

                        valid_teams = {team for team in DEFAULT_TEAMS}
                        if home not in valid_teams or away not in valid_teams:
                            raise ValueError("A match contains an unknown team.")
                        if home == away:
                            raise ValueError("A team cannot play against itself.")
                        if (
                            type(home_goals) is not int or type(away_goals) is not int
                            or home_goals < 0 or away_goals < 0
                        ):
                            raise ValueError("A match contains an invalid score.")

                        self.connection.execute(
                            """INSERT INTO matches
                               (home_team, away_team, home_goals, away_goals)
                               VALUES (?, ?, ?, ?)""",
                            (home, away, home_goals, away_goals),
                        )
                    LOGGER.info("Imported %d matches from %s", len(data), json_path)
                except (OSError, json.JSONDecodeError, ValueError, sqlite3.Error):
                    LOGGER.exception("Could not import legacy JSON data.")
                    raise

            self.connection.execute(
                """INSERT INTO app_metadata (key, value)
                   VALUES ('legacy_json_imported', 'true')"""
            )

    def get_teams(self):
        rows = self.connection.execute(
            "SELECT name FROM teams ORDER BY name"
        ).fetchall()
        # Keep the original display order used by the application.
        names = {row["name"] for row in rows}
        return [team for team in DEFAULT_TEAMS if team in names]

    def get_matches(self):
        rows = self.connection.execute("""
            SELECT home_team, away_team, home_goals, away_goals
            FROM matches
            ORDER BY id
        """).fetchall()
        return [
            {
                "home": row["home_team"],
                "away": row["away_team"],
                "home_goals": row["home_goals"],
                "away_goals": row["away_goals"],
            }
            for row in rows
        ]

    def add_match(self, home, away, home_goals, away_goals):
        with self.connection:
            self.connection.execute(
                """INSERT INTO matches
                   (home_team, away_team, home_goals, away_goals)
                   VALUES (?, ?, ?, ?)""",
                (home, away, home_goals, away_goals),
            )

    
    def create_scenario(self, name, copy_real=False):
        """Create a scenario, optionally copying finished real matches."""
        name = name.strip()

        if not name:
            raise ValueError("Scenario name cannot be empty.")

        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO scenarios (name) VALUES (?)",
                (name,),
            )
            scenario_id = cursor.lastrowid

            if copy_real:
                self.connection.execute("""
                    INSERT INTO scenario_matches (
                        scenario_id,
                        home_team,
                        away_team,
                        home_goals,
                        away_goals
                    )
                    SELECT ?, home_team, away_team,
                           home_goals, away_goals
                    FROM matches
                    WHERE status = 'finished'
                """, (scenario_id,))

        return scenario_id

    def get_scenarios(self):
        """Return all saved scenarios."""
        rows = self.connection.execute("""
            SELECT id, name, created_at, updated_at
            FROM scenarios
            ORDER BY created_at DESC, id DESC
        """).fetchall()

        return [
            {
                "id": row["id"],
                "name": row["name"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def get_scenario_matches(self, scenario_id):
        """Return matches belonging to one scenario."""
        rows = self.connection.execute("""
            SELECT home_team, away_team, home_goals, away_goals
            FROM scenario_matches
            WHERE scenario_id = ?
            ORDER BY id
        """, (scenario_id,)).fetchall()

        return [
            {
                "home": row["home_team"],
                "away": row["away_team"],
                "home_goals": row["home_goals"],
                "away_goals": row["away_goals"],
            }
            for row in rows
        ]

    
    def get_scenario_matches_with_ids(self, scenario_id):
        """Return scenario matches including their database IDs."""
        rows = self.connection.execute("""
            SELECT id, home_team, away_team, home_goals, away_goals
            FROM scenario_matches
            WHERE scenario_id = ?
            ORDER BY id
        """, (scenario_id,)).fetchall()

        return [
            {
                "id": row["id"],
                "home": row["home_team"],
                "away": row["away_team"],
                "home_goals": row["home_goals"],
                "away_goals": row["away_goals"],
            }
            for row in rows
        ]

    def update_scenario_match(
        self, match_id, scenario_id, home, away,
        home_goals, away_goals
    ):
        """Update a match belonging to a scenario."""
        with self.connection:
            cursor = self.connection.execute("""
                UPDATE scenario_matches
                SET home_team = ?,
                    away_team = ?,
                    home_goals = ?,
                    away_goals = ?
                WHERE id = ? AND scenario_id = ?
            """, (
                home, away, home_goals, away_goals,
                match_id, scenario_id,
            ))

            if cursor.rowcount == 0:
                raise ValueError("Scenario match was not found.")

            self.connection.execute("""
                UPDATE scenarios
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (scenario_id,))

    def delete_scenario_match(self, match_id, scenario_id):
        """Delete one match from a scenario."""
        with self.connection:
            cursor = self.connection.execute("""
                DELETE FROM scenario_matches
                WHERE id = ? AND scenario_id = ?
            """, (match_id, scenario_id))

            if cursor.rowcount == 0:
                raise ValueError("Scenario match was not found.")

            self.connection.execute("""
                UPDATE scenarios
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (scenario_id,))


    def add_scenario_match(
        self, scenario_id, home, away, home_goals, away_goals
    ):
        """Add a hypothetical match to a scenario."""
        with self.connection:
            self.connection.execute("""
                INSERT INTO scenario_matches (
                    scenario_id,
                    home_team,
                    away_team,
                    home_goals,
                    away_goals
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                scenario_id,
                home,
                away,
                home_goals,
                away_goals,
            ))

            self.connection.execute("""
                UPDATE scenarios
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (scenario_id,))

    def delete_scenario(self, scenario_id):
        """Delete a scenario and its matches."""
        with self.connection:
            self.connection.execute(
                "DELETE FROM scenarios WHERE id = ?",
                (scenario_id,),
            )


    def close(self):
        self.connection.close()

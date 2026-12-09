
import json
import logging
import sqlite3
from pathlib import Path


LOGGER = logging.getLogger(__name__)

DEFAULT_TEAMS = [
    "Barcelona", "Real Madrid", "Atletico Madrid", "Athletic Club",
    "Real Sociedad", "Villarreal", "Real Betis", "Sevilla", "Valencia",
    "Girona", "Getafe", "Osasuna", "Celta Vigo", "Mallorca",
    "Rayo Vallecano", "Espanyol", "Alaves",
]


class Database:
    """SQLite data access and versioned SQL migration management."""

    def __init__(self, database_path: Path, legacy_json_path: Path | None = None):
        self.database_path = Path(database_path)
        self.legacy_json_path = (
            Path(legacy_json_path) if legacy_json_path else None
        )

        self.database_path.parent.mkdir(parents=True, exist_ok=True)

        self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")

        self.run_migrations()

        if self.legacy_json_path:
            self.import_legacy_json_once(self.legacy_json_path)

    # ---------------------------------------------------------
    # DATABASE MIGRATIONS
    # ---------------------------------------------------------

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

        for migration_file in sorted(
            migrations_dir.glob("[0-9][0-9][0-9]_*.sql")
        ):
            version = migration_file.name

            already_applied = self.connection.execute(
                "SELECT 1 FROM schema_migrations WHERE version = ?",
                (version,),
            ).fetchone()

            if already_applied:
                continue

            sql = migration_file.read_text(encoding="utf-8")

            try:
                self.connection.executescript(sql)

                with self.connection:
                    self.connection.execute(
                        "INSERT INTO schema_migrations (version) VALUES (?)",
                        (version,),
                    )

                LOGGER.info("Applied database migration: %s", version)

            except sqlite3.Error:
                LOGGER.exception(
                    "Failed to apply database migration: %s", version
                )
                raise

    # ---------------------------------------------------------
    # LEGACY JSON IMPORT
    # ---------------------------------------------------------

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
                """
                SELECT value
                FROM app_metadata
                WHERE key = 'legacy_json_imported'
                """
            ).fetchone()

            if imported:
                return

            if json_path.exists():
                try:
                    data = json.loads(
                        json_path.read_text(encoding="utf-8")
                    )

                    if not isinstance(data, list):
                        raise ValueError("JSON root must be a list.")

                    valid_teams = set(self.get_teams())

                    for match in data:
                        if not isinstance(match, dict):
                            raise ValueError(
                                "A match entry is not an object."
                            )

                        home = match.get("home")
                        away = match.get("away")
                        home_goals = match.get("home_goals")
                        away_goals = match.get("away_goals")

                        if home not in valid_teams or away not in valid_teams:
                            raise ValueError(
                                "A match contains an unknown team."
                            )

                        if home == away:
                            raise ValueError(
                                "A team cannot play against itself."
                            )

                        if (
                            type(home_goals) is not int
                            or type(away_goals) is not int
                            or home_goals < 0
                            or away_goals < 0
                        ):
                            raise ValueError(
                                "A match contains an invalid score."
                            )

                        self.connection.execute(
                            """
                            INSERT INTO matches (
                                home_team,
                                away_team,
                                home_goals,
                                away_goals,
                                status
                            )
                            VALUES (?, ?, ?, ?, 'finished')
                            """,
                            (home, away, home_goals, away_goals),
                        )

                    LOGGER.info(
                        "Imported %d matches from %s",
                        len(data),
                        json_path,
                    )

                except (
                    OSError,
                    json.JSONDecodeError,
                    ValueError,
                    sqlite3.Error,
                ):
                    LOGGER.exception("Could not import legacy JSON data.")
                    raise

            self.connection.execute(
                """
                INSERT INTO app_metadata (key, value)
                VALUES ('legacy_json_imported', 'true')
                """
            )

    # ---------------------------------------------------------
    # TEAMS
    # ---------------------------------------------------------

    def get_teams(self):
        """Return all database teams, keeping the familiar display order."""

        # Once API fixtures have been imported, show only the teams in that
        # competition season. Before the first sync, retain the offline defaults.
        api_rows = self.connection.execute("""
            SELECT DISTINCT home_team AS name FROM matches WHERE external_id IS NOT NULL
            UNION
            SELECT DISTINCT away_team AS name FROM matches WHERE external_id IS NOT NULL
            ORDER BY name
        """).fetchall()
        if api_rows:
            return [row["name"] for row in api_rows]

        rows = self.connection.execute("SELECT name FROM teams").fetchall()
        names = {row["name"] for row in rows}
        preferred = [team for team in DEFAULT_TEAMS if team in names]
        additional = sorted(names - set(preferred))
        return preferred + additional

    def upsert_api_team(self, name):
        """Add a team received from the API if it does not exist."""

        if not name or not isinstance(name, str):
            raise ValueError("Invalid team name.")

        with self.connection:
            self.connection.execute(
                "INSERT OR IGNORE INTO teams (name) VALUES (?)",
                (name.strip(),),
            )

    # ---------------------------------------------------------
    # REAL LEAGUE MATCHES
    # ---------------------------------------------------------

    def get_matches(self):
        """Return only finished real matches for standings calculation."""

        rows = self.connection.execute("""
            SELECT home_team, away_team, home_goals, away_goals
            FROM matches
            WHERE LOWER(status) = 'finished'
              AND home_goals IS NOT NULL
              AND away_goals IS NOT NULL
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

    def get_all_matches(self):
        """Return all real matches, including upcoming fixtures."""

        rows = self.connection.execute("""
            SELECT
                id,
                home_team,
                away_team,
                home_goals,
                away_goals,
                external_id,
                status,
                match_date
            FROM matches
            ORDER BY match_date, id
        """).fetchall()

        return [
            {
                "id": row["id"],
                "home": row["home_team"],
                "away": row["away_team"],
                "home_goals": row["home_goals"],
                "away_goals": row["away_goals"],
                "external_id": row["external_id"],
                "status": row["status"],
                "match_date": row["match_date"],
            }
            for row in rows
        ]

    def add_match(self, home, away, home_goals, away_goals):
        """Add a manually entered finished real match."""

        if home == away:
            raise ValueError("A team cannot play against itself.")

        if (
            type(home_goals) is not int
            or type(away_goals) is not int
            or home_goals < 0
            or away_goals < 0
        ):
            raise ValueError("Invalid match score.")

        with self.connection:
            self.connection.execute(
                """
                INSERT INTO matches (
                    home_team,
                    away_team,
                    home_goals,
                    away_goals,
                    status
                )
                VALUES (?, ?, ?, ?, 'finished')
                """,
                (home, away, home_goals, away_goals),
            )

    def upsert_api_match(self, match):
        """
        Insert or update an API match using its external ID.

        Expected dictionary:
        {
            "external_id": "12345",
            "home": "Barcelona",
            "away": "Real Madrid",
            "home_goals": 2,
            "away_goals": 1,
            "status": "finished",
            "match_date": "2026-12-09T20:00:00Z"
        }
        """

        external_id = match.get("external_id")
        home = match.get("home")
        away = match.get("away")
        home_goals = match.get("home_goals")
        away_goals = match.get("away_goals")
        status = match.get("status")
        match_date = match.get("match_date")

        if external_id is None:
            raise ValueError("API match must have an external ID.")

        if not home or not away or home == away:
            raise ValueError("Invalid home or away team.")

        if not isinstance(status, str) or not status.strip():
            raise ValueError("Match status is required.")

        status = status.strip().lower()

        for score in (home_goals, away_goals):
            if score is not None and (
                type(score) is not int or score < 0
            ):
                raise ValueError("Invalid match score.")

        if (home_goals is None) != (away_goals is None):
            raise ValueError("Both scores must be provided together.")

        with self.connection:
            self.connection.execute(
                """
                INSERT INTO matches (
                    home_team,
                    away_team,
                    home_goals,
                    away_goals,
                    external_id,
                    status,
                    match_date,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)

                ON CONFLICT(external_id) DO UPDATE SET
                    home_team = excluded.home_team,
                    away_team = excluded.away_team,
                    home_goals = excluded.home_goals,
                    away_goals = excluded.away_goals,
                    status = excluded.status,
                    match_date = excluded.match_date,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    home,
                    away,
                    home_goals,
                    away_goals,
                    str(external_id),
                    status,
                    match_date,
                ),
            )

    # ---------------------------------------------------------
    # SCENARIOS
    # ---------------------------------------------------------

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
                    SELECT
                        ?,
                        home_team,
                        away_team,
                        home_goals,
                        away_goals
                    FROM matches
                    WHERE LOWER(status) = 'finished'
                      AND home_goals IS NOT NULL
                      AND away_goals IS NOT NULL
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
        self,
        match_id,
        scenario_id,
        home,
        away,
        home_goals,
        away_goals,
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
                home,
                away,
                home_goals,
                away_goals,
                match_id,
                scenario_id,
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
        self,
        scenario_id,
        home,
        away,
        home_goals,
        away_goals,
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

    # ---------------------------------------------------------
    # CONNECTION
    # ---------------------------------------------------------

    def close(self):
        """Close the SQLite database connection."""

        self.connection.close()

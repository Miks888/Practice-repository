"""Small client for the football-data.org v4 API."""

import os
import time

import requests


BASE_URL = "https://api.football-data.org/v4"
COMPETITION_CODE = "PD"  # Spanish Primera Division (La Liga)
SEASON = 2026  # 2026/27 season


class FootballDataError(Exception):
    """Raised when football-data.org cannot provide usable data."""


class FootballDataClient:
    def __init__(self, token=None):
        self.token = token or os.getenv("FOOTBALL_DATA_TOKEN")
        if not self.token:
            raise FootballDataError(
                "No API token was found. Set the FOOTBALL_DATA_TOKEN environment variable."
            )
        self.session = requests.Session()
        self.session.headers.update({"X-Auth-Token": self.token})

    def _get(self, endpoint, params=None):
        url = f"{BASE_URL}/{endpoint.lstrip('/')}"
        last_error = None

        # Bounded retries: at most three attempts, with short delays.
        for attempt in range(3):
            try:
                response = self.session.get(url, params=params, timeout=15)
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = FootballDataError(
                        f"API temporarily unavailable (HTTP {response.status_code})."
                    )
                    if attempt < 2:
                        time.sleep(min(2 ** attempt, 4))
                        continue
                response.raise_for_status()
                return response.json()
            except requests.HTTPError as error:
                status = error.response.status_code if error.response is not None else None
                if status is not None and 400 <= status < 500 and status != 429:
                    raise FootballDataError(
                        f"API rejected the request (HTTP {status}). Check the token and account access."
                    ) from error
                last_error = error
                if attempt < 2:
                    time.sleep(min(2 ** attempt, 4))
            except (requests.RequestException, ValueError) as error:
                last_error = error
                if attempt < 2:
                    time.sleep(min(2 ** attempt, 4))

        raise FootballDataError(f"Could not retrieve data from football-data.org: {last_error}")

    def fetch_league_data(self):
        """Return the season's participating teams and fixtures/results."""
        teams_payload = self._get(
            f"competitions/{COMPETITION_CODE}/teams",
            params={"season": SEASON},
        )
        matches_payload = self._get(
            f"competitions/{COMPETITION_CODE}/matches",
            params={"season": SEASON},
        )

        teams = []
        for team in teams_payload.get("teams", []):
            name = team.get("name")
            if name:
                teams.append(name)

        if not teams:
            raise FootballDataError("The API returned no La Liga teams for 2026/27.")

        matches = []
        for item in matches_payload.get("matches", []):
            home = (item.get("homeTeam") or {}).get("name")
            away = (item.get("awayTeam") or {}).get("name")
            if not home or not away:
                continue

            score = (item.get("score") or {}).get("fullTime") or {}
            home_goals = score.get("home")
            away_goals = score.get("away")
            if home_goals is not None:
                home_goals = int(home_goals)
            if away_goals is not None:
                away_goals = int(away_goals)

            matches.append({
                "external_id": str(item["id"]),
                "home": home,
                "away": away,
                "home_goals": home_goals,
                "away_goals": away_goals,
                "status": (item.get("status") or "SCHEDULED").lower(),
                "match_date": item.get("utcDate"),
            })

        if not matches:
            raise FootballDataError("The API returned no La Liga fixtures for 2026/27.")

        return teams, matches

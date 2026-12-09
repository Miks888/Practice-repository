
def calculate_standings(teams, matches):
    """
    Calculate league standings from a list of teams and matches.

    Supports:
    - Finished real matches.
    - Hypothetical scenario matches.
    - API match collections containing unfinished fixtures.

    Unfinished matches are excluded from the standings.
    """

    standings = {
        team: {
            "played": 0,
            "won": 0,
            "drawn": 0,
            "lost": 0,
            "gf": 0,
            "ga": 0,
            "gd": 0,
            "points": 0,
        }
        for team in teams
    }

    for match in matches:
        home = match["home"]
        away = match["away"]

        home_goals = match["home_goals"]
        away_goals = match["away_goals"]

        # Skip matches without a completed result.
        if home_goals is None or away_goals is None:
            continue

        # Real API matches have a status.
        # Scenario matches do not, so they are treated as finished.
        status = match.get("status")

        if status is not None and status.lower() != "finished":
            continue

        # Ignore matches involving teams not in the current table.
        if home not in standings or away not in standings:
            continue

        home_stats = standings[home]
        away_stats = standings[away]

        home_stats["played"] += 1
        away_stats["played"] += 1

        home_stats["gf"] += home_goals
        home_stats["ga"] += away_goals

        away_stats["gf"] += away_goals
        away_stats["ga"] += home_goals

        if home_goals > away_goals:
            home_stats["won"] += 1
            away_stats["lost"] += 1
            home_stats["points"] += 3

        elif away_goals > home_goals:
            away_stats["won"] += 1
            home_stats["lost"] += 1
            away_stats["points"] += 3

        else:
            home_stats["drawn"] += 1
            away_stats["drawn"] += 1
            home_stats["points"] += 1
            away_stats["points"] += 1

    # Calculate goal difference.
    for stats in standings.values():
        stats["gd"] = stats["gf"] - stats["ga"]

    # Sort by points, goal difference, goals scored, then team name.
    return sorted(
        standings.items(),
        key=lambda item: (
            -item[1]["points"],
            -item[1]["gd"],
            -item[1]["gf"],
            item[0],
        ),
    )

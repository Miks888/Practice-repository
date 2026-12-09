
def calculate_standings(teams, matches):
    """
    Calculate league standings from a list of teams and match results.

    Works with real matches and hypothetical scenario matches.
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

    for stats in standings.values():
        stats["gd"] = stats["gf"] - stats["ga"]

    return sorted(
        standings.items(),
        key=lambda item: (
            -item[1]["points"],
            -item[1]["gd"],
            -item[1]["gf"],
            item[0],
        ),
    )

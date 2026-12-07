import logging
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from database import Database


class FootballLeagueTracker:
    def __init__(self, root):
        self.root = root
        self.root.title("La Liga Tracker")
        self.root.geometry("1100x650")
        self.root.minsize(900, 550)

        app_dir = Path(__file__).resolve().parent
        self.data_file = app_dir / "matches.db"
        legacy_json_file = app_dir / "matches.json"

        try:
            self.db = Database(self.data_file, legacy_json_file)
            self.teams = self.db.get_teams()
            self.matches = self.db.get_matches()
        except Exception as error:
            logging.exception("Could not initialize the application database.")
            messagebox.showerror(
                "Database Error",
                f"Could not initialize the database:\n{error}",
            )
            raise

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.create_widgets()
        self.refresh_table()

    def create_widgets(self):
        title = ttk.Label(
            self.root,
            text="La Liga Football League Tracker",
            font=("Arial", 20, "bold"),
        )
        title.pack(pady=(15, 5))

        subtitle = ttk.Label(
            self.root,
            text="Record match results and follow the league standings",
        )
        subtitle.pack(pady=(0, 12))

        self.create_match_form()
        self.create_standings_table()

    def create_match_form(self):
        form = ttk.LabelFrame(self.root, text="Enter Match Result")
        form.pack(fill="x", padx=20, pady=8)

        self.home_team = tk.StringVar(value=self.teams[0])
        self.away_team = tk.StringVar(value=self.teams[1])
        self.home_goals = tk.StringVar(value="0")
        self.away_goals = tk.StringVar(value="0")

        ttk.Label(form, text="Home team").grid(row=0, column=0, padx=6, pady=10)
        ttk.Combobox(
            form, textvariable=self.home_team, values=self.teams,
            state="readonly", width=19,
        ).grid(row=0, column=1, padx=6, pady=10)

        ttk.Label(form, text="Goals").grid(row=0, column=2, padx=6, pady=10)
        ttk.Entry(form, textvariable=self.home_goals, width=6).grid(
            row=0, column=3, padx=6, pady=10
        )

        ttk.Label(form, text="Away team").grid(row=0, column=4, padx=6, pady=10)
        ttk.Combobox(
            form, textvariable=self.away_team, values=self.teams,
            state="readonly", width=19,
        ).grid(row=0, column=5, padx=6, pady=10)

        ttk.Label(form, text="Goals").grid(row=0, column=6, padx=6, pady=10)
        ttk.Entry(form, textvariable=self.away_goals, width=6).grid(
            row=0, column=7, padx=6, pady=10
        )

        ttk.Button(form, text="Save Result", command=self.add_match).grid(
            row=1, column=0, columnspan=8, pady=(0, 10)
        )

    def create_standings_table(self):
        table_frame = ttk.Frame(self.root)
        table_frame.pack(fill="both", expand=True, padx=20, pady=10)

        columns = (
            "position", "team", "played", "won", "drawn",
            "lost", "gf", "ga", "gd", "points",
        )
        headings = {
            "position": "Pos", "team": "Team", "played": "P",
            "won": "W", "drawn": "D", "lost": "L", "gf": "GF",
            "ga": "GA", "gd": "GD", "points": "Pts",
        }
        widths = {
            "position": 55, "team": 220, "played": 65, "won": 65,
            "drawn": 65, "lost": 65, "gf": 65, "ga": 65,
            "gd": 65, "points": 70,
        }

        self.table = ttk.Treeview(
            table_frame, columns=columns, show="headings", height=20
        )
        for column in columns:
            self.table.heading(column, text=headings[column])
            self.table.column(column, width=widths[column], anchor="center")
        self.table.column("team", anchor="w")

        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.table.yview
        )
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def add_match(self):
        home = self.home_team.get()
        away = self.away_team.get()

        if home == away:
            messagebox.showerror(
                "Invalid Match", "A team cannot play against itself."
            )
            return

        try:
            home_goals = int(self.home_goals.get())
            away_goals = int(self.away_goals.get())
            if home_goals < 0 or away_goals < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid Score",
                "Enter whole numbers of zero or more for both scores.",
            )
            return

        try:
            self.db.add_match(home, away, home_goals, away_goals)
            self.matches = self.db.get_matches()
        except Exception as error:
            logging.exception("Could not save a match result.")
            messagebox.showerror(
                "Database Error", f"Could not save match result:\n{error}"
            )
            return

        self.refresh_table()
        messagebox.showinfo(
            "Result Saved", f"{home} {home_goals} - {away_goals} {away}"
        )

    def calculate_standings(self):
        standings = {
            team: {
                "played": 0, "won": 0, "drawn": 0, "lost": 0,
                "gf": 0, "ga": 0, "gd": 0, "points": 0,
            }
            for team in self.teams
        }

        for match in self.matches:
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
                -item[1]["points"], -item[1]["gd"],
                -item[1]["gf"], item[0],
            ),
        )

    def refresh_table(self):
        for item in self.table.get_children():
            self.table.delete(item)

        for position, (team, stats) in enumerate(
            self.calculate_standings(), start=1
        ):
            self.table.insert(
                "", "end",
                values=(
                    position, team, stats["played"], stats["won"],
                    stats["drawn"], stats["lost"], stats["gf"],
                    stats["ga"], stats["gd"], stats["points"],
                ),
            )

    def close(self):
        self.db.close()
        self.root.destroy()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(
            Path(__file__).with_name("app.log"), encoding="utf-8"
        )],
    )
    window = tk.Tk()
    app = FootballLeagueTracker(window)
    window.mainloop()

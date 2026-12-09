from standings import calculate_standings as calculate_league_standings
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

            self.active_scenario_id = None
            self.active_scenario_name = None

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

        self.create_scenario_controls()

        self.create_match_form()
        self.create_standings_table()

    
    def create_scenario_controls(self):
        controls = ttk.LabelFrame(self.root, text="Scenario Creator")
        controls.pack(fill="x", padx=20, pady=8)

        ttk.Label(controls, text="Saved scenarios:").grid(
            row=0, column=0, padx=6, pady=10
        )

        self.scenario_selection = tk.StringVar()

        self.scenario_dropdown = ttk.Combobox(
            controls,
            textvariable=self.scenario_selection,
            state="readonly",
            width=28,
        )
        self.scenario_dropdown.grid(
            row=0, column=1, padx=6, pady=10
        )

        ttk.Button(
            controls,
            text="Load Scenario",
            command=self.load_selected_scenario,
        ).grid(row=0, column=2, padx=6, pady=10)

        ttk.Button(
            controls,
            text="Create Scenario",
            command=self.create_scenario_dialog,
        ).grid(row=0, column=3, padx=6, pady=10)

        ttk.Button(
            controls,
            text="Delete Scenario",
            command=self.delete_selected_scenario,
        ).grid(row=0, column=4, padx=6, pady=10)

        ttk.Button(
            controls,
            text="Manage Matches",
            command=self.manage_scenario_matches,
        ).grid(row=0, column=5, padx=6, pady=10)

        ttk.Button(
            controls,
            text="Reset to Real Table",
            command=self.reset_to_real_table,
        ).grid(row=0, column=6, padx=6, pady=10)

        self.scenario_label = ttk.Label(
            controls,
            text="Current view: Real League",
            font=("Arial", 10, "bold"),
        )
        self.scenario_label.grid(
            row=1, column=0, columnspan=7, pady=(0, 8)
        )

        self.refresh_scenario_list()

        

    
    def manage_scenario_matches(self):
        if self.active_scenario_id is None:
            messagebox.showwarning(
                "No Scenario Active",
                "Load a scenario before managing its matches.",
            )
            return

        dialog = tk.Toplevel(self.root)
        dialog.title(
            f"Manage Matches - {self.active_scenario_name}"
        )
        dialog.geometry("650x400")
        dialog.transient(self.root)

        ttk.Label(
            dialog,
            text=f"Scenario: {self.active_scenario_name}",
            font=("Arial", 12, "bold"),
        ).pack(pady=10)

        columns = ("home", "score", "away")

        match_table = ttk.Treeview(
            dialog,
            columns=columns,
            show="headings",
            height=12,
        )

        match_table.heading("home", text="Home Team")
        match_table.heading("score", text="Score")
        match_table.heading("away", text="Away Team")

        match_table.column("home", width=220)
        match_table.column("score", width=100, anchor="center")
        match_table.column("away", width=220)

        match_table.pack(
            fill="both", expand=True, padx=15, pady=10
        )

        def refresh_matches():
            for item in match_table.get_children():
                match_table.delete(item)

            matches = self.db.get_scenario_matches_with_ids(
                self.active_scenario_id
            )

            for match in matches:
                match_table.insert(
                    "",
                    "end",
                    iid=str(match["id"]),
                    values=(
                        match["home"],
                        f"{match['home_goals']} - {match['away_goals']}",
                        match["away"],
                    ),
                )

        def get_selected_match():
            selection = match_table.selection()

            if not selection:
                messagebox.showwarning(
                    "No Match Selected",
                    "Select a match first.",
                    parent=dialog,
                )
                return None

            match_id = int(selection[0])

            matches = self.db.get_scenario_matches_with_ids(
                self.active_scenario_id
            )

            return next(
                (m for m in matches if m["id"] == match_id),
                None,
            )

        def edit_match():
            match = get_selected_match()

            if match is None:
                return

            edit_dialog = tk.Toplevel(dialog)
            edit_dialog.title("Edit Scenario Match")
            edit_dialog.geometry("350x260")
            edit_dialog.transient(dialog)
            edit_dialog.grab_set()

            home_var = tk.StringVar(value=match["home"])
            away_var = tk.StringVar(value=match["away"])
            home_goals_var = tk.StringVar(
                value=str(match["home_goals"])
            )
            away_goals_var = tk.StringVar(
                value=str(match["away_goals"])
            )

            ttk.Label(edit_dialog, text="Home team").pack(pady=(10, 2))
            ttk.Combobox(
                edit_dialog,
                textvariable=home_var,
                values=self.teams,
                state="readonly",
            ).pack()

            ttk.Label(edit_dialog, text="Home goals").pack(pady=(8, 2))
            ttk.Entry(
                edit_dialog,
                textvariable=home_goals_var,
                width=10,
            ).pack()

            ttk.Label(edit_dialog, text="Away team").pack(pady=(8, 2))
            ttk.Combobox(
                edit_dialog,
                textvariable=away_var,
                values=self.teams,
                state="readonly",
            ).pack()

            ttk.Label(edit_dialog, text="Away goals").pack(pady=(8, 2))
            ttk.Entry(
                edit_dialog,
                textvariable=away_goals_var,
                width=10,
            ).pack()

            def save_changes():
                home = home_var.get()
                away = away_var.get()

                if home == away:
                    messagebox.showerror(
                        "Invalid Match",
                        "A team cannot play against itself.",
                        parent=edit_dialog,
                    )
                    return

                try:
                    home_goals = int(home_goals_var.get())
                    away_goals = int(away_goals_var.get())

                    if home_goals < 0 or away_goals < 0:
                        raise ValueError

                except ValueError:
                    messagebox.showerror(
                        "Invalid Score",
                        "Enter whole numbers of zero or more.",
                        parent=edit_dialog,
                    )
                    return

                try:
                    self.db.update_scenario_match(
                        match["id"],
                        self.active_scenario_id,
                        home,
                        away,
                        home_goals,
                        away_goals,
                    )

                    self.matches = self.db.get_scenario_matches(
                        self.active_scenario_id
                    )

                    self.refresh_table()
                    refresh_matches()
                    edit_dialog.destroy()

                except Exception as error:
                    logging.exception(
                        "Could not update scenario match."
                    )
                    messagebox.showerror(
                        "Database Error",
                        str(error),
                        parent=edit_dialog,
                    )

            ttk.Button(
                edit_dialog,
                text="Save Changes",
                command=save_changes,
            ).pack(pady=12)

        def delete_match():
            match = get_selected_match()

            if match is None:
                return

            if not messagebox.askyesno(
                "Delete Match",
                (
                    f"Delete {match['home']} "
                    f"{match['home_goals']}-{match['away_goals']} "
                    f"{match['away']}?"
                ),
                parent=dialog,
            ):
                return

            try:
                self.db.delete_scenario_match(
                    match["id"],
                    self.active_scenario_id,
                )

                self.matches = self.db.get_scenario_matches(
                    self.active_scenario_id
                )

                self.refresh_table()
                refresh_matches()

            except Exception as error:
                logging.exception(
                    "Could not delete scenario match."
                )
                messagebox.showerror(
                    "Database Error",
                    str(error),
                    parent=dialog,
                )

        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)

        ttk.Button(
            button_frame,
            text="Edit Selected",
            command=edit_match,
        ).pack(side="left", padx=5)

        ttk.Button(
            button_frame,
            text="Delete Selected",
            command=delete_match,
        ).pack(side="left", padx=5)

        refresh_matches()


    def refresh_scenario_list(self):
        scenarios = self.db.get_scenarios()

        self.scenario_lookup = {}

        values = []

        for scenario in scenarios:
            display_name = (
                f"{scenario['name']} (ID: {scenario['id']})"
            )

            values.append(display_name)
            self.scenario_lookup[display_name] = scenario["id"]

        self.scenario_dropdown["values"] = values

        if self.scenario_selection.get() not in values:
            self.scenario_selection.set("")


    
    def create_scenario_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Create Scenario")
        dialog.geometry("350x210")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(
            dialog,
            text="Scenario name:"
        ).pack(pady=(15, 5))

        name_entry = ttk.Entry(dialog, width=35)
        name_entry.pack(pady=5)
        name_entry.focus_set()

        copy_real = tk.BooleanVar(value=True)

        ttk.Radiobutton(
            dialog,
            text="Copy current real league matches",
            variable=copy_real,
            value=True,
        ).pack(anchor="w", padx=25, pady=5)

        ttk.Radiobutton(
            dialog,
            text="Start with an empty scenario",
            variable=copy_real,
            value=False,
        ).pack(anchor="w", padx=25, pady=5)

        def save_scenario():
            name = name_entry.get().strip()

            if not name:
                messagebox.showerror(
                    "Invalid Name",
                    "Enter a name for the scenario.",
                    parent=dialog,
                )
                return

            try:
                scenario_id = self.db.create_scenario(
                    name,
                    copy_real=copy_real.get(),
                )

                self.refresh_scenario_list()
                for display_name, saved_id in self.scenario_lookup.items():
                         if saved_id == scenario_id:
                            self.scenario_selection.set(display_name)
                            break
                self.load_scenario(scenario_id)

                dialog.destroy()

                messagebox.showinfo(
                    "Scenario Created",
                    f"Scenario '{name}' was created.",
                    parent=self.root,
                )

            except Exception as error:
                logging.exception("Could not create scenario.")
                messagebox.showerror(
                    "Database Error",
                    f"Could not create scenario:\n{error}",
                    parent=dialog,
                )

        ttk.Button(
            dialog,
            text="Create",
            command=save_scenario,
        ).pack(pady=12)


    def create_match_form(self):
        self.match_form = ttk.LabelFrame(
           self.root,
           text="Enter Real League Match Result"
        )
        form = self.match_form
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
            if self.active_scenario_id is None:
                self.db.add_match(
                    home, away, home_goals, away_goals
                )
                self.matches = self.db.get_matches()

            else:
                self.db.add_scenario_match(
                    self.active_scenario_id,
                    home,
                    away,
                    home_goals,
                    away_goals,
                )

                self.matches = self.db.get_scenario_matches(
                    self.active_scenario_id
                )

        except Exception as error:
            logging.exception("Could not save a match result.")
            messagebox.showerror(
                "Database Error",
                f"Could not save match result:\n{error}"
            )
            return

        self.refresh_table()
        messagebox.showinfo(
            "Result Saved", f"{home} {home_goals} - {away_goals} {away}"
        )

    def calculate_standings(self):
        return calculate_league_standings(
            self.teams,
            self.matches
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

    
    def load_selected_scenario(self):
        selected = self.scenario_selection.get()

        if not selected:
            messagebox.showwarning(
                "No Scenario Selected",
                "Select a scenario first.",
            )
            return

        scenario_id = self.scenario_lookup[selected]
        self.load_scenario(scenario_id)

    def load_scenario(self, scenario_id):
        scenarios = self.db.get_scenarios()

        scenario = next(
            (
                item for item in scenarios
                if item["id"] == scenario_id
            ),
            None,
        )

        if scenario is None:
            messagebox.showerror(
                "Scenario Not Found",
                "This scenario no longer exists.",
            )
            return

        self.active_scenario_id = scenario_id
        self.active_scenario_name = scenario["name"]

        self.matches = self.db.get_scenario_matches(scenario_id)

        self.scenario_label.config(
            text=f"Current view: Scenario — {scenario['name']}"
        )

        self.match_form.config(
           text=f"Enter Scenario Match Result — {scenario['name']}"
        )

        self.refresh_table()

    def reset_to_real_table(self):
        self.active_scenario_id = None
        self.active_scenario_name = None

        self.matches = self.db.get_matches()

        self.scenario_label.config(
            text="Current view: Real League"
        )

        self.match_form.config(
            text="Enter Real League Match Result"
        )


        self.refresh_table()

    def delete_selected_scenario(self):
        selected = self.scenario_selection.get()

        if not selected:
            messagebox.showwarning(
                "No Scenario Selected",
                "Select a scenario first.",
            )
            return

        scenario_id = self.scenario_lookup[selected]

        if not messagebox.askyesno(
            "Delete Scenario",
            "Are you sure you want to delete this scenario?",
        ):
            return

        try:
            self.db.delete_scenario(scenario_id)

            if self.active_scenario_id == scenario_id:
                self.reset_to_real_table()

            self.refresh_scenario_list()

            messagebox.showinfo(
                "Scenario Deleted",
                "The scenario was deleted.",
            )

        except Exception as error:
            logging.exception("Could not delete scenario.")
            messagebox.showerror(
                "Database Error",
                f"Could not delete scenario:\n{error}",
            )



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

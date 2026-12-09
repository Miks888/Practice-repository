from standings import calculate_standings as calculate_league_standings
import logging
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from database import Database
from api_client import FootballDataClient, FootballDataError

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
            self.matches = self.get_real_league_matches()

            self.active_scenario_id = None
            self.active_scenario_name = None
            self.draft_matches = None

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
        # Fetch after the window is drawn. If the API is unavailable, the
        # locally saved API-backed table remains available.
        self.root.after(100, lambda: self.update_from_api(show_messages=False))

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
            row=0, column=0, padx=6, pady=(8, 3), sticky="w"
        )

        self.scenario_table = ttk.Treeview(
            controls, columns=("name", "updated"), show="headings", height=3
        )
        self.scenario_table.heading("name", text="Scenario")
        self.scenario_table.heading("updated", text="Last saved")
        self.scenario_table.column("name", width=260, anchor="w")
        self.scenario_table.column("updated", width=160, anchor="center")
        self.scenario_table.grid(
            row=1, column=0, columnspan=3, padx=6, pady=(0, 8), sticky="ew"
        )
        controls.columnconfigure(2, weight=1)

        buttons = ttk.Frame(controls)
        buttons.grid(row=1, column=3, columnspan=5, padx=5, sticky="n")

        ttk.Button(buttons, text="Load Scenario", command=self.load_selected_scenario).grid(row=0, column=0, padx=3, pady=3)
        ttk.Button(buttons, text="Create Scenario", command=self.create_scenario_dialog).grid(row=0, column=1, padx=3, pady=3)
        ttk.Button(buttons, text="Save as Scenario", command=self.save_draft_as_scenario).grid(row=0, column=2, padx=3, pady=3)
        ttk.Button(buttons, text="Delete Scenario", command=self.delete_selected_scenario).grid(row=0, column=3, padx=3, pady=3)
        ttk.Button(buttons, text="Manage Matches", command=self.manage_scenario_matches).grid(row=1, column=0, padx=3, pady=3)
        ttk.Button(buttons, text="Reset to Real Table", command=self.reset_to_real_table).grid(row=1, column=1, padx=3, pady=3)
        ttk.Button(buttons, text="Update from API", command=self.update_from_api).grid(row=1, column=2, padx=3, pady=3)

        self.scenario_label = ttk.Label(
            controls, text="Current view: La Liga Table", font=("Arial", 10, "bold")
        )
        self.scenario_label.grid(row=2, column=0, columnspan=8, pady=(0, 8))
        self.refresh_scenario_list()

    def update_from_api(self, show_messages=True):
        """Refresh real league data without modifying saved scenarios."""
        try:
            client = FootballDataClient()
            api_teams, api_matches = client.fetch_league_data()

            # Register teams first because matches reference teams by name.
            for team_name in api_teams:
                self.db.upsert_api_team(team_name)

            # Upsert by the provider's match ID, making repeated updates safe.
            for match in api_matches:
                self.db.upsert_api_match(match)

            self.teams = self.db.get_teams()
            if self.active_scenario_id is None:
                self.draft_matches = None
                self.matches = self.get_real_league_matches()
                self.refresh_table()

            # Keep the team selectors in sync with the current API season.
            if hasattr(self, "home_team"):
                self.home_team.set(self.teams[0])
                self.away_team.set(self.teams[1] if len(self.teams) > 1 else self.teams[0])
                for widget in self.match_form.winfo_children():
                    if isinstance(widget, ttk.Combobox):
                        widget.configure(values=self.teams)

            if show_messages:
                messagebox.showinfo(
                    "Update Complete",
                    f"Updated {len(api_teams)} teams and {len(api_matches)} fixtures/results.\n"
                    "Saved scenarios were not changed.",
                )

        except FootballDataError as error:
            logging.warning("football-data.org update failed: %s", error)
            if show_messages:
                messagebox.showwarning(
                    "API Update Unavailable",
                    f"{error}\n\nThe existing database has been kept unchanged. "
                    "You can still use the tracker offline.",
                )
        except Exception as error:
            logging.exception("Unexpected API update failure.")
            if show_messages:
                messagebox.showerror(
                    "Update Failed",
                    f"The update could not be completed: {error}\n\n"
                    "Existing data has been preserved as far as the completed database operations allow.",
                )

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
        for item in self.scenario_table.get_children():
            self.scenario_table.delete(item)

        self.scenario_lookup = {}
        for scenario in self.db.get_scenarios():
            scenario_id = scenario["id"]
            self.scenario_lookup[str(scenario_id)] = scenario_id
            self.scenario_table.insert(
                "", "end", iid=str(scenario_id),
                values=(scenario["name"], scenario["updated_at"] or scenario["created_at"]),
            )

    def get_selected_scenario_id(self):
        selected = self.scenario_table.selection()
        if not selected:
            messagebox.showwarning("No Scenario Selected", "Select a scenario from the list first.")
            return None
        return self.scenario_lookup.get(selected[0])

    def get_real_league_matches(self):
        """Prefer API-imported matches; fall back to local matches if none exist."""
        all_matches = self.db.get_all_matches()
        api_matches = [m for m in all_matches if m.get("external_id") is not None]
        if api_matches:
            return [
                {"home": m["home"], "away": m["away"],
                 "home_goals": m["home_goals"], "away_goals": m["away_goals"]}
                for m in api_matches
                if str(m.get("status", "")).lower() == "finished"
                and m.get("home_goals") is not None and m.get("away_goals") is not None
            ]
        return self.db.get_matches()

    def save_draft_as_scenario(self):
        if self.active_scenario_id is not None:
            messagebox.showinfo("Already a Scenario", "You are already editing a saved scenario. Changes are saved automatically.")
            return
        if self.draft_matches is None:
            messagebox.showinfo("Nothing to Save", "Enter at least one match result first, then save it as a scenario.")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Save as Scenario")
        dialog.geometry("340x140")
        dialog.transient(self.root)
        dialog.grab_set()
        ttk.Label(dialog, text="Scenario name:").pack(pady=(15, 5))
        name_var = tk.StringVar()
        entry = ttk.Entry(dialog, textvariable=name_var, width=35)
        entry.pack(pady=5)
        entry.focus_set()

        def save():
            name = name_var.get().strip()
            if not name:
                messagebox.showerror("Invalid Name", "Enter a scenario name.", parent=dialog)
                return
            try:
                scenario_id = self.db.create_scenario(name, copy_real=False)
                for match in self.draft_matches:
                    self.db.add_scenario_match(
                        scenario_id, match["home"], match["away"],
                        int(match["home_goals"]), int(match["away_goals"])
                    )
                self.draft_matches = None
                self.refresh_scenario_list()
                dialog.destroy()
                self.load_scenario(scenario_id)
                messagebox.showinfo("Scenario Saved", f"'{name}' was saved to your scenarios list.")
            except Exception as error:
                logging.exception("Could not save draft scenario.")
                messagebox.showerror("Save Failed", str(error), parent=dialog)

        ttk.Button(dialog, text="Save", command=save).pack(pady=10)

    def create_scenario_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Create Scenario")
        dialog.geometry("390x220")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="Scenario name:").pack(pady=(15, 5))
        name_entry = ttk.Entry(dialog, width=38)
        name_entry.pack(pady=5)
        name_entry.focus_set()

        ttk.Label(dialog, text="Starting table:").pack(pady=(10, 3))
        starting_option = tk.StringVar(value="copy")

        ttk.Radiobutton(
            dialog,
            text="Blank table (no match results)",
            variable=starting_option,
            value="blank",
        ).pack(anchor="w", padx=35)

        ttk.Radiobutton(
            dialog,
            text="Copy current La Liga table and results",
            variable=starting_option,
            value="copy",
        ).pack(anchor="w", padx=35)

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
                scenario_id = self.db.create_scenario(name, copy_real=False)

                # Copy only completed real-league results when requested.
                # The scenario uses its own stored matches after creation.
                if starting_option.get() == "copy":
                    for match in self.get_real_league_matches():
                        self.db.add_scenario_match(
                            scenario_id,
                            match["home"],
                            match["away"],
                            int(match["home_goals"]),
                            int(match["away_goals"]),
                        )

                self.refresh_scenario_list()
                dialog.destroy()
                self.load_scenario(scenario_id)
                messagebox.showinfo(
                    "Scenario Created",
                    f"Scenario '{name}' was created."
                    + (" It starts with a blank table." if starting_option.get() == "blank"
                       else " It contains a copy of the current La Liga results."),
                )
            except Exception as error:
                logging.exception("Could not create scenario.")
                messagebox.showerror(
                    "Database Error",
                    f"Could not create scenario:\n{error}",
                    parent=dialog,
                )

        ttk.Button(dialog, text="Create", command=save_scenario).pack(pady=12)

    def create_match_form(self):
        self.match_form = ttk.LabelFrame(
           self.root,
           text="Enter Match Result"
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
            row=1, column=0, columnspan=4, pady=(0, 10)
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
                if self.draft_matches is None:
                    self.draft_matches = list(self.get_real_league_matches())
                self.draft_matches.append({
                    "home": home, "away": away,
                    "home_goals": home_goals, "away_goals": away_goals,
                })
                self.matches = self.draft_matches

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
            "Result Added", f"{home} {home_goals} - {away_goals} {away}\n\n"
            + ("This is a temporary change. Use 'Save as Scenario' to keep it." if self.active_scenario_id is None else "Scenario updated.")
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
        scenario_id = self.get_selected_scenario_id()
        if scenario_id is not None:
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
           text=f"Enter Match Result — {scenario['name']}"
        )

        self.refresh_table()

    def reset_to_real_table(self):
        self.active_scenario_id = None
        self.active_scenario_name = None

        self.draft_matches = None
        self.matches = self.get_real_league_matches()

        self.scenario_label.config(
            text="Current view: La Liga Table"
        )

        self.match_form.config(
            text="Enter Match Result"
        )


        self.refresh_table()

    def delete_selected_scenario(self):
        scenario_id = self.get_selected_scenario_id()
        if scenario_id is None:
            return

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

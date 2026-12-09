# La Liga Football League Tracker

A Python desktop application for viewing La Liga standings, recording match results, and creating hypothetical league scenarios. The application uses Tkinter for its interface and SQLite for persistent storage.

## Features

- League standings calculated from match results (points, wins, draws, losses, goals and goal difference).
- SQLite database with numbered SQL migrations.
- Optional import of legacy `matches.json` data on first launch.
- Optional football-data.org integration for the 2026/27 La Liga season.
- **Update from API** retrieves teams and fixtures/results. API matches are inserted or updated by their external match ID, so repeating an update does not create duplicate API fixtures.
- **Scenario Creator** can create an empty scenario or copy the current finished real matches.
- Scenarios can be loaded, edited and deleted independently of real league data.
- **Reset to Real Table** returns to the real league view without deleting the active scenario.
- The application can still be opened and used without an API token; API updates are simply unavailable in offline mode.

## Requirements

- Python 3.10 or newer
- `pip`
- Internet connection and a football-data.org account/API token only if you want to use API updates

## Installation

1. Download or clone this repository.
2. Open a terminal in the `football-league-tracker` folder.
3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Start the application:

   ```powershell
   python main.py
   ```

On first launch, SQLite creates or updates `matches.db` by applying the SQL files in the `migrations` folder. Keep that folder alongside `main.py` and `database.py`.

## Enabling live data updates

API access is optional. To enable it:

1. Create an account at [football-data.org](https://www.football-data.org/client/register) and obtain an API token.
2. Set the token as a Windows user environment variable named `FOOTBALL_DATA_TOKEN`.
   - Open **Windows Settings** and search for **Edit environment variables for your account**.
   - Under **User variables**, choose **New**.
   - Variable name: `FOOTBALL_DATA_TOKEN`
   - Variable value: paste your API token.
   - Save the changes and restart PowerShell/VS Code so the new variable is available.
3. Run the application and click **Update from API**.

The token is read from the environment at runtime. Do not put it in Python source files, README files, screenshots, or Git commits. Each person running the application should use their own token.

The API integration requests the La Liga (`PD`) 2026/27 season. API availability and coverage depend on the football-data.org account's plan. If the token is missing or the API cannot be reached, the existing local database remains available and the application can still be used manually.

## Using the application

### Real League

The application opens in the Real League view. Use **Update from API** to retrieve the latest available teams, fixtures and results. Only finished matches with complete scores contribute to the standings. You can also enter a result manually using the match form.

### Scenarios

1. Click **Create Scenario** and enter a name.
2. Choose **Copy current real league matches** to create a snapshot of the finished real results, or **Start with an empty scenario** to begin from zero.
3. Load a saved scenario from the dropdown.
4. Add hypothetical results with the match form. Use **Manage Matches** to edit or delete scenario matches.
5. Click **Reset to Real Table** to return to the real league data. This does not delete the scenario.

Updating API data changes only the real league match records. Saved scenario matches are stored separately and are not overwritten by API updates.

## Project structure

```text
football-league-tracker/
├── main.py                 # Tkinter application and user interface
├── database.py             # SQLite access and migration runner
├── api_client.py           # football-data.org API client
├── standings.py            # Reusable league standings calculation
├── requirements.txt        # Python dependencies
├── migrations/             # Versioned SQL database migrations
├── matches.db              # Created automatically at runtime
└── app.log                 # Application log, created at runtime
```

`matches.db` and `app.log` are generated locally. They do not need to be committed to Git. Keep the SQL migration files in version control.

## Troubleshooting

- **API token missing:** Check that the environment variable is named exactly `FOOTBALL_DATA_TOKEN`, then restart the terminal and application.
- **API update fails:** Check the internet connection, token validity, and football-data.org plan/competition coverage. Existing local data is retained.
- **Missing Python package:** Run `python -m pip install -r requirements.txt` using the same Python interpreter used to start the application.
- **Database migration error:** Close the application and make sure the complete `migrations` folder is present. Do not delete `matches.db` unless you intentionally want to remove local data and scenarios.

## Data source

External football data is provided by [football-data.org](https://www.football-data.org/). This project is an educational application and is not affiliated with the data provider or La Liga.

# Québec Emergency Room Situation Agent

A lightweight Python project for pulling and exposing the latest Québec emergency-room status from the official Québec government website.

The repository contains:

- `scripts/fetch_quebec_er_data.py`: scrape the Québec ER status page and write structured JSON and CSV snapshots.
- `scripts/query_quebec_er_agent.py`: refresh live data on demand and filter results for search, region lookup, and top-status queries.
- `agents/situation-in-emergency-rooms-in-quebec.md`: reusable agent prompt contract for downstream supervisor agents.
- `databricks_agent_package/agent.py`: MLflow ResponsesAgent implementation for Databricks agent deployment.
- `databricks_agent_package/deploy_agent.py`: helper to deploy the packaged model as a Databricks agent endpoint.
- `data/quebec_emergency_rooms_latest.json`: latest JSON snapshot.
- `data/quebec_emergency_rooms_latest.csv`: latest CSV snapshot.

## What this project does

- Scrapes the official Québec emergency-room status page.
- Extracts hospital-level metrics such as wait times, stretcher occupancy, and ER crowding.
- Persists the latest snapshot in JSON and CSV formats.
- Supports direct command-line querying with filters and ranking.
- Includes a Databricks-ready agent wrapper for model deployment.

## Requirements

- Python 3.10+ (type hints use `|` union syntax)
- `requests`
- `beautifulsoup4`
- `mlflow` (optional, only for Databricks agent packaging)
- `databricks` (optional, only for deployment via `databricks_agent_package/deploy_agent.py`)

Install the core dependencies with:

```powershell
python -m pip install requests beautifulsoup4
```

If you want to use the Databricks agent package:

```powershell
python -m pip install mlflow databricks
```

## Quick start

1. Refresh the latest snapshot:

```powershell
python scripts/fetch_quebec_er_data.py
```

2. Query the agent with a fresh pull:

```powershell
python scripts/query_quebec_er_agent.py
```

## Query usage

```powershell
python scripts/query_quebec_er_agent.py --hospital "Hôpital de Chicoutimi"
python scripts/query_quebec_er_agent.py --region Montréal
python scripts/query_quebec_er_agent.py --top-wait-times 10
python scripts/query_quebec_er_agent.py --top-stretcher-occupancy 10 --format table
```

Options:

- `--hospital`: filter by hospital name substring
- `--region`: filter by region substring
- `--top-wait-times`: return the top N hospitals by estimated wait time
- `--top-stretcher-occupancy`: return the top N hospitals by stretcher occupancy rate
- `--format`: `json` or `table`

## Data snapshots

Snapshots are written to `data/` as:

- `quebec_emergency_rooms_latest.json`
- `quebec_emergency_rooms_latest.csv`

Each hospital record includes:

- `hospital_name`
- `hospital_location`
- `address`
- `region`
- `estimated_waiting_time_non_priority_cases_to_see_doctor`
- `number_of_people_waiting_to_see_a_doctor_in_the_emergency_room`
- `total_number_of_people_in_the_emergency_room`
- `occupancy_rate_of_stretchers`
- `average_time_in_the_waiting_room_previous_day`
- `average_waiting_time_on_a_stretcher_previous_day`
- `source_url`

## Databricks agent deployment

The agent wrapper in `databricks_agent_package/agent.py` uses MLflow ResponsesAgent to provide a conversational interface on live data.

To deploy it to Databricks, run:

```powershell
python databricks_agent_package/deploy_agent.py [model_name] [model_version] [endpoint_name]
```

Defaults:

- `model_name`: `workspace.default.situation_in_emergency_rooms_in_quebec`
- `model_version`: `1`
- `endpoint_name`: `quebec-er-live-agent`

## Design notes

- The system treats the source as time-sensitive and refreshes data on every query.
- The CLI query script is the recommended entry point for downstream supervision agents.
- The prompt contract in `agents/situation-in-emergency-rooms-in-quebec.md` defines the expected JSON shape and agent behavior.


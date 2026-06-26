# Databricks notebook source
# MAGIC %md
# MAGIC # Situation in emergency rooms in Québec
# MAGIC
# MAGIC This workspace folder contains a Databricks-native version of the `Situation in emergency rooms in Québec` agent.
# MAGIC
# MAGIC ## What is here
# MAGIC
# MAGIC - `01_live_data_helpers`: fetches the live emergency-room data from the official Québec government page.
# MAGIC - `02_responses_agent`: defines a `ResponsesAgent` that refreshes the data on every request.
# MAGIC - `03_register_model`: registers the agent into Unity Catalog as a model.
# MAGIC - `04_deploy_agent`: deploys the registered model as a serving endpoint that a Supervisor Agent can later call by `endpoint_name`.
# MAGIC
# MAGIC ## Recommended flow
# MAGIC
# MAGIC 1. Open `01_live_data_helpers` and run it once to verify the live scrape works.
# MAGIC 2. Open `02_responses_agent` and run it to test one request interactively.
# MAGIC 3. Set your catalog and schema in `03_register_model`, then run it.
# MAGIC 4. Set the model name and desired endpoint name in `04_deploy_agent`, then run it.
# MAGIC
# MAGIC ## Why this format
# MAGIC
# MAGIC You said you want the agent in the Databricks workspace, and later connected to a Supervisor Agent that pulls data on request.
# MAGIC
# MAGIC The clean Databricks-native path is:
# MAGIC
# MAGIC `ResponsesAgent` -> registered UC model -> serving endpoint -> Supervisor Agent routes to that endpoint


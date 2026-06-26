# Databricks notebook source
# COMMAND ----------
# MAGIC %pip install -U databricks-agents

# COMMAND ----------
from databricks import agents

# Set these after registering the model in 03_register_model.
registered_model_name = "main.agents.situation_in_emergency_rooms_in_quebec"
model_version = "1"
endpoint_name = "quebec-er-live-agent"

deployment = agents.deploy(
    registered_model_name,
    model_version,
    endpoint_name=endpoint_name,
    tags={"source": "workspace", "agent_name": "Situation in emergency rooms in Québec"},
)

print(f"Deployment endpoint: {deployment.endpoint_name}")
print(f"Query endpoint: {deployment.query_endpoint}")

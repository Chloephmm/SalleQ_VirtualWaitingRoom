# Databricks notebook source
# COMMAND ----------
# MAGIC %pip install -U mlflow==3.6.0 databricks-langchain requests beautifulsoup4 databricks-agents

# COMMAND ----------
# MAGIC %run ./02_responses_agent

# COMMAND ----------
import mlflow
from mlflow.models.resources import DatabricksServingEndpoint

mlflow.set_registry_uri("databricks-uc")

# Set these before running in your workspace.
catalog = "main"
schema = "agents"
model_name = "situation_in_emergency_rooms_in_quebec"
registered_model_name = f"{catalog}.{schema}.{model_name}"

input_example = {
    "input": [
        {
            "role": "user",
            "content": "Which Montréal hospitals currently have the longest estimated waits?",
        }
    ]
}

with mlflow.start_run():
    model_info = mlflow.pyfunc.log_model(
        name="agent",
        python_model=AGENT,
        input_example=input_example,
        resources=[DatabricksServingEndpoint(endpoint_name=LLM_ENDPOINT)],
        pip_requirements=[
            "mlflow==3.6.0",
            "databricks-langchain",
            "requests",
            "beautifulsoup4",
            "databricks-agents",
        ],
    )
    print(f"Logged model URI: {model_info.model_uri}")

uc_model_info = mlflow.register_model(
    model_uri=model_info.model_uri,
    name=registered_model_name,
)
print(f"Registered model: {uc_model_info.name} version {uc_model_info.version}")


from __future__ import annotations

import os
import sys
from pathlib import Path

import mlflow

from agent import AGENT

os.environ.setdefault("DATABRICKS_CONFIG_PROFILE", "DEFAULT")
mlflow.set_tracking_uri("databricks")
mlflow.set_registry_uri("databricks-uc")
mlflow.set_experiment("/Users/giang.pham@mail.mcgill.ca/situation_in_emergency_rooms_in_quebec")

registered_model_name = (
    sys.argv[1]
    if len(sys.argv) > 1
    else "workspace.default.situation_in_emergency_rooms_in_quebec"
)

input_example = {
    "input": [
        {
            "role": "user",
            "content": "Which hospitals in Montréal have the longest waits right now?",
        }
    ]
}

project_root = Path(__file__).resolve().parent
agent_code_path = project_root / "agent.py"

with mlflow.start_run():
    model_info = mlflow.pyfunc.log_model(
        name="agent",
        python_model=AGENT,
        code_paths=[str(agent_code_path)],
        input_example=input_example,
        pip_requirements=[
            "mlflow==3.10.1",
            "requests",
            "beautifulsoup4",
            "databricks-agents",
        ],
    )
    print(f"Logged model URI: {model_info.model_uri}")

    validated_model = mlflow.pyfunc.load_model(model_info.model_uri)
    validation_result = validated_model.predict(input_example)
    print(f"Validation output keys: {list(validation_result.keys())}")

uc_model_info = mlflow.register_model(
    model_uri=model_info.model_uri,
    name=registered_model_name,
)
print(f"Registered model: {uc_model_info.name}")
print(f"Registered version: {uc_model_info.version}")

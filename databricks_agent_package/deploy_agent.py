from __future__ import annotations

import os
import sys

import mlflow
from databricks import agents

os.environ.setdefault("DATABRICKS_CONFIG_PROFILE", "DEFAULT")
mlflow.set_tracking_uri("databricks")
mlflow.set_registry_uri("databricks-uc")

model_name = (
    sys.argv[1]
    if len(sys.argv) > 1
    else "workspace.default.situation_in_emergency_rooms_in_quebec"
)
model_version = sys.argv[2] if len(sys.argv) > 2 else "1"
endpoint_name = sys.argv[3] if len(sys.argv) > 3 else "quebec-er-live-agent"

deployment = agents.deploy(
    model_name,
    model_version,
    endpoint_name=endpoint_name,
    tags={
        "source": "codex",
        "agent_name": "Situation in emergency rooms in Québec",
    },
)

print(f"Endpoint name: {deployment.endpoint_name}")
print(f"Query endpoint: {deployment.query_endpoint}")

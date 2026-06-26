from __future__ import annotations

import json
import os
import sys

import requests

os.environ.setdefault("DATABRICKS_CONFIG_PROFILE", "DEFAULT")

host = os.environ.get("DATABRICKS_HOST")
token = os.environ.get("DATABRICKS_TOKEN")

endpoint_name = sys.argv[1] if len(sys.argv) > 1 else "quebec-er-live-agent"
message = (
    sys.argv[2]
    if len(sys.argv) > 2
    else "Which Québec emergency rooms currently have the longest waits?"
)

if not host or not token:
    raise RuntimeError("Set DATABRICKS_HOST and DATABRICKS_TOKEN before querying the endpoint.")

response = requests.post(
    f"{host}/serving-endpoints/{endpoint_name}/invocations",
    headers={"Authorization": f"Bearer {token}"},
    json={"input": [{"role": "user", "content": message}]},
    timeout=120,
)
response.raise_for_status()
print(json.dumps(response.json(), indent=2, ensure_ascii=False))

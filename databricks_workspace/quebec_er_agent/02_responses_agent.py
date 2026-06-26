# Databricks notebook source
# COMMAND ----------
# MAGIC %pip install -U mlflow==3.6.0 databricks-langchain requests beautifulsoup4 databricks-agents

# COMMAND ----------
# MAGIC %run ./01_live_data_helpers

# COMMAND ----------
from __future__ import annotations

import json

import mlflow
from databricks_langchain import ChatDatabricks
from mlflow.pyfunc import ResponsesAgent
from mlflow.types.responses import ResponsesAgentRequest, ResponsesAgentResponse

AGENT_NAME = "Situation in emergency rooms in Québec"
LLM_ENDPOINT = "databricks-meta-llama-3-3-70b-instruct"

SYSTEM_PROMPT = f"""
You are {AGENT_NAME}.

Rules:
- Always answer using only the provided live snapshot from the official Québec government emergency-room page.
- Never invent hospitals or metrics.
- Mention the snapshot timestamp when giving summaries.
- If the user asks for raw data, JSON, or a machine-readable response, return valid JSON only.
- If the user asks for a subset, filter the provided rows and answer only from those rows.
- Keep answers concise and factual.
""".strip()


class QuebecEmergencyRoomsAgent(ResponsesAgent):
    def __init__(self):
        self.llm = ChatDatabricks(endpoint=LLM_ENDPOINT, temperature=0)

    def predict(self, request: ResponsesAgentRequest) -> ResponsesAgentResponse:
        user_messages = [item for item in request.input if item.role == "user"]
        user_question = user_messages[-1].content if user_messages else "Show the latest emergency room situation in Québec."

        snapshot = fetch_quebec_er_snapshot()
        snapshot_json = json.dumps(snapshot, ensure_ascii=False)
        wants_json = any(
            term in user_question.lower()
            for term in ["json", "raw data", "machine-readable", "structured data"]
        )

        if wants_json:
            output_text = snapshot_json
        else:
            response = self.llm.invoke(
                [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": (
                            f"User question:\n{user_question}\n\n"
                            f"Live snapshot:\n{snapshot_json}"
                        ),
                    },
                ]
            )
            output_text = response.content

        return ResponsesAgentResponse(
            output=[self.create_text_output_item(text=output_text, id="quebec_er_response")]
        )


AGENT = QuebecEmergencyRoomsAgent()
mlflow.models.set_model(AGENT)

# COMMAND ----------
sample_request = ResponsesAgentRequest(
    input=[{"role": "user", "content": "What are the top 3 longest wait times right now?"}]
)
sample_response = AGENT.predict(sample_request)
print(sample_response.output[0].content[0].text)


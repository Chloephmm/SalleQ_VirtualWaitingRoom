from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone

import mlflow
import requests
from bs4 import BeautifulSoup
from mlflow.pyfunc import ResponsesAgent
from mlflow.types.responses import ResponsesAgentRequest, ResponsesAgentResponse

os.environ.setdefault("DATABRICKS_CONFIG_PROFILE", "DEFAULT")

AGENT_NAME = "Situation in emergency rooms in Québec"
SOURCE_URL = (
    "https://www.quebec.ca/en/health/health-system-and-services/"
    "service-organization/quebec-health-system-and-its-services/"
    "situation-in-emergency-rooms-in-quebec"
)

FIELD_MAP = {
    "Estimated waiting time for non-priority cases to see a doctor": (
        "estimated_waiting_time_non_priority_cases_to_see_doctor"
    ),
    "Number of people waiting to see a doctor in the emergency room": (
        "number_of_people_waiting_to_see_a_doctor_in_the_emergency_room"
    ),
    "Total number of people in the emergency room": (
        "total_number_of_people_in_the_emergency_room"
    ),
    "Occupancy rate of stretchers": "occupancy_rate_of_stretchers",
    "Average time in the waiting room (from the previous day)": (
        "average_time_in_the_waiting_room_previous_day"
    ),
    "Average waiting time on a stretcher (from the previous day)": (
        "average_waiting_time_on_a_stretcher_previous_day"
    ),
}

def fetch_page(session: requests.Session, page_number: int | None = None) -> BeautifulSoup:
    url = SOURCE_URL if page_number is None else f"{SOURCE_URL}?tx_solr%5Bpage%5D={page_number}"
    response = session.get(url, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def discover_page_numbers(soup: BeautifulSoup) -> list[int]:
    page_numbers = set()
    for anchor in soup.select("a[href*='tx_solr%5Bpage%5D=']"):
        href = anchor.get("href", "")
        match = re.search(r"tx_solr%5Bpage%5D=(\d+)", href)
        if match:
            page_numbers.add(int(match.group(1)))
    return list(range(1, max(page_numbers) + 1)) if page_numbers else []


def parse_location(card) -> tuple[str, str, str]:
    location_block = card.select_one(".adresse")
    if location_block is None:
        return "", "", ""

    parts = [part.strip() for part in location_block.stripped_strings if part.strip()]
    if len(parts) == 1:
        return parts[0], parts[0], ""

    address = ", ".join(parts[:-1])
    region = parts[-1]
    return f"{address}, {region}", address, region


def parse_metrics(card) -> dict[str, str]:
    metrics = {value: "" for value in FIELD_MAP.values()}
    for item in card.select("li.hopital-item"):
        text = item.get_text(" ", strip=True)
        if ":" not in text:
            continue
        label, value = text.split(":", 1)
        key = FIELD_MAP.get(label.strip())
        if key:
            metrics[key] = value.strip()
    return metrics


def parse_card(card) -> dict[str, str] | None:
    name_block = card.select_one(".font-weight-bold")
    if name_block is None:
        return None

    hospital_name = name_block.get_text(" ", strip=True)
    if not hospital_name or hospital_name == "Ensemble du Québec":
        return None

    hospital_location, address, region = parse_location(card)
    metrics = parse_metrics(card)

    return {
        "hospital_name": hospital_name,
        "hospital_location": hospital_location,
        "address": address,
        "region": region,
        "estimated_waiting_time_non_priority_cases_to_see_doctor": metrics[
            "estimated_waiting_time_non_priority_cases_to_see_doctor"
        ],
        "number_of_people_waiting_to_see_a_doctor_in_the_emergency_room": metrics[
            "number_of_people_waiting_to_see_a_doctor_in_the_emergency_room"
        ],
        "total_number_of_people_in_the_emergency_room": metrics[
            "total_number_of_people_in_the_emergency_room"
        ],
        "occupancy_rate_of_stretchers": metrics["occupancy_rate_of_stretchers"],
        "average_time_in_the_waiting_room_previous_day": metrics[
            "average_time_in_the_waiting_room_previous_day"
        ],
        "average_waiting_time_on_a_stretcher_previous_day": metrics[
            "average_waiting_time_on_a_stretcher_previous_day"
        ],
        "source_url": SOURCE_URL,
    }


def fetch_quebec_er_snapshot() -> dict[str, object]:
    session = requests.Session()
    base_soup = fetch_page(session)
    records: dict[str, dict[str, str]] = {}
    pages = [None] + discover_page_numbers(base_soup)

    for page_number in pages:
        soup = base_soup if page_number is None else fetch_page(session, page_number)
        for card in soup.select("div.hospital_element"):
            record = parse_card(card)
            if record is None:
                continue
            key = f"{record['hospital_name']}::{record['hospital_location']}"
            records[key] = record

    data = sorted(records.values(), key=lambda row: row["hospital_name"].casefold())
    return {
        "agent_name": AGENT_NAME,
        "source_url": SOURCE_URL,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(data),
        "data": data,
    }


def duration_to_minutes(value: str) -> int:
    value = value.strip()
    if ":" not in value:
        return -1
    hours, minutes = value.split(":", 1)
    if not (hours.isdigit() and minutes.isdigit()):
        return -1
    return int(hours) * 60 + int(minutes)


def percent_to_int(value: str) -> int:
    cleaned = value.strip().rstrip("%")
    return int(cleaned) if cleaned.isdigit() else -1


def filter_rows(question: str, rows: list[dict[str, str]]) -> list[dict[str, str]]:
    lowered = question.casefold()
    filtered = rows

    matching_regions = {
        row["region"] for row in rows if row["region"] and row["region"].casefold() in lowered
    }
    if matching_regions:
        filtered = [row for row in filtered if row["region"] in matching_regions]

    matching_hospitals = [
        row for row in filtered if row["hospital_name"] and row["hospital_name"].casefold() in lowered
    ]
    if matching_hospitals:
        filtered = matching_hospitals

    return filtered


def summarize_rows(question: str, snapshot: dict[str, object]) -> str:
    rows = filter_rows(question, snapshot["data"])
    fetched_at = snapshot["fetched_at"]
    lowered = question.casefold()

    if any(term in lowered for term in ("json", "raw data", "machine-readable", "structured data")):
        return json.dumps(
            {
                "agent_name": snapshot["agent_name"],
                "source_url": snapshot["source_url"],
                "fetched_at": fetched_at,
                "record_count": len(rows),
                "data": rows,
            },
            ensure_ascii=False,
        )

    if any(term in lowered for term in ("longest", "top", "highest")) and "wait" in lowered:
        rows = sorted(
            rows,
            key=lambda row: duration_to_minutes(
                row["estimated_waiting_time_non_priority_cases_to_see_doctor"]
            ),
            reverse=True,
        )[:5]
        heading = f"Snapshot fetched at {fetched_at}. Top estimated wait times:"
    elif any(term in lowered for term in ("stretcher", "occupancy")):
        rows = sorted(
            rows,
            key=lambda row: percent_to_int(row["occupancy_rate_of_stretchers"]),
            reverse=True,
        )[:5]
        heading = f"Snapshot fetched at {fetched_at}. Top stretcher occupancy rates:"
    else:
        rows = rows[:10]
        heading = f"Snapshot fetched at {fetched_at}. Matching emergency-room records:"

    if not rows:
        return f"No matching hospitals were found in the live snapshot fetched at {fetched_at}."

    lines = [heading]
    for row in rows:
        lines.append(
            (
                f"- {row['hospital_name']} | {row['region']} | "
                f"doctor wait {row['estimated_waiting_time_non_priority_cases_to_see_doctor']} | "
                f"waiting {row['number_of_people_waiting_to_see_a_doctor_in_the_emergency_room']} | "
                f"ER total {row['total_number_of_people_in_the_emergency_room']} | "
                f"stretcher occupancy {row['occupancy_rate_of_stretchers']}"
            )
        )

    lines.append(f"Source: {snapshot['source_url']}")
    return "\n".join(lines)


class QuebecEmergencyRoomsAgent(ResponsesAgent):
    def predict(self, request: ResponsesAgentRequest) -> ResponsesAgentResponse:
        user_messages = [item for item in request.input if item.role == "user"]
        user_question = (
            user_messages[-1].content
            if user_messages
            else "Show the latest emergency room situation in Québec."
        )

        snapshot = fetch_quebec_er_snapshot()
        output_text = summarize_rows(user_question, snapshot)

        return ResponsesAgentResponse(
            output=[self.create_text_output_item(text=output_text, id="quebec_er_response")]
        )


AGENT = QuebecEmergencyRoomsAgent()
mlflow.models.set_model(AGENT)

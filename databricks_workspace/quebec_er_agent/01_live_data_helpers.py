# Databricks notebook source
# COMMAND ----------
# MAGIC %pip install -U requests beautifulsoup4

# COMMAND ----------
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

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
        "agent_name": "Situation in emergency rooms in Québec",
        "source_url": SOURCE_URL,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(data),
        "data": data,
    }


snapshot = fetch_quebec_er_snapshot()
print(snapshot["fetched_at"])
print(snapshot["record_count"])
print(json.dumps(snapshot["data"][:2], indent=2, ensure_ascii=False))


#!/usr/bin/env python3
"""Fetch the current emergency room situation for hospitals in Quebec.

The script scrapes the official Quebec government page and writes both JSON
and CSV snapshots to the local data directory.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import requests
from bs4 import BeautifulSoup, Tag


SOURCE_URL = (
    "https://www.quebec.ca/en/health/health-system-and-services/"
    "service-organization/quebec-health-system-and-its-services/"
    "situation-in-emergency-rooms-in-quebec"
)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
JSON_PATH = DATA_DIR / "quebec_emergency_rooms_latest.json"
CSV_PATH = DATA_DIR / "quebec_emergency_rooms_latest.csv"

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


@dataclass(frozen=True)
class HospitalRecord:
    hospital_name: str
    hospital_location: str
    address: str
    region: str
    estimated_waiting_time_non_priority_cases_to_see_doctor: str
    number_of_people_waiting_to_see_a_doctor_in_the_emergency_room: str
    total_number_of_people_in_the_emergency_room: str
    occupancy_rate_of_stretchers: str
    average_time_in_the_waiting_room_previous_day: str
    average_waiting_time_on_a_stretcher_previous_day: str
    source_url: str

    def to_dict(self) -> dict[str, str]:
        return {
            "hospital_name": self.hospital_name,
            "hospital_location": self.hospital_location,
            "address": self.address,
            "region": self.region,
            "estimated_waiting_time_non_priority_cases_to_see_doctor": (
                self.estimated_waiting_time_non_priority_cases_to_see_doctor
            ),
            "number_of_people_waiting_to_see_a_doctor_in_the_emergency_room": (
                self.number_of_people_waiting_to_see_a_doctor_in_the_emergency_room
            ),
            "total_number_of_people_in_the_emergency_room": (
                self.total_number_of_people_in_the_emergency_room
            ),
            "occupancy_rate_of_stretchers": self.occupancy_rate_of_stretchers,
            "average_time_in_the_waiting_room_previous_day": (
                self.average_time_in_the_waiting_room_previous_day
            ),
            "average_waiting_time_on_a_stretcher_previous_day": (
                self.average_waiting_time_on_a_stretcher_previous_day
            ),
            "source_url": self.source_url,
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
    if not page_numbers:
        return []

    max_page = max(page_numbers)
    return list(range(1, max_page + 1))


def parse_location(card: Tag) -> tuple[str, str, str]:
    location_block = card.select_one(".adresse")
    if location_block is None:
        return "", "", ""

    parts = [part.strip() for part in location_block.stripped_strings if part.strip()]
    if not parts:
        return "", "", ""

    if len(parts) == 1:
        return parts[0], parts[0], ""

    address = ", ".join(parts[:-1])
    region = parts[-1]
    return f"{address}, {region}", address, region


def parse_metrics(card: Tag) -> dict[str, str]:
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


def parse_card(card: Tag) -> HospitalRecord | None:
    name_block = card.select_one(".font-weight-bold")
    if name_block is None:
        return None

    hospital_name = name_block.get_text(" ", strip=True)
    if not hospital_name or hospital_name == "Ensemble du Québec":
        return None

    hospital_location, address, region = parse_location(card)
    metrics = parse_metrics(card)

    return HospitalRecord(
        hospital_name=hospital_name,
        hospital_location=hospital_location,
        address=address,
        region=region,
        estimated_waiting_time_non_priority_cases_to_see_doctor=metrics[
            "estimated_waiting_time_non_priority_cases_to_see_doctor"
        ],
        number_of_people_waiting_to_see_a_doctor_in_the_emergency_room=metrics[
            "number_of_people_waiting_to_see_a_doctor_in_the_emergency_room"
        ],
        total_number_of_people_in_the_emergency_room=metrics[
            "total_number_of_people_in_the_emergency_room"
        ],
        occupancy_rate_of_stretchers=metrics["occupancy_rate_of_stretchers"],
        average_time_in_the_waiting_room_previous_day=metrics[
            "average_time_in_the_waiting_room_previous_day"
        ],
        average_waiting_time_on_a_stretcher_previous_day=metrics[
            "average_waiting_time_on_a_stretcher_previous_day"
        ],
        source_url=SOURCE_URL,
    )


def parse_cards(cards: Iterable[Tag]) -> list[HospitalRecord]:
    records: list[HospitalRecord] = []
    for card in cards:
        record = parse_card(card)
        if record is not None:
            records.append(record)
    return records


def collect_records() -> list[HospitalRecord]:
    session = requests.Session()
    base_soup = fetch_page(session)

    records_by_name: dict[str, HospitalRecord] = {}
    for record in parse_cards(base_soup.select("div.hospital_element")):
        records_by_name[f"{record.hospital_name}::{record.hospital_location}"] = record

    for page_number in discover_page_numbers(base_soup):
        page_soup = fetch_page(session, page_number)
        for record in parse_cards(page_soup.select("div.hospital_element")):
            records_by_name[f"{record.hospital_name}::{record.hospital_location}"] = record

    return sorted(records_by_name.values(), key=lambda record: record.hospital_name.casefold())


def write_json(records: list[HospitalRecord], fetched_at: str) -> None:
    payload = build_payload(records, fetched_at)
    JSON_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def build_payload(records: list[HospitalRecord], fetched_at: str) -> dict[str, object]:
    return {
        "agent_name": "Situation in emergency rooms in Québec",
        "source_url": SOURCE_URL,
        "fetched_at": fetched_at,
        "record_count": len(records),
        "fields": [
            "hospital_name",
            "hospital_location",
            "address",
            "region",
            "estimated_waiting_time_non_priority_cases_to_see_doctor",
            "number_of_people_waiting_to_see_a_doctor_in_the_emergency_room",
            "total_number_of_people_in_the_emergency_room",
            "occupancy_rate_of_stretchers",
            "average_time_in_the_waiting_room_previous_day",
            "average_waiting_time_on_a_stretcher_previous_day",
            "source_url",
        ],
        "data": [record.to_dict() for record in records],
    }


def write_csv(records: list[HospitalRecord]) -> None:
    rows = [record.to_dict() for record in records]
    with CSV_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def refresh_snapshot() -> dict[str, object]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(timezone.utc).isoformat()
    records = collect_records()
    if not records:
        raise RuntimeError("No hospital records were collected from the source page.")

    write_json(records, fetched_at)
    write_csv(records)
    return build_payload(records, fetched_at)


def main() -> None:
    payload = refresh_snapshot()
    records = payload["data"]
    print(f"Wrote {len(records)} hospital records to {JSON_PATH}")
    print(f"Wrote CSV snapshot to {CSV_PATH}")


if __name__ == "__main__":
    main()

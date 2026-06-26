#!/usr/bin/env python3
"""Query the Quebec emergency-room agent with a fresh pull each time."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fetch_quebec_er_data import refresh_snapshot


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Refresh the Quebec emergency-room source and return matching hospital "
            "records for downstream agents or direct use."
        )
    )
    parser.add_argument("--hospital", help="Filter by hospital name substring.")
    parser.add_argument("--region", help="Filter by region substring.")
    parser.add_argument(
        "--top-wait-times",
        type=int,
        help="Return the top N hospitals by estimated wait time to see a doctor.",
    )
    parser.add_argument(
        "--top-stretcher-occupancy",
        type=int,
        help="Return the top N hospitals by stretcher occupancy rate.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "table"),
        default="json",
        help="Output format.",
    )
    return parser.parse_args()


def duration_to_minutes(value: str) -> int:
    value = value.strip()
    if not value:
        return -1
    if ":" not in value:
        return -1
    hours, minutes = value.split(":", 1)
    if not (hours.isdigit() and minutes.isdigit()):
        return -1
    return int(hours) * 60 + int(minutes)


def percent_to_int(value: str) -> int:
    cleaned = value.strip().rstrip("%")
    return int(cleaned) if cleaned.isdigit() else -1


def filter_rows(rows: list[dict[str, str]], args: argparse.Namespace) -> list[dict[str, str]]:
    filtered = rows

    if args.hospital:
        needle = args.hospital.casefold()
        filtered = [row for row in filtered if needle in row["hospital_name"].casefold()]

    if args.region:
        needle = args.region.casefold()
        filtered = [row for row in filtered if needle in row["region"].casefold()]

    if args.top_wait_times:
        filtered = sorted(
            filtered,
            key=lambda row: duration_to_minutes(
                row["estimated_waiting_time_non_priority_cases_to_see_doctor"]
            ),
            reverse=True,
        )[: args.top_wait_times]

    if args.top_stretcher_occupancy:
        filtered = sorted(
            filtered,
            key=lambda row: percent_to_int(row["occupancy_rate_of_stretchers"]),
            reverse=True,
        )[: args.top_stretcher_occupancy]

    return filtered


def print_table(rows: list[dict[str, str]], fetched_at: str) -> None:
    print(f"Snapshot fetched at: {fetched_at}")
    print(
        "hospital_name | region | est_wait | waiting_count | total_er | stretcher_occupancy"
    )
    for row in rows:
        print(
            " | ".join(
                [
                    row["hospital_name"],
                    row["region"],
                    row["estimated_waiting_time_non_priority_cases_to_see_doctor"],
                    row["number_of_people_waiting_to_see_a_doctor_in_the_emergency_room"],
                    row["total_number_of_people_in_the_emergency_room"],
                    row["occupancy_rate_of_stretchers"],
                ]
            )
        )


def main() -> None:
    args = parse_args()
    payload = refresh_snapshot()
    rows = filter_rows(payload["data"], args)

    response = {
        "agent_name": payload["agent_name"],
        "source_url": payload["source_url"],
        "fetched_at": payload["fetched_at"],
        "record_count": len(rows),
        "filters": {
            "hospital": args.hospital,
            "region": args.region,
            "top_wait_times": args.top_wait_times,
            "top_stretcher_occupancy": args.top_stretcher_occupancy,
        },
        "data": rows,
    }

    if args.format == "table":
        print_table(rows, str(payload["fetched_at"]))
    else:
        print(json.dumps(response, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Unit tests for the DSA Priority Queue (Min-Heap) vaccination scheduler."""

from __future__ import annotations

from datetime import datetime
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from scheduler import (
    HOSPITAL_LIMITS,
    OPERATING_END_HOUR,
    OPERATING_START_HOUR,
    build_priority_heap,
    calculate_priority,
    find_city_hospitals,
    pop_next_user,
    schedule_pending_users,
)


def _make_hospitals():
    return [
        {
            "Hospital Name": "Vashi Care",
            "Address": "Sector 21, Vashi, Navi Mumbai – 400703",
            "Ownership Type": "Private",
        },
        {
            "Hospital Name": "Nerul Clinic",
            "Address": "Nerul, Navi Mumbai – 400706",
            "Ownership Type": "Municipal",
        },
    ]


def test_priority_order_infant_senior_elder_young():
    assert calculate_priority("infant") < calculate_priority("senior")
    assert calculate_priority("senior") < calculate_priority("elder")
    assert calculate_priority("elder") < calculate_priority("young")


def test_heap_pops_in_strict_priority_order():
    users = [
        {"bookingId": "b1", "fullName": "Young User", "category": "young", "city": "Vashi"},
        {"bookingId": "b2", "fullName": "Elder User", "category": "elder", "city": "Vashi"},
        {"bookingId": "b3", "fullName": "Senior User", "category": "senior", "city": "Vashi"},
        {"bookingId": "b4", "fullName": "Infant User", "category": "infant", "city": "Vashi"},
    ]
    heap = build_priority_heap(users)
    order = []
    while heap:
        _, u = pop_next_user(heap)
        order.append(u["category"])
    assert order == ["infant", "senior", "elder", "young"]


def test_equal_priority_users_processed_deterministically():
    users = [
        {"bookingId": "u1", "fullName": "First Senior", "category": "senior", "city": "Vashi"},
        {"bookingId": "u2", "fullName": "Second Senior", "category": "senior", "city": "Vashi"},
        {"bookingId": "u3", "fullName": "Third Senior", "category": "senior", "city": "Vashi"},
    ]
    heap = build_priority_heap(users)
    popped = [pop_next_user(heap)[1]["fullName"] for _ in range(3)]
    assert popped == ["First Senior", "Second Senior", "Third Senior"]


def test_hospital_capacity_never_exceeded():
    # Single hospital in Nerul has young limit = 5
    hospitals = _make_hospitals()
    users = [
        {
            "_id": f"id_{i}",
            "bookingId": f"b_{i}",
            "fullName": f"Young {i}",
            "category": "young",
            "city": "Nerul",
            "status": "pending",
        }
        for i in range(8)
    ]
    base_dt = datetime(2026, 12, 10, 9, 0, 0)
    res = schedule_pending_users(hospitals, users, base_dt=base_dt)

    assert res["newlyScheduledCount"] == HOSPITAL_LIMITS["young"]
    assert res["unassignedCount"] == 3
    scheduled_nerul = [
        s for s in res["scheduledUsers"] if s["hospital"] == "Nerul Clinic"
    ]
    assert len(scheduled_nerul) == 5


def test_city_matching_word_boundary_and_blank_safe():
    hospitals = _make_hospitals()
    assert len(find_city_hospitals("vashi", hospitals)) == 1
    assert find_city_hospitals("vashi", hospitals)[0]["Hospital Name"] == "Vashi Care"
    assert find_city_hospitals("", hospitals) == []
    assert find_city_hospitals("   ", hospitals) == []
    assert find_city_hospitals("Pune", hospitals) == []


def test_valid_non_conflicting_slots_within_operating_hours():
    hospitals = _make_hospitals()
    users = [
        {
            "_id": f"id_{i}",
            "bookingId": f"b_{i}",
            "fullName": f"Infant {i}",
            "category": "infant",
            "city": "Vashi",
            "status": "pending",
        }
        for i in range(6)
    ]
    base_dt = datetime(2026, 12, 10, 16, 30, 0)
    res = schedule_pending_users(hospitals, users, base_dt=base_dt)

    slots = []
    for s in res["scheduledUsers"]:
        assert s["status"] == "scheduled"
        dt = datetime.strptime(s["scheduledTime"], "%Y-%m-%d %H:%M:%S")
        assert OPERATING_START_HOUR <= dt.hour < OPERATING_END_HOUR
        slots.append(s["scheduledTime"])

    # No duplicate slots at Vashi Care
    assert len(slots) == len(set(slots))
    # Rolled over past 17:00 onto next day 09:00
    assert any(t.startswith("2026-12-11 09:") for t in slots)


def test_repeated_scheduling_preserves_existing_assignments():
    hospitals = _make_hospitals()
    users = [
        {
            "_id": "id_1",
            "bookingId": "b_1",
            "fullName": "Infant One",
            "category": "infant",
            "city": "Vashi",
            "status": "pending",
        }
    ]
    first_run = schedule_pending_users(
        hospitals, users, base_dt=datetime(2026, 12, 10, 9, 0, 0)
    )
    assert first_run["newlyScheduledCount"] == 1
    # Apply update in-memory
    for doc, fields in first_run["updates"]:
        doc.update(fields)

    second_run = schedule_pending_users(
        hospitals, users, base_dt=datetime(2026, 12, 10, 11, 0, 0)
    )
    assert second_run["newlyScheduledCount"] == 0
    assert second_run["alreadyScheduledCount"] == 1
    assert second_run["updates"] == []
    assert users[0]["scheduledTime"] == "2026-12-10 09:00:00"


def test_no_matching_hospital_remains_unassigned():
    hospitals = _make_hospitals()
    users = [
        {
            "_id": "id_1",
            "bookingId": "b_1",
            "fullName": "Remote User",
            "category": "elder",
            "city": "Pune",
            "status": "pending",
        }
    ]
    res = schedule_pending_users(hospitals, users)
    assert res["unassignedCount"] == 1
    assert res["scheduledUsers"][0]["hospital"] == "No hospital in your city"
    assert res["scheduledUsers"][0]["status"] == "unassigned"


def test_unsupported_category_handled_safely():
    hospitals = _make_hospitals()
    users = [
        {
            "_id": "id_1",
            "bookingId": "b_1",
            "fullName": "Legacy Adult",
            "category": "adult",
            "city": "Vashi",
            "status": "pending",
        },
        {
            "_id": "id_2",
            "bookingId": "b_2",
            "fullName": "Valid Infant",
            "category": "infant",
            "city": "Vashi",
            "status": "pending",
        },
    ]
    res = schedule_pending_users(hospitals, users, base_dt=datetime(2026, 12, 10, 9, 0, 0))
    assert res["newlyScheduledCount"] == 1
    assert res["unassignedCount"] == 1
    by_name = {s["user"]: s for s in res["scheduledUsers"]}
    assert by_name["Legacy Adult"]["status"] == "unassigned"
    assert by_name["Valid Infant"]["status"] == "scheduled"

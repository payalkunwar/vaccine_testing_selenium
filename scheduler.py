"""DSA Priority Queue (Min-Heap) Vaccination Appointment Scheduler.

Why a Min-Heap (`heapq`) is used:
    In vaccination scheduling, applicants belong to priority tiers where higher-risk
    groups (infants and seniors) must be allocated scarce hospital slots before lower-risk
    groups (elders and young adults). A Min-Heap supports O(log n) insertion and O(log n)
    extraction of the highest-priority applicant (lowest priority rank), while a
    monotonically increasing sequence index guarantees deterministic FIFO tie-breaking
    among applicants of equal priority.

Time Complexity Analysis:
    Let U = number of pending users to schedule,
        H = total number of hospitals,
        H_c = hospitals matching a user's city (H_c <= H),
        S = number of existing scheduled appointments.
    1. Pre-loading hospital capacity & occupied slots from existing appointments: O(S + H)
    2. Inserting U pending users into the Min-Heap (`heapq.heappush`): O(U log U)
    3. Extracting U users from the Min-Heap (`heapq.heappop`): O(U log U)
    4. Per extracted user: filtering city hospitals O(H), round-robin capacity check
       O(H_c), and finding the next free 15-minute slot O(1 + k) where k is the number
       of already-occupied slots at the selected hospital (bounded by daily capacity).
    Overall Complexity: O(S + U log U + U * H) time, O(U + H + S) space.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import heapq
import re
from typing import Any

# Standardized age/risk categories in descending priority (0 = highest priority)
PRIORITY_ORDER = ["infant", "senior", "elder", "young"]
PRIORITY_RANK = {cat: idx for idx, cat in enumerate(PRIORITY_ORDER)}

# Maximum appointment capacity per hospital per category
HOSPITAL_LIMITS = {
    "infant": 10,
    "senior": 10,
    "elder": 5,
    "young": 5,
}

# Supported vaccines per standardized category (kept consistent with frontend)
VACCINES_BY_CATEGORY = {
    "infant": [
        "BCG",
        "OPV",
        "IPV",
        "DTwP",
        "Hepatitis B",
        "Hib",
        "Rotavirus",
        "MMR",
        "Varicella",
        "Corbevax",
    ],
    "senior": [
        "Covishield",
        "Covaxin",
        "Influenza",
        "Pneumococcal",
        "Typhoid",
        "Hepatitis A/B",
    ],
    "elder": [
        "Covishield",
        "Covaxin",
        "Influenza",
        "Pneumococcal",
        "Typhoid",
        "Hepatitis A/B",
    ],
    "young": [
        "Covishield",
        "Covaxin",
        "Sputnik",
        "Influenza",
        "Typhoid",
        "Hepatitis A/B",
        "MMR",
    ],
}

# Hospital operating hours policy: 09:00 to 17:00 in 15-minute slots (32 slots/day)
OPERATING_START_HOUR = 9
OPERATING_END_HOUR = 17
SLOT_INTERVAL_MINUTES = 15

UNASSIGNED_HOSPITAL_LABELS = {
    "",
    "Not Assigned Yet",
    "No hospital in your city",
    "No slot available",
    "No slot available in your city",
}


def calculate_priority(category: str) -> int:
    """Return numeric Min-Heap priority rank for a category (lower = higher priority).

    Time Complexity: O(1) dictionary lookup.
    """
    normalized = (category or "").strip().lower()
    return PRIORITY_RANK.get(normalized, len(PRIORITY_ORDER))


def build_priority_heap(users: list[dict[str, Any]]) -> list[tuple[int, int, str, dict[str, Any]]]:
    """Insert pending users into a Min-Heap ordered by (priority_rank, sequence_idx, key).

    Including `sequence_idx` ensures deterministic FIFO ordering for users with equal
    priority because Python's `heapq` compares tuple elements left-to-right and will
    never need to compare user dicts.

    Time Complexity: O(U log U) for U users.
    """
    heap: list[tuple[int, int, str, dict[str, Any]]] = []
    for seq, user in enumerate(users):
        rank = calculate_priority(user.get("category", ""))
        stable_key = str(user.get("bookingId") or user.get("_id") or seq)
        heapq.heappush(heap, (rank, seq, stable_key, user))
    return heap


def pop_next_user(
    heap: list[tuple[int, int, str, dict[str, Any]]]
) -> tuple[int, dict[str, Any]]:
    """Extract and return (priority_rank, user) for the highest-priority applicant.

    Time Complexity: O(log U).
    """
    rank, _, _, user = heapq.heappop(heap)
    return rank, user


def find_city_hospitals(city: str, hospitals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return hospitals whose Address or City field matches `city` on a word boundary.

    Returns an empty list when `city` is blank or invalid.
    Time Complexity: O(H) for H hospitals.
    """
    city_clean = (city or "").strip()
    if len(city_clean) < 2:
        return []

    pattern = re.compile(r"\b" + re.escape(city_clean) + r"\b", re.IGNORECASE)
    matches = []
    for hospital in hospitals:
        address = str(hospital.get("Address", ""))
        explicit_city = str(hospital.get("City", ""))
        if pattern.search(address) or (explicit_city and pattern.search(explicit_city)):
            matches.append(hospital)
    return matches


def is_actively_scheduled(user_doc: dict[str, Any]) -> bool:
    """Return True if a booking document already holds a valid scheduled hospital & slot."""
    status = (user_doc.get("status") or "").strip().lower()
    if status == "cancelled":
        return False
    hospital = (user_doc.get("suggestedHospital") or "").strip()
    scheduled_time = (user_doc.get("scheduledTime") or "").strip()
    if status == "scheduled" and hospital not in UNASSIGNED_HOSPITAL_LABELS:
        return True
    # Backward compatibility for legacy records without explicit status
    if not status and hospital not in UNASSIGNED_HOSPITAL_LABELS and scheduled_time not in ("", "-", "N/A"):
        return True
    return False


def initialize_hospital_state(
    hospitals: list[dict[str, Any]],
    existing_users: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, int]], dict[str, set[str]]]:
    """Initialize hospital category usage counts and occupied slot sets ONCE per run.

    Pre-populates usage from already-scheduled records in MongoDB so hospital
    capacity is never exceeded and existing slots are never double-booked.

    Time Complexity: O(H + S) where S is existing bookings.
    """
    hospital_capacity: dict[str, dict[str, int]] = {}
    occupied_slots: dict[str, set[str]] = {}

    for hospital in hospitals:
        name = hospital.get("Hospital Name")
        if name:
            hospital_capacity[name] = {cat: 0 for cat in HOSPITAL_LIMITS}
            occupied_slots[name] = set()

    for user in existing_users:
        if not is_actively_scheduled(user):
            continue
        h_name = user.get("suggestedHospital", "")
        cat = (user.get("category") or "").strip().lower()
        slot_str = (user.get("scheduledTime") or "").strip()

        if h_name in hospital_capacity:
            if cat in HOSPITAL_LIMITS:
                hospital_capacity[h_name][cat] += 1
            if slot_str and slot_str not in ("-", "N/A"):
                occupied_slots[h_name].add(slot_str)

    return hospital_capacity, occupied_slots


def select_hospital_with_capacity(
    city_hospitals: list[dict[str, Any]],
    category: str,
    hospital_capacity: dict[str, dict[str, int]],
    start_index: int = 0,
) -> tuple[str | None, int]:
    """Select the next city hospital with remaining capacity using round-robin rotation.

    Returns (hospital_name, next_round_robin_index). If `category` is unsupported
    or all matching hospitals are full, returns (None, start_index).

    Time Complexity: O(H_c) where H_c is the number of hospitals in the city.
    """
    cat = (category or "").strip().lower()
    if cat not in HOSPITAL_LIMITS or not city_hospitals:
        return None, start_index

    n = len(city_hospitals)
    for offset in range(n):
        idx = (start_index + offset) % n
        h_name = city_hospitals[idx].get("Hospital Name")
        if not h_name or h_name not in hospital_capacity:
            continue
        if hospital_capacity[h_name][cat] < HOSPITAL_LIMITS[cat]:
            return h_name, (idx + 1) % n

    return None, start_index


def _align_to_operating_hours(dt: datetime) -> datetime:
    """Round `dt` up to the next 15-minute slot within 09:00-17:00 operating hours."""
    # Round up to next SLOT_INTERVAL_MINUTES boundary
    discard = timedelta(
        minutes=dt.minute % SLOT_INTERVAL_MINUTES,
        seconds=dt.second,
        microseconds=dt.microsecond,
    )
    if discard > timedelta(0):
        dt = dt - discard + timedelta(minutes=SLOT_INTERVAL_MINUTES)
    else:
        dt = dt.replace(second=0, microsecond=0)

    start_today = dt.replace(hour=OPERATING_START_HOUR, minute=0, second=0, microsecond=0)
    end_today = dt.replace(hour=OPERATING_END_HOUR, minute=0, second=0, microsecond=0)

    if dt < start_today:
        return start_today
    if dt >= end_today:
        return (start_today + timedelta(days=1))
    return dt


def assign_next_available_slot(
    hospital_name: str,
    occupied_slots: dict[str, set[str]],
    base_dt: datetime | None = None,
) -> str:
    """Assign the earliest non-conflicting 15-minute slot within hospital operating hours.

    Mutates `occupied_slots[hospital_name]` to reserve the assigned timestamp.
    """
    current = _align_to_operating_hours(base_dt or datetime.now())
    hospital_occupied = occupied_slots.setdefault(hospital_name, set())

    while True:
        slot_str = current.strftime("%Y-%m-%d %H:%M:%S")
        if slot_str not in hospital_occupied:
            hospital_occupied.add(slot_str)
            return slot_str

        current += timedelta(minutes=SLOT_INTERVAL_MINUTES)
        if current.hour >= OPERATING_END_HOUR:
            current = (current + timedelta(days=1)).replace(
                hour=OPERATING_START_HOUR, minute=0, second=0, microsecond=0
            )


def _format_slot_reason(category: str, rank: int, hospital_name: str) -> str:
    """Create a human-readable explanation of why this hospital and slot were chosen."""
    return (
        f"Priority tier #{rank + 1} ('{category}') assigned earliest open "
        f"{SLOT_INTERVAL_MINUTES}-min slot during operating hours "
        f"({OPERATING_START_HOUR:02d}:00-{OPERATING_END_HOUR:02d}:00) at {hospital_name}."
    )


def schedule_pending_users(
    hospitals: list[dict[str, Any]],
    all_users: list[dict[str, Any]],
    base_dt: datetime | None = None,
) -> dict[str, Any]:
    """Run the Min-Heap scheduling algorithm over all unscheduled user bookings.

    Already-scheduled and cancelled bookings are preserved, and their capacity/slots
    are accounted for before processing pending bookings in priority order.

    Returns a dict with:
        - `updates`: list of (user_doc, update_fields_dict) to persist in MongoDB
        - `scheduledUsers`: formatted assignment summaries for API/UI display
        - `alreadyScheduledCount`: count of previously scheduled bookings preserved
        - `newlyScheduledCount`: count of bookings assigned a hospital in this run
        - `unassignedCount`: count of bookings left unassigned due to no city/capacity
        - `hospitalSummary`: per-hospital capacity usage after scheduling
    """
    hospital_capacity, occupied_slots = initialize_hospital_state(hospitals, all_users)

    pending_users: list[dict[str, Any]] = []
    already_scheduled: list[dict[str, Any]] = []

    for user in all_users:
        status = (user.get("status") or "").strip().lower()
        if status == "cancelled":
            continue
        if is_actively_scheduled(user):
            already_scheduled.append(user)
        else:
            pending_users.append(user)

    heap = build_priority_heap(pending_users)
    city_rr_index: dict[str, int] = {}
    updates: list[tuple[dict[str, Any], dict[str, Any]]] = []
    scheduled_results: list[dict[str, Any]] = []

    newly_scheduled_count = 0
    unassigned_count = 0
    anchor_dt = _align_to_operating_hours(base_dt or datetime.now())

    while heap:
        rank, user = pop_next_user(heap)
        category = (user.get("category") or "").strip().lower()
        user_city = (user.get("city") or "").strip()
        city_key = user_city.lower()
        full_name = user.get("fullName", "Unknown")

        if category not in HOSPITAL_LIMITS:
            reason = f"Unsupported category '{category or 'empty'}'."
            update_fields = {
                "suggestedHospital": "Unsupported category",
                "scheduledTime": "-",
                "slotReason": reason,
                "status": "unassigned",
            }
            updates.append((user, update_fields))
            scheduled_results.append({
                "bookingId": user.get("bookingId") or str(user.get("_id", "")),
                "user": full_name,
                "city": user_city,
                "category": category,
                "hospital": "Unsupported category",
                "scheduledTime": "-",
                "status": "unassigned",
                "slotReason": reason,
            })
            unassigned_count += 1
            continue

        city_hospitals = find_city_hospitals(user_city, hospitals)
        if not city_hospitals:
            reason = f"No hospital found matching city '{user_city}'."
            update_fields = {
                "suggestedHospital": "No hospital in your city",
                "scheduledTime": "-",
                "slotReason": reason,
                "status": "unassigned",
            }
            updates.append((user, update_fields))
            scheduled_results.append({
                "bookingId": user.get("bookingId") or str(user.get("_id", "")),
                "user": full_name,
                "city": user_city,
                "category": category,
                "hospital": "No hospital in your city",
                "scheduledTime": "-",
                "status": "unassigned",
                "slotReason": reason,
            })
            unassigned_count += 1
            continue

        start_idx = city_rr_index.get(city_key, 0)
        assigned_hospital, next_idx = select_hospital_with_capacity(
            city_hospitals, category, hospital_capacity, start_idx
        )
        city_rr_index[city_key] = next_idx

        if not assigned_hospital:
            reason = f"All hospitals in '{user_city}' have exhausted capacity for '{category}'."
            update_fields = {
                "suggestedHospital": "No slot available in your city",
                "scheduledTime": "-",
                "slotReason": reason,
                "status": "unassigned",
            }
            updates.append((user, update_fields))
            scheduled_results.append({
                "bookingId": user.get("bookingId") or str(user.get("_id", "")),
                "user": full_name,
                "city": user_city,
                "category": category,
                "hospital": "No slot available in your city",
                "scheduledTime": "-",
                "status": "unassigned",
                "slotReason": reason,
            })
            unassigned_count += 1
            continue

        # Increment hospital capacity usage and assign a non-conflicting slot
        hospital_capacity[assigned_hospital][category] += 1
        scheduled_time = assign_next_available_slot(assigned_hospital, occupied_slots, anchor_dt)
        reason = _format_slot_reason(category, rank, assigned_hospital)

        update_fields = {
            "suggestedHospital": assigned_hospital,
            "scheduledTime": scheduled_time,
            "slotReason": reason,
            "status": "scheduled",
        }
        updates.append((user, update_fields))
        scheduled_results.append({
            "bookingId": user.get("bookingId") or str(user.get("_id", "")),
            "user": full_name,
            "city": user_city,
            "category": category,
            "hospital": assigned_hospital,
            "scheduledTime": scheduled_time,
            "status": "scheduled",
            "slotReason": reason,
        })
        newly_scheduled_count += 1

    # Include preserved already-scheduled bookings in display output after newly scheduled ones
    for user in already_scheduled:
        scheduled_results.append({
            "bookingId": user.get("bookingId") or str(user.get("_id", "")),
            "user": user.get("fullName", "Unknown"),
            "city": user.get("city", ""),
            "category": (user.get("category") or "").lower(),
            "hospital": user.get("suggestedHospital", "Not Assigned Yet"),
            "scheduledTime": user.get("scheduledTime", "-"),
            "status": "scheduled",
            "slotReason": user.get("slotReason") or "Previously scheduled booking preserved.",
        })

    hospital_summary = build_hospital_capacity_summary(hospitals, hospital_capacity)

    return {
        "updates": updates,
        "scheduledUsers": scheduled_results,
        "alreadyScheduledCount": len(already_scheduled),
        "newlyScheduledCount": newly_scheduled_count,
        "unassignedCount": unassigned_count,
        "hospitalSummary": hospital_summary,
    }


def schedule_single_booking(
    booking_doc: dict[str, Any],
    hospitals: list[dict[str, Any]],
    existing_users: list[dict[str, Any]],
    base_dt: datetime | None = None,
) -> dict[str, Any]:
    """Schedule one newly submitted booking using the same Min-Heap & capacity rules."""
    hospital_capacity, occupied_slots = initialize_hospital_state(hospitals, existing_users)
    heap = build_priority_heap([booking_doc])
    rank, user = pop_next_user(heap)

    category = (user.get("category") or "").strip().lower()
    user_city = (user.get("city") or "").strip()

    if category not in HOSPITAL_LIMITS:
        return {
            "suggestedHospital": "Unsupported category",
            "scheduledTime": "-",
            "slotReason": f"Unsupported category '{category}'.",
            "status": "unassigned",
        }

    city_hospitals = find_city_hospitals(user_city, hospitals)
    if not city_hospitals:
        return {
            "suggestedHospital": "No hospital in your city",
            "scheduledTime": "-",
            "slotReason": f"No hospital found matching city '{user_city}'.",
            "status": "unassigned",
        }

    assigned_hospital, _ = select_hospital_with_capacity(
        city_hospitals, category, hospital_capacity, 0
    )
    if not assigned_hospital:
        return {
            "suggestedHospital": "No slot available in your city",
            "scheduledTime": "-",
            "slotReason": f"All hospitals in '{user_city}' have exhausted capacity for '{category}'.",
            "status": "unassigned",
        }

    anchor_dt = _align_to_operating_hours(base_dt or datetime.now())
    hospital_capacity[assigned_hospital][category] += 1
    scheduled_time = assign_next_available_slot(assigned_hospital, occupied_slots, anchor_dt)
    return {
        "suggestedHospital": assigned_hospital,
        "scheduledTime": scheduled_time,
        "slotReason": _format_slot_reason(category, rank, assigned_hospital),
        "status": "scheduled",
    }


def build_hospital_capacity_summary(
    hospitals: list[dict[str, Any]],
    hospital_capacity: dict[str, dict[str, int]],
) -> list[dict[str, Any]]:
    """Build per-hospital capacity breakdown (used, limit, remaining) for dashboard views."""
    total_limit = sum(HOSPITAL_LIMITS.values())
    summary = []
    for hospital in hospitals:
        name = hospital.get("Hospital Name", "")
        used_by_cat = hospital_capacity.get(name, {cat: 0 for cat in HOSPITAL_LIMITS})
        total_used = sum(used_by_cat.values())
        summary.append({
            "hospitalName": name,
            "address": hospital.get("Address", ""),
            "ownershipType": hospital.get("Ownership Type", ""),
            "usedByCategory": dict(used_by_cat),
            "limits": dict(HOSPITAL_LIMITS),
            "totalUsed": total_used,
            "totalLimit": total_limit,
            "remaining": max(0, total_limit - total_used),
        })
    return summary

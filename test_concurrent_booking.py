"""Manual concurrency test for the Pending-request policy.

Run the API first, then set a valid STUDENT_TOKEN and test resource IDs below.
Two overlapping requests should both be accepted as Pending. Faculty approval
must serialize the final decision so only one can become Confirmed.
"""
import os
import uuid
import requests
from concurrent.futures import ThreadPoolExecutor

URL = os.getenv("SPORTSYNC_API_URL", "http://127.0.0.1:8000") + "/bookings/confirm"
TOKEN = os.getenv("STUDENT_TOKEN")
FACILITY_ID = os.getenv("TEST_FACILITY_ID")
EQUIPMENT_ID = os.getenv("TEST_EQUIPMENT_ID") or None

if not TOKEN or not FACILITY_ID:
    raise SystemExit("Set STUDENT_TOKEN and TEST_FACILITY_ID environment variables first.")

headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
request_group = uuid.uuid4().hex[:10]

def payload(suffix):
    return {
        "request_id": f"CONCURRENT-{request_group}-{suffix}",
        "sport": os.getenv("TEST_SPORT", "Badminton"),
        "participants": int(os.getenv("TEST_PARTICIPANTS", "2")),
        "facility_id": FACILITY_ID,
        "booking_date": os.getenv("TEST_BOOKING_DATE", "2027-01-15"),
        "start_time": os.getenv("TEST_START_TIME", "09:00:00"),
        "end_time": os.getenv("TEST_END_TIME", "10:00:00"),
        "equipment_id": EQUIPMENT_ID,
        "equipment_quantity": int(os.getenv("TEST_EQUIPMENT_QUANTITY", "1")) if EQUIPMENT_ID else 0,
    }

def send(data):
    response = requests.post(URL, json=data, headers=headers, timeout=30)
    return response.status_code, response.json()

with ThreadPoolExecutor(max_workers=2) as pool:
    results = list(pool.map(send, [payload("A"), payload("B")]))

for index, result in enumerate(results, start=1):
    print(f"REQUEST {index}: {result}")

accepted = sum(1 for status, body in results if status == 200 and body.get("booking_status") == "Pending")
print(f"Accepted Pending requests: {accepted}/2 (expected 2 when facility/time is initially free)")


import requests
from concurrent.futures import ThreadPoolExecutor

URL = "http://127.0.0.1:8000/bookings/confirm"

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIzIiwicm9sZSI6IlN0dWRlbnQiLCJpYXQiOjE3OTYxMTY2MjgsImV4cCI6MTc5NjExODQyOH0.z-n_PiMAGhZkrc6YtTo29sN6w-PRwJ-rpobQrdopugo"

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

request_a = {
    "request_id": "TEST-CONCURRENT-A",
    "sport": "Cricket",
    "participants": 10,
    "facility_id": "FAC-403f514f076f40f587d3",
    "booking_date": "2026-12-03",
    "start_time": "09:00:00",
    "end_time": "10:00:00",
    "equipment_id": "EQP-c8c0b1a40de1481eb02e",
    "equipment_quantity": 2
}

request_b = {
    "request_id": "TEST-CONCURRENT-B",
    "sport": "Cricket",
    "participants": 10,
    "facility_id": "FAC-403f514f076f40f587d3",
    "booking_date": "2026-12-03",
    "start_time": "09:00:00",
    "end_time": "10:00:00",
    "equipment_id": "EQP-c8c0b1a40de1481eb02e",
    "equipment_quantity": 2
}

def send_booking(data):
    try:
        response = requests.post(
            URL,
            json=data,
            headers=headers,
            timeout=30
        )
        return response.status_code, response.json()
    except Exception as error:
        return "ERROR", str(error)

with ThreadPoolExecutor(max_workers=2) as executor:
    future_a = executor.submit(send_booking, request_a)
    future_b = executor.submit(send_booking, request_b)

    result_a = future_a.result()
    result_b = future_b.result()

print("\n========== REQUEST A ==========")
print(result_a)

print("\n========== REQUEST B ==========")
print(result_b)

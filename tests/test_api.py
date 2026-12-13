"""End-to-end verification script for Assignment 3 Part D1 test cases."""

import json
import subprocess
import sys
import time
from pathlib import Path

import httpx

BASE_URL = "http://127.0.0.1:8000/api"
ROOT_DIR = Path(__file__).resolve().parent.parent
RESULTS_PATH = ROOT_DIR / "evidence" / "test_results.json"


def run_docker(*args: str) -> None:
    subprocess.run(["docker", *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def main() -> int:
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    results = []
    sample_payloads = {}

    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        # Ensure clean slate for studentId 1001 if left over
        client.delete("/students/1001")

        # 1. Create a valid student; confirm it appears in database
        create_payload = {
            "studentId": 1001,
            "name": "Ali Khan",
            "department": "CS",
            "semester": 5,
            "email": "ali@example.edu",
            "cgpa": 3.45,
        }
        r1 = client.post("/students", json=create_payload)
        assert r1.status_code == 201, f"Expected 201, got {r1.status_code}: {r1.text}"
        r1_get = client.get("/students/1001")
        assert r1_get.status_code == 200 and r1_get.json()["name"] == "Ali Khan"
        sample_payloads["POST /api/students"] = {"request": create_payload, "status": r1.status_code, "response": r1.json()}
        results.append({
            "id": "D1-1",
            "testCase": "Create a valid student (studentId 1001)",
            "expected": "HTTP 201 Created and persisted in UniversityDB.students",
            "actual": f"HTTP {r1.status_code}; GET /api/students/1001 returned '{r1_get.json()['name']}'",
            "status": "PASS",
        })

        # 2. Create a duplicate studentId; confirm rejection (409)
        r2 = client.post("/students", json=create_payload)
        assert r2.status_code == 409, f"Expected 409, got {r2.status_code}: {r2.text}"
        results.append({
            "id": "D1-2",
            "testCase": "Create a duplicate studentId (1001)",
            "expected": "HTTP 409 Conflict",
            "actual": f"HTTP {r2.status_code}: {r2.json()['detail']}",
            "status": "PASS",
        })

        # 3. Search by name and filter by department
        r3 = client.get("/students", params={"search": "Ali", "department": "CS", "page": 1, "limit": 10})
        assert r3.status_code == 200
        ids = [item["studentId"] for item in r3.json()["data"]]
        assert 1001 in ids, f"Expected 1001 in search results, got {ids}"
        sample_payloads["GET /api/students"] = {"status": r3.status_code, "response": r3.json()}
        results.append({
            "id": "D1-3",
            "testCase": "Search by name ('Ali') and filter by department ('CS')",
            "expected": "HTTP 200 with matching student records including 1001",
            "actual": f"HTTP {r3.status_code}; matched {len(ids)} record(s), studentIds={ids}",
            "status": "PASS",
        })

        # 4. Retrieve a student by studentId
        r4 = client.get("/students/1001")
        assert r4.status_code == 200 and r4.json()["studentId"] == 1001
        sample_payloads["GET /api/students/1001"] = {"status": r4.status_code, "response": r4.json()}
        results.append({
            "id": "D1-4",
            "testCase": "Retrieve student by studentId (1001)",
            "expected": "HTTP 200 with student 1001 document",
            "actual": f"HTTP {r4.status_code}; returned studentId={r4.json()['studentId']}",
            "status": "PASS",
        })

        # 5. Update department and CGPA; verify persisted values
        update_payload = {"department": "SE", "cgpa": 3.85}
        r5 = client.put("/students/1001", json=update_payload)
        assert r5.status_code == 200
        r5_get = client.get("/students/1001")
        assert r5_get.json()["department"] == "SE" and r5_get.json()["cgpa"] == 3.85
        sample_payloads["PUT /api/students/1001"] = {"request": update_payload, "status": r5.status_code, "response": r5.json()}
        results.append({
            "id": "D1-5",
            "testCase": "Update department ('SE') and CGPA (3.85) for student 1001",
            "expected": "HTTP 200 and persisted values verified via GET",
            "actual": f"HTTP {r5.status_code}; persisted department='{r5_get.json()['department']}', cgpa={r5_get.json()['cgpa']}",
            "status": "PASS",
        })

        # 6. Submit invalid semester and invalid CGPA; confirm validation
        invalid_payload = {
            "studentId": 1002,
            "name": "Invalid Student",
            "department": "CS",
            "semester": 9,
            "email": "invalid@example.edu",
            "cgpa": 4.5,
        }
        r6 = client.post("/students", json=invalid_payload)
        assert r6.status_code == 400, f"Expected 400, got {r6.status_code}: {r6.text}"
        results.append({
            "id": "D1-6",
            "testCase": "Submit invalid semester (9) and invalid CGPA (4.5)",
            "expected": "HTTP 400 Bad Request with field validation errors",
            "actual": f"HTTP {r6.status_code}; {r6.json()['detail']} ({len(r6.json()['errors'])} field error(s))",
            "status": "PASS",
        })

        # 7. Delete a student after confirmation
        r7 = client.delete("/students/1001")
        assert r7.status_code == 200
        r7_get = client.get("/students/1001")
        assert r7_get.status_code == 404
        sample_payloads["DELETE /api/students/1001"] = {"status": r7.status_code, "response": r7.json()}
        results.append({
            "id": "D1-7",
            "testCase": "Delete student 1001 and verify removal",
            "expected": "HTTP 200 OK and subsequent GET returns 404",
            "actual": f"HTTP {r7.status_code}: {r7.json()['message']}; subsequent GET returned HTTP {r7_get.status_code}",
            "status": "PASS",
        })

        # 8. Request a non-existent student; verify 404
        r8 = client.get("/students/999999")
        assert r8.status_code == 404
        results.append({
            "id": "D1-8",
            "testCase": "Request non-existent student (999999)",
            "expected": "HTTP 404 Not Found",
            "actual": f"HTTP {r8.status_code}: {r8.json()['detail']}",
            "status": "PASS",
        })

        # 9. Temporarily stop mongos; show graceful error handling, then restore and verify recovery
        run_docker("stop", "mongo-mongos")
        try:
            r9_health_down = client.get("/health")
            r9_list_down = client.get("/students")
            assert r9_health_down.status_code == 503, f"Expected 503, got {r9_health_down.status_code}"
            assert r9_list_down.status_code == 503, f"Expected 503, got {r9_list_down.status_code}"
            assert "traceback" not in r9_list_down.text.lower()
        finally:
            run_docker("start", "mongo-mongos")

        # Wait for mongos recovery
        recovered = False
        for _ in range(30):
            r_up = client.get("/health")
            if r_up.status_code == 200 and r_up.json().get("mongodb") == "connected":
                recovered = True
                break
            time.sleep(1)

        assert recovered, "mongos did not recover in time"
        r9_list_up = client.get("/students")
        assert r9_list_up.status_code == 200
        sample_payloads["GET /api/health"] = {"status": 200, "response": r_up.json()}
        results.append({
            "id": "D1-9",
            "testCase": "Stop mongos, verify graceful error handling, restore mongos, verify recovery",
            "expected": "HTTP 503 sanitized JSON while down; HTTP 200 after restore",
            "actual": (
                f"While stopped: /api/health={r9_health_down.status_code}, "
                f"/api/students={r9_list_down.status_code} ('{r9_list_down.json()['detail']}'). "
                f"After restore: /api/health=200 (connected), /api/students=200."
            ),
            "status": "PASS",
        })

    output = {"results": results, "samplePayloads": sample_payloads}
    RESULTS_PATH.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"All {len(results)} D1 tests PASSED. Evidence saved to {RESULTS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


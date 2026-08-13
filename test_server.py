import json
import sys
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


BASE_URL = "http://127.0.0.1:8000"


def request(method, path):
    """
    Send an HTTP request to our FastAPI server.

    Returns:
        status_code, response_body
    """

    url = BASE_URL + path

    req = Request(
        url=url,
        method=method,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urlopen(req) as response:
            status = response.status
            body = response.read().decode()

            if body:
                return status, json.loads(body)

            return status, {}

    except HTTPError as error:
        body = error.read().decode()

        if body:
            try:
                body = json.loads(body)
            except json.JSONDecodeError:
                pass
        else:
            body = {}

        return error.code, body

    except URLError:
        print("\n❌ Cannot connect to the server.")
        print("Make sure FastAPI is running on:")
        print(BASE_URL)
        sys.exit(1)


def check(condition, message):
    """
    Print PASS if condition is true.
    Stop the script if condition is false.
    """

    if condition:
        print(f"✅ PASS: {message}")
    else:
        print(f"❌ FAIL: {message}")
        sys.exit(1)


def main():
    print("=" * 60)
    print("TOKEN ORCHESTRATOR TEST")
    print("=" * 60)

    # -----------------------------------------------------
    # 1. CREATE FIRST KEY
    # -----------------------------------------------------

    print("\n1. Creating first key...")

    status, body = request("POST", "/keys")

    check(
        status == 201,
        "POST /keys returns 201"
    )

    check(
        "keyId" in body,
        "Response contains keyId"
    )

    key1 = body["keyId"]

    print("   Key 1:", key1)

    # -----------------------------------------------------
    # 2. CREATE SECOND KEY
    # -----------------------------------------------------

    print("\n2. Creating second key...")

    status, body = request("POST", "/keys")

    check(
        status == 201,
        "Second key created successfully"
    )

    key2 = body["keyId"]

    print("   Key 2:", key2)

    check(
        key1 != key2,
        "Generated keys are unique"
    )

    # -----------------------------------------------------
    # 3. CHECK INITIAL STATE
    # -----------------------------------------------------

    print("\n3. Checking initial key state...")

    status, body = request(
        "GET",
        f"/keys/{key1}"
    )

    check(
        status == 200,
        "GET /keys/{id} returns 200"
    )

    check(
        body["isBlocked"] is False,
        "New key is initially available"
    )

    check(
        body["blockedAt"] is None,
        "New key has no blockedAt value"
    )

    # -----------------------------------------------------
    # 4. ALLOCATE FIRST AVAILABLE KEY
    # -----------------------------------------------------

    print("\n4. Allocating a random key...")

    status, body = request(
        "GET",
        "/keys"
    )

    check(
        status == 200,
        "GET /keys returns an available key"
    )

    allocated1 = body["keyId"]

    print("   Allocated:", allocated1)

    check(
        allocated1 in (key1, key2),
        "Returned key belongs to created keys"
    )

    # -----------------------------------------------------
    # 5. VERIFY IT IS BLOCKED
    # -----------------------------------------------------

    print("\n5. Checking allocated key is blocked...")

    status, body = request(
        "GET",
        f"/keys/{allocated1}"
    )

    check(
        status == 200,
        "Allocated key still exists"
    )

    check(
        body["isBlocked"] is True,
        "Allocated key is blocked"
    )

    check(
        body["blockedAt"] is not None,
        "blockedAt was recorded"
    )

    # -----------------------------------------------------
    # 6. ALLOCATE SECOND KEY
    # -----------------------------------------------------

    print("\n6. Allocating second key...")

    status, body = request(
        "GET",
        "/keys"
    )

    check(
        status == 200,
        "Second available key can be allocated"
    )

    allocated2 = body["keyId"]

    print("   Allocated:", allocated2)

    check(
        allocated1 != allocated2,
        "Same key was not assigned twice"
    )

    # -----------------------------------------------------
    # 7. NO AVAILABLE KEYS SHOULD REMAIN
    # -----------------------------------------------------

    print("\n7. Checking unavailable pool...")

    status, body = request(
        "GET",
        "/keys"
    )

    check(
        status == 404,
        "GET /keys returns 404 when all keys are blocked"
    )

    # -----------------------------------------------------
    # 8. MANUALLY UNBLOCK FIRST KEY
    # -----------------------------------------------------

    print("\n8. Manually unblocking first allocated key...")

    status, body = request(
        "PUT",
        f"/keys/{allocated1}"
    )

    check(
        status == 200,
        "PUT /keys/{id} successfully unblocks key"
    )

    # -----------------------------------------------------
    # 9. VERIFY UNBLOCK
    # -----------------------------------------------------

    print("\n9. Verifying key is available again...")

    status, body = request(
        "GET",
        f"/keys/{allocated1}"
    )

    check(
        status == 200,
        "Unblocked key still exists"
    )

    check(
        body["isBlocked"] is False,
        "Key is no longer blocked"
    )

    check(
        body["blockedAt"] is None,
        "blockedAt is cleared"
    )

    # -----------------------------------------------------
    # 10. TEST KEEPALIVE
    # -----------------------------------------------------

    print("\n10. Testing keepalive...")

    status, body = request(
        "PUT",
        f"/keepalive/{allocated1}"
    )

    check(
        status == 200,
        "PUT /keepalive/{id} succeeds"
    )

    # -----------------------------------------------------
    # 11. IT SHOULD BE ALLOCATABLE AGAIN
    # -----------------------------------------------------

    print("\n11. Allocating released key again...")

    status, body = request(
        "GET",
        "/keys"
    )

    check(
        status == 200,
        "Released key can be allocated again"
    )

    check(
        body["keyId"] == allocated1,
        "Correct released key was returned"
    )

    # -----------------------------------------------------
    # 12. DELETE BOTH KEYS
    # -----------------------------------------------------

    print("\n12. Deleting keys...")

    status, body = request(
        "DELETE",
        f"/keys/{key1}"
    )

    check(
        status == 200,
        "First key deleted successfully"
    )

    status, body = request(
        "DELETE",
        f"/keys/{key2}"
    )

    check(
        status == 200,
        "Second key deleted successfully"
    )

    # -----------------------------------------------------
    # 13. VERIFY DELETION
    # -----------------------------------------------------

    print("\n13. Checking deleted key...")

    status, body = request(
        "GET",
        f"/keys/{key1}"
    )

    check(
        status == 404,
        "Deleted key returns 404"
    )

    # -----------------------------------------------------
    # FINISHED
    # -----------------------------------------------------

    print("\n" + "=" * 60)
    print("🎉 ALL TESTS PASSED")
    print("=" * 60)

    print(
        "\nYour main API behavior is working correctly."
    )


if __name__ == "__main__":
    main()
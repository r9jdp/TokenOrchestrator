# Token Orchestrator

A lightweight, in-memory API key orchestration service built with Python and FastAPI.

## About

Token Orchestrator generates UUID keys and manages their lifecycle through a REST API. Clients can request a random available key, inspect its state, release it for reuse, extend its lifetime, or delete it. Allocated keys are blocked for 60 seconds and become available again automatically; keys expire after 5 minutes unless refreshed with a keepalive request.

The project demonstrates resource leasing, timed expiry, and coordination between concurrent requests using a randomized set, min-heaps, and an async lock. All state lives in one server process, with no database or external scheduler, making it useful for learning and prototyping token-pool management.

## Why This Is Interesting

At first glance, this looks like a simple key server. Underneath, it behaves like a miniature resource scheduler:

- Newly generated keys enter an available pool immediately.
- Clients lease keys through random allocation.
- Allocated keys are temporarily blocked so they cannot be handed out twice.
- Blocked keys automatically return to circulation after a cooldown window.
- Keys expire unless the client sends a keepalive signal.
- Manual unblocking and deletion are supported as first-class lifecycle operations.
- Background cleanup keeps the system fresh without requiring user-triggered maintenance.

The result is a clean token coordination layer that models real production concerns: contention, fairness, expiry, state transitions, stale timers, and safe concurrent access.

## Architecture

```text
FastAPI App
   |
   v
KeyService
   |
   +-- dict[str, KeyRecord]       authoritative key registry
   +-- RandomizedSet              O(1) available-key pool
   +-- expiry min-heap            scheduled key deletion
   +-- unblock min-heap           scheduled block release
   +-- asyncio.Lock               async concurrency guard
```

The application is split into focused modules:

| File | Role |
| --- | --- |
| `main.py` | FastAPI routes, lifecycle startup/shutdown, HTTP response mapping |
| `service.py` | Core orchestration engine and lifecycle state transitions |
| `models.py` | Key data model and UTC ISO timestamp serialization |
| `randomized_set.py` | Constant-time random selection/removal data structure |
| `test_server.py` | End-to-end API behavior test script |

## Core Technical Highlights

### Constant-Time Random Allocation

The available-key pool is backed by `RandomizedSet`, a hybrid list-plus-index-map structure:

- `list[str]` stores key IDs for random access.
- `dict[str, int]` tracks each key's index.
- Removal swaps the target with the last element, then pops.

That means key allocation avoids expensive scans. Random selection and removal are both designed around O(1) operations.

### Heap-Based Scheduling

Token Orchestrator uses two min-heaps:

- `expiry_heap` schedules permanent deletion after the key TTL.
- `unblock_heap` schedules automatic release after the block TTL.

This is a lightweight event scheduler. The next event is always at the top, so cleanup work only processes what is actually due.

### Stale Event Protection

Keepalive and manual unblock operations can make old heap entries obsolete. Instead of trying to mutate heap entries in place, the service pushes a fresh event and treats older events as stale when they surface.

That gives the implementation a clean, robust timer strategy:

- no heap search
- no heap mutation
- no fragile cancellation bookkeeping
- simple validation against the current authoritative `KeyRecord`

### Async-Safe State Machine

All key lifecycle mutations are guarded by a single `asyncio.Lock`. This keeps the in-memory data structures consistent across concurrent FastAPI requests and the background cleanup loop.

Existing-key operations and allocation follow the same discipline:

1. acquire the lock
2. process due scheduled events
3. inspect or mutate authoritative state
4. return a clean API result

This makes the service predictable under concurrent access.

### Background Lifecycle Worker

The FastAPI lifespan hook starts a cleanup coroutine when the app boots and cancels it cleanly during shutdown.

The worker wakes at a short interval and processes:

- expired keys
- blocked keys whose cooldown elapsed
- stale heap events left behind by keepalive or manual state changes

The API stays responsive while lifecycle maintenance happens automatically in the background.

## Key Lifecycle

```text
POST /keys
   creates key
   |
   v
available
   |
   | GET /keys
   v
blocked for 60 seconds
   |
   +-- PUT /keys/{id}          manual unblock
   +-- automatic unblock       scheduled release
   |
   v
available again

Any key:
   PUT /keepalive/{id}         extends expiry by 5 minutes
   DELETE /keys/{id}           removes permanently
   no keepalive before TTL     expires automatically
```

## API Reference

### Create a Key

```http
POST /keys
```

Returns `201 Created`.

```json
{
  "keyId": "generated-uuid"
}
```

### Get a Random Available Key

```http
GET /keys
```

Returns an available key and immediately blocks it from reuse.

```json
{
  "keyId": "generated-uuid"
}
```

If no keys are available, returns `404` with an empty body object.

### Inspect a Key

```http
GET /keys/{key_id}
```

```json
{
  "isBlocked": true,
  "blockedAt": "2026-08-13T09:31:10.123456Z",
  "createdAt": "2026-08-13T09:30:00.123456Z"
}
```

### Delete a Key

```http
DELETE /keys/{key_id}
```

Permanently removes a key from the registry and available pool.

### Manually Unblock a Key

```http
PUT /keys/{key_id}
```

Returns a blocked key to the available pool immediately.

### Keep a Key Alive

```http
PUT /keepalive/{key_id}
```

Extends the key's expiry window to 5 minutes from the time of the request.

## Runtime Constants

| Constant | Value | Meaning |
| --- | ---: | --- |
| `KEY_TTL_SECONDS` | `300` | Keys expire after 5 minutes without keepalive |
| `BLOCK_TTL_SECONDS` | `60` | Allocated keys are blocked for 60 seconds |
| `CLEANUP_INTERVAL_SECONDS` | `0.5` | Background lifecycle loop frequency |

## Running Locally

Prerequisites: Git and Python 3 with pip.

Clone the repository and enter its directory:

~~~bash
git clone https://github.com/r9jdp/TokenOrchestrator.git
cd TokenOrchestrator
~~~

Optionally, create and activate a virtual environment on macOS or Linux:

~~~bash
python3 -m venv .venv
source .venv/bin/activate
~~~

On Windows Command Prompt:

~~~bat
py -m venv .venv
.venv\Scripts\activate.bat
~~~

Install the runtime dependencies:

```bash
pip install fastapi uvicorn
```

Start the API:

```bash
uvicorn main:app --reload
```

Run a single worker so all requests share the same in-memory key pool. Restarting the server, including a development reload, clears all keys.

The service will be available at:

```text
http://127.0.0.1:8000
```

FastAPI's generated docs are available at:

```text
http://127.0.0.1:8000/docs
```

## Testing

With the server running, execute:

```bash
python test_server.py
```

The test script walks through the full behavior chain:

- key creation
- uniqueness
- initial availability
- random allocation
- blocked-state verification
- unavailable-pool handling
- manual unblock
- keepalive
- reallocation
- deletion
- missing-key handling

## Design Philosophy

Token Orchestrator keeps the hot path tight.

There is no database layer, no queue, and no external scheduler. Instead, the service uses the right in-memory primitives:

- dictionaries for authoritative lookup
- an indexed randomized set for fast allocation
- heaps for ordered future work
- a single async lock for consistency
- FastAPI lifespan management for clean background execution

That makes the project easy to reason about while still demonstrating the architecture of a real resource leasing system.

## Current Scope

This implementation is intentionally in-memory. Keys and scheduled events are lost when the process stops, and separate workers or server instances have independent key registries. The async lock coordinates access only within a single process.

For a production distributed deployment, the same concepts could be backed by Redis, Postgres, or another shared storage layer so multiple server instances can coordinate against the same key registry.

## Tech Stack

- Python
- FastAPI
- asyncio
- dataclasses
- heapq
- UUID-based key generation
- custom O(1) randomized set

## What Makes It Shine

Token Orchestrator is not just CRUD around keys. It is a carefully scoped lifecycle engine with:

- randomized load distribution
- automatic lease cooldowns
- TTL-driven expiry
- keepalive extension
- stale timer resilience
- concurrent request safety
- clean API boundaries
- zero unnecessary infrastructure

It is a sharp example of how strong data-structure choices can turn a small codebase into a capable orchestration service.

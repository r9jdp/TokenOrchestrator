import asyncio
import heapq
import time
import uuid
from typing import Optional

from models import KeyRecord
from randomized_set import RandomizedSet



KEY_TTL_SECONDS = 5 * 60


BLOCK_TTL_SECONDS = 60


CLEANUP_INTERVAL_SECONDS = 0.5


class KeyService:
    def __init__(self):
     
        self._keys: dict[str, KeyRecord] = {}

   
        self._available = RandomizedSet()

        
        self._expiry_heap: list[tuple[float, str]] = []

        
        self._unblock_heap: list[tuple[float, str]] = []

      
        self._lock = asyncio.Lock()

    async def create_key(self) -> str:
        async with self._lock:
            now = time.time()

            key_id = str(uuid.uuid4())

            key = KeyRecord(
                key_id=key_id,
                created_at=now,
                expires_at=now + KEY_TTL_SECONDS,
            )

            self._keys[key_id] = key

            # Newly created key is immediately available
            self._available.add(key_id)

            # Schedule expiration
            heapq.heappush(
                self._expiry_heap,
                (key.expires_at, key_id),
            )

            return key_id

    async def get_available_key(self) -> Optional[str]:
        async with self._lock:
            now = time.time()

            # Handle any expiration/unblock events that are already due
            self._process_due_events_locked(now)

            if len(self._available) == 0:
                return None

            # O(1) random selection + removal
            key_id = self._available.pop_random()

            if key_id is None:
                return None

            key = self._keys.get(key_id)

            if key is None:
                return None

            # Assign/block the key
            key.is_blocked = True
            key.blocked_at = now
            key.unblock_at = now + BLOCK_TTL_SECONDS

            # Schedule automatic unblock after 60 seconds
            heapq.heappush(
                self._unblock_heap,
                (key.unblock_at, key_id),
            )

            return key_id

    async def get_key_info(self, key_id: str) -> Optional[dict]:
        async with self._lock:
            now = time.time()

            self._process_due_events_locked(now)

            key = self._keys.get(key_id)

            if key is None:
                return None

            return key.to_api_dict()

    async def delete_key(self, key_id: str) -> bool:
        async with self._lock:
            now = time.time()

            self._process_due_events_locked(now)

            key = self._keys.get(key_id)

            if key is None:
                return False

            self._delete_key_locked(key_id)

            return True

    async def unblock_key(self, key_id: str) -> bool:
        async with self._lock:
            now = time.time()

            self._process_due_events_locked(now)

            key = self._keys.get(key_id)

            if key is None:
                return False

            if key.is_blocked:
                key.is_blocked = False
                key.blocked_at = None
                key.unblock_at = None

                # Put key back into available pool
                self._available.add(key_id)

            return True

    async def keep_alive(self, key_id: str) -> bool:
        async with self._lock:
            now = time.time()

            self._process_due_events_locked(now)

            key = self._keys.get(key_id)

            if key is None:
                return False

            # Reset expiry to 5 minutes from NOW
            key.expires_at = now + KEY_TTL_SECONDS

            # Push a new expiration event.
            # Old expiration events become stale automatically.
            heapq.heappush(
                self._expiry_heap,
                (key.expires_at, key_id),
            )

            return True

    def _delete_key_locked(self, key_id: str):
        self._keys.pop(key_id, None)

        # If available, remove it.
        # If blocked, it won't exist in available anyway.
        self._available.remove(key_id)

    def _process_due_events_locked(self, now: float):
        """
        Process expired keys and automatic unblocks.

        IMPORTANT:
        We do not iterate through every key.

        We only look at the smallest timestamp in each heap.
        """

        
        
        # Delete expired keys
     

        while (
            self._expiry_heap
            and self._expiry_heap[0][0] <= now
        ):
            expires_at, key_id = heapq.heappop(
                self._expiry_heap
            )

            key = self._keys.get(key_id)

            # Key may already have been deleted
            if key is None:
                continue

            # If keepalive changed expires_at,
            # this heap entry is stale.
            if key.expires_at != expires_at:
                continue

            self._delete_key_locked(key_id)

        
        # Automatically unblock keys
        

        while (
            self._unblock_heap
            and self._unblock_heap[0][0] <= now
        ):
            unblock_at, key_id = heapq.heappop(
                self._unblock_heap
            )

            key = self._keys.get(key_id)

            # It may have expired/deleted
            if key is None:
                continue

            # It may already have been manually unblocked
            if not key.is_blocked:
                continue

            # It may have been assigned again and therefore
            # have a different unblock time.
            if key.unblock_at != unblock_at:
                continue

            key.is_blocked = False
            key.blocked_at = None
            key.unblock_at = None

            self._available.add(key_id)

    async def cleanup_loop(self):
        """
        Background worker.

        Automatically processes expiration/unblocking
        even if no HTTP requests are currently arriving.
        """

        while True:
            await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)

            async with self._lock:
                self._process_due_events_locked(
                    time.time()
                )
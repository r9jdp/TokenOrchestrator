import random
from typing import Optional


class RandomizedSet:
    def __init__(self):
        self._items: list[str] = []
        self._index: dict[str, int] = {}

    def add(self, value: str) -> bool:
        if value in self._index:
            return False

        self._index[value] = len(self._items)
        self._items.append(value)

        return True

    def remove(self, value: str) -> bool:
        if value not in self._index:
            return False

        index_to_remove = self._index[value]
        last_value = self._items[-1]

        # Move last item into the removed item's position
        self._items[index_to_remove] = last_value
        self._index[last_value] = index_to_remove

        # Remove last item
        self._items.pop()
        del self._index[value]

        return True

    def get_random(self) -> Optional[str]:
        if not self._items:
            return None

        return random.choice(self._items)

    def pop_random(self) -> Optional[str]:
        value = self.get_random()

        if value is None:
            return None

        self.remove(value)
        return value

    def __len__(self):
        return len(self._items)
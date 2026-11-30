"""Stack data structure and event history for Freedox (Free the Spider)."""

from dataclasses import dataclass
from typing import List, Optional, Tuple

Coord = Tuple[int, int]


@dataclass(frozen=True)
class StackEvent:
    """Represents a single PUSH or POP operation on the path stack."""

    op: str  # "PUSH" or "POP"
    cell: Coord
    reason: str
    step_num: int


class PathStack:
    """Explicit LIFO Stack tracking the spider's active DFS path from A to B."""

    def __init__(self) -> None:
        self._items: List[Coord] = []
        self.events: List[StackEvent] = []
        self._step_counter: int = 0

    def push(self, cell: Coord, reason: str = "forward") -> None:
        """Push a cell onto the top of the stack and record the PUSH event."""
        self._items.append(cell)
        self._step_counter += 1
        self.events.append(
            StackEvent(op="PUSH", cell=cell, reason=reason, step_num=self._step_counter)
        )

    def pop(self, reason: str = "dead end") -> Coord:
        """Pop and return the top cell from the stack and record the POP event."""
        if not self._items:
            raise IndexError("Cannot pop from an empty PathStack")
        cell = self._items.pop()
        self._step_counter += 1
        self.events.append(
            StackEvent(op="POP", cell=cell, reason=reason, step_num=self._step_counter)
        )
        return cell

    def peek(self) -> Optional[Coord]:
        """Return the cell at the top of the stack without removing it, or None."""
        return self._items[-1] if self._items else None

    def previous(self) -> Optional[Coord]:
        """Return the cell immediately beneath the top of the stack, if any."""
        return self._items[-2] if len(self._items) >= 2 else None

    def is_empty(self) -> bool:
        """Return True when the stack contains no cells."""
        return len(self._items) == 0

    def contains(self, cell: Coord) -> bool:
        """Return True if cell is currently on the stack."""
        return cell in self._items

    def items(self) -> List[Coord]:
        """Return a shallow copy of stack items from bottom (A) to top."""
        return list(self._items)

    def last_event(self) -> Optional[StackEvent]:
        """Return the most recent PUSH/POP event, or None."""
        return self.events[-1] if self.events else None

    def clear(self) -> None:
        """Reset stack contents and recorded events."""
        self._items.clear()
        self.events.clear()
        self._step_counter = 0

    def __len__(self) -> int:
        return len(self._items)

"""Step-by-step Stack DFS & Backtracking solver and manual controller for Freedox."""

from dataclasses import dataclass
from typing import List, Optional, Tuple

from maze import Coord, Maze
from stack_ds import PathStack


@dataclass(frozen=True)
class StepResult:
    """Outcome of one DFS step or manual spider action."""

    action: str  # "PUSH", "POP", "WON", "BLOCKED", "DONE"
    from_cell: Coord
    to_cell: Coord
    message: str


class FreedoxEngine:
    """Manages the spider, visited markings, stack state, and DFS/manual transitions."""

    def __init__(self, maze: Maze) -> None:
        self.maze: Maze = maze
        self.stack: PathStack = PathStack()
        self.current_pos: Coord = maze.start
        self.moves_count: int = 0
        self.popped_count: int = 0
        self.popped_cells: List[Coord] = []
        self.finished: bool = False
        self.last_message: str = ""
        self.last_action: str = "PUSH"
        self.reset()

    def reset(self) -> None:
        """Reset solver state and place spider in start cell A, pushing A onto stack."""
        self.maze.reset_state()
        self.stack.clear()
        self.popped_cells.clear()
        self.moves_count = 0
        self.popped_count = 0
        self.finished = False

        start = self.maze.start
        start_cell = self.maze.cell(start)
        start_cell.visited = True
        start_cell.in_stack = True
        self.stack.push(start, reason="start at A")
        self.current_pos = start
        self.last_action = "PUSH"
        self.last_message = f"PUSH A {start}: spider enters maze"

    def is_at_dead_end(self) -> bool:
        """Return True if the spider's current cell (and not goal) has no unvisited open neighbors."""
        if self.finished or self.current_pos == self.maze.goal:
            return False
        return len(self.maze.unvisited_open_neighbors(self.current_pos)) == 0

    def step_dfs(self) -> StepResult:
        """Execute exactly one rule step of Stack DFS & Backtracking."""
        if self.finished or self.stack.is_empty():
            return StepResult(
                action="DONE",
                from_cell=self.current_pos,
                to_cell=self.current_pos,
                message="Maze solved! Spider is free.",
            )

        top = self.stack.peek()
        assert top is not None

        if top == self.maze.goal:
            self.finished = True
            self.last_action = "WON"
            self.last_message = f"Reached B {top}! Spider is free!"
            return StepResult(
                action="WON",
                from_cell=top,
                to_cell=top,
                message=self.last_message,
            )

        unvisited = self.maze.unvisited_open_neighbors(top)
        if unvisited:
            nxt = unvisited[0]
            nxt_cell = self.maze.cell(nxt)
            nxt_cell.visited = True
            nxt_cell.in_stack = True
            self.stack.push(nxt, reason="forward")
            self.current_pos = nxt
            self.moves_count += 1

            if nxt == self.maze.goal:
                self.finished = True
                self.last_action = "WON"
                self.last_message = f"PUSH B {nxt}: Spider reached the exit!"
                return StepResult(
                    action="WON",
                    from_cell=top,
                    to_cell=nxt,
                    message=self.last_message,
                )

            self.last_action = "PUSH"
            self.last_message = f"PUSH {nxt}"
            return StepResult(
                action="PUSH",
                from_cell=top,
                to_cell=nxt,
                message=self.last_message,
            )

        # Dead end: POP current cell and backtrack to previous cell on stack
        popped = self.stack.pop(reason="dead end")
        popped_cell = self.maze.cell(popped)
        popped_cell.in_stack = False
        popped_cell.popped = True
        self.popped_count += 1
        self.popped_cells.append(popped)

        back_to = self.stack.peek()
        if back_to is not None:
            self.current_pos = back_to
            self.moves_count += 1
        target = back_to if back_to is not None else popped

        self.last_action = "POP"
        self.last_message = f"POP {popped}: dead end"
        return StepResult(
            action="POP",
            from_cell=popped,
            to_cell=target,
            message=self.last_message,
        )

    def manual_move(self, target: Coord) -> StepResult:
        """Attempt to move the spider manually into an adjacent cell."""
        if self.finished:
            return StepResult(
                action="DONE",
                from_cell=self.current_pos,
                to_cell=self.current_pos,
                message="Spider is already free!",
            )

        top = self.stack.peek()
        assert top is not None

        if not self.maze.has_passage(top, target):
            self.last_message = "Wall blocking path!"
            return StepResult(
                action="BLOCKED",
                from_cell=top,
                to_cell=top,
                message=self.last_message,
            )

        # Stepping back onto the previous stack cell triggers a Stack POP backtrack
        if target == self.stack.previous():
            return self.manual_pop()

        target_cell = self.maze.cell(target)
        if target_cell.popped:
            self.last_message = f"{target} is a popped dead end!"
            return StepResult(
                action="BLOCKED",
                from_cell=top,
                to_cell=top,
                message=self.last_message,
            )

        if target_cell.visited:
            self.last_message = f"{target} is already on the current path!"
            return StepResult(
                action="BLOCKED",
                from_cell=top,
                to_cell=top,
                message=self.last_message,
            )

        # Valid forward move -> PUSH onto stack
        target_cell.visited = True
        target_cell.in_stack = True
        self.stack.push(target, reason="forward")
        self.current_pos = target
        self.moves_count += 1

        if target == self.maze.goal:
            self.finished = True
            self.last_action = "WON"
            self.last_message = f"PUSH B {target}: Spider is free!"
            return StepResult(
                action="WON",
                from_cell=top,
                to_cell=target,
                message=self.last_message,
            )

        self.last_action = "PUSH"
        if self.is_at_dead_end():
            self.last_message = f"PUSH {target} — Dead end! Press POP"
        else:
            self.last_message = f"PUSH {target}"
        return StepResult(
            action="PUSH",
            from_cell=top,
            to_cell=target,
            message=self.last_message,
        )

    def manual_pop(self) -> StepResult:
        """Manually POP the current cell to backtrack onto the previous cell."""
        if self.finished:
            return StepResult(
                action="DONE",
                from_cell=self.current_pos,
                to_cell=self.current_pos,
                message="Spider is already free!",
            )

        if len(self.stack) <= 1:
            self.last_message = f"At start A {self.maze.start} — cannot pop!"
            return StepResult(
                action="BLOCKED",
                from_cell=self.current_pos,
                to_cell=self.current_pos,
                message=self.last_message,
            )

        top = self.stack.peek()
        assert top is not None
        is_dead_end = len(self.maze.unvisited_open_neighbors(top)) == 0
        reason = "dead end" if is_dead_end else "manual backtrack"

        popped = self.stack.pop(reason=reason)
        popped_cell = self.maze.cell(popped)
        popped_cell.in_stack = False

        if is_dead_end:
            popped_cell.popped = True
            self.popped_count += 1
            self.popped_cells.append(popped)
            msg = f"POP {popped}: dead end"
        else:
            # Allow re-entering this branch later if the user backtracked early
            popped_cell.visited = False
            msg = f"POP {popped}: backtracked"

        back_to = self.stack.peek()
        assert back_to is not None
        self.current_pos = back_to
        self.moves_count += 1

        self.last_action = "POP"
        self.last_message = msg
        return StepResult(
            action="POP",
            from_cell=popped,
            to_cell=back_to,
            message=msg,
        )

    def final_path(self) -> List[Coord]:
        """Return the active stack path from A to current top (final path when finished)."""
        return self.stack.items()

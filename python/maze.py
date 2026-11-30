"""Square grid/graph maze representation and generator for Freedox."""

from dataclasses import dataclass, field
import random
from typing import Dict, List, Optional, Tuple

Coord = Tuple[int, int]

# Natural exploration order matching (0,0) -> (0,1) -> (0,2) -> (1,2) -> (1,1)
DIRECTIONS: Tuple[Tuple[str, str, int, int], ...] = (
    ("E", "W", 0, 1),
    ("S", "N", 1, 0),
    ("W", "E", 0, -1),
    ("N", "S", -1, 0),
)


@dataclass
class Cell:
    """A single square cell in the Freedox maze."""

    row: int
    col: int
    walls: Dict[str, bool] = field(
        default_factory=lambda: {"N": True, "S": True, "E": True, "W": True}
    )
    visited: bool = False
    popped: bool = False
    in_stack: bool = False


class Maze:
    """Square maze stored as a 2D grid of cells separated by walls."""

    def __init__(self, size: int) -> None:
        if size < 3:
            raise ValueError("Maze size must be at least 3")
        self.size: int = size
        self.start: Coord = (0, 0)
        self.goal: Coord = (size - 1, size - 1)
        self.grid: List[List[Cell]] = [
            [Cell(row=r, col=c) for c in range(size)] for r in range(size)
        ]

    def cell(self, coord: Coord) -> Cell:
        """Return the Cell object at (row, col)."""
        r, c = coord
        return self.grid[r][c]

    def in_bounds(self, row: int, col: int) -> bool:
        """Return True when (row, col) lies within the square grid."""
        return 0 <= row < self.size and 0 <= col < self.size

    def remove_wall(self, a: Coord, b: Coord) -> None:
        """Remove the shared wall between two orthogonally adjacent cells."""
        r1, c1 = a
        r2, c2 = b
        dr, dc = r2 - r1, c2 - c1
        for d_name, opp_name, step_r, step_c in DIRECTIONS:
            if (dr, dc) == (step_r, step_c):
                self.grid[r1][c1].walls[d_name] = False
                self.grid[r2][c2].walls[opp_name] = False
                return
        raise ValueError(f"Cells {a} and {b} are not orthogonally adjacent")

    def has_passage(self, a: Coord, b: Coord) -> bool:
        """Return True if a and b are adjacent and have no wall between them."""
        r1, c1 = a
        r2, c2 = b
        if not (self.in_bounds(r1, c1) and self.in_bounds(r2, c2)):
            return False
        dr, dc = r2 - r1, c2 - c1
        for d_name, _, step_r, step_c in DIRECTIONS:
            if (dr, dc) == (step_r, step_c):
                return not self.grid[r1][c1].walls[d_name]
        return False

    def open_neighbors(self, coord: Coord) -> List[Coord]:
        """Return all adjacent cells connected to coord with no wall in between."""
        r, c = coord
        cell = self.grid[r][c]
        neighbors: List[Coord] = []
        for d_name, _, dr, dc in DIRECTIONS:
            if not cell.walls[d_name]:
                nr, nc = r + dr, c + dc
                if self.in_bounds(nr, nc):
                    neighbors.append((nr, nc))
        return neighbors

    def unvisited_open_neighbors(self, coord: Coord) -> List[Coord]:
        """Return open neighbors of coord that have not yet been visited."""
        return [
            nb for nb in self.open_neighbors(coord) if not self.grid[nb[0]][nb[1]].visited
        ]

    def reset_state(self) -> None:
        """Clear visited, popped, and in_stack flags while keeping maze walls intact."""
        for row in self.grid:
            for cell in row:
                cell.visited = False
                cell.popped = False
                cell.in_stack = False


def _carve_growing_tree(size: int, rng: random.Random) -> Maze:
    """Carve a perfect square maze using the Growing Tree algorithm (mixed newest/random)."""
    maze = Maze(size)
    carved = [[False] * size for _ in range(size)]
    start_r, start_c = 0, 0
    carved[start_r][start_c] = True
    active: List[Coord] = [(start_r, start_c)]

    while active:
        # Mix newest cell (winding corridors) and random cell (branching dead ends)
        idx = len(active) - 1 if rng.random() < 0.55 else rng.randrange(len(active))
        r, c = active[idx]

        candidates: List[Coord] = []
        for _, _, dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc
            if maze.in_bounds(nr, nc) and not carved[nr][nc]:
                candidates.append((nr, nc))

        if candidates:
            nr, nc = rng.choice(candidates)
            maze.remove_wall((r, c), (nr, nc))
            carved[nr][nc] = True
            active.append((nr, nc))
        else:
            active.pop(idx)

    # Open decorative exterior entrance at A (West wall) and exit at B (East wall)
    # Note: in_bounds checks ensure open_neighbors only returns valid inside cells.
    maze.grid[0][0].walls["W"] = False
    maze.grid[size - 1][size - 1].walls["E"] = False
    return maze


def _count_dfs_dead_ends(maze: Maze) -> int:
    """Dry-run DFS from A to B to count how many dead ends will be popped."""
    maze.reset_state()
    stack: List[Coord] = [maze.start]
    maze.cell(maze.start).visited = True
    popped = 0

    while stack:
        top = stack[-1]
        if top == maze.goal:
            break
        nxt_list = maze.unvisited_open_neighbors(top)
        if nxt_list:
            nxt = nxt_list[0]
            maze.cell(nxt).visited = True
            stack.append(nxt)
        else:
            stack.pop()
            popped += 1

    maze.reset_state()
    return popped


def generate_maze(size: int = 10, seed: Optional[int] = None) -> Maze:
    """Generate a square perfect maze guaranteed to exhibit DFS dead-end backtracking."""
    rng = random.Random(seed)
    min_dead_ends = max(2, size // 2)
    best_maze: Optional[Maze] = None
    best_dead_ends = -1

    attempts = 1 if seed is not None else 32
    # Even with a fixed seed, allow a few deterministic retries if 0 dead ends occurred.
    max_tries = max(attempts, 16)
    for _ in range(max_tries):
        candidate = _carve_growing_tree(size, rng)
        dead_ends = _count_dfs_dead_ends(candidate)
        if dead_ends > best_dead_ends:
            best_dead_ends = dead_ends
            best_maze = candidate
        if dead_ends >= min_dead_ends:
            break

    assert best_maze is not None
    best_maze.reset_state()
    return best_maze

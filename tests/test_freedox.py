"""Unit and headless UI render tests for Freedox (Free the Spider)."""

from collections import deque
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading
import unittest
from urllib.request import urlopen

# Allow imports from both root and python/ package directories
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "python"))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

try:
    from python.maze import DIRECTIONS, Maze, generate_maze
    from python.renderer import FreedoxRenderer, SpiderAnimator
    from python.solver import FreedoxEngine
    from python.stack_ds import PathStack
    from python.web_server import FreedoxHTTPHandler, ROOT_DIR, build_maze_payload
except ImportError:
    from maze import DIRECTIONS, Maze, generate_maze
    from renderer import FreedoxRenderer, SpiderAnimator
    from solver import FreedoxEngine
    from stack_ds import PathStack
    from web_server import FreedoxHTTPHandler, ROOT_DIR, build_maze_payload


class TestPathStack(unittest.TestCase):
    def test_lifo_push_pop_and_events(self) -> None:
        st = PathStack()
        self.assertTrue(st.is_empty())
        self.assertIsNone(st.peek())

        st.push((0, 0), reason="start")
        st.push((0, 1), reason="forward")
        st.push((0, 2), reason="forward")
        self.assertEqual(len(st), 3)
        self.assertEqual(st.peek(), (0, 2))
        self.assertEqual(st.previous(), (0, 1))
        self.assertEqual(st.items(), [(0, 0), (0, 1), (0, 2)])

        popped = st.pop(reason="dead end")
        self.assertEqual(popped, (0, 2))
        self.assertEqual(st.peek(), (0, 1))
        self.assertEqual(len(st), 2)
        last_ev = st.last_event()
        self.assertIsNotNone(last_ev)
        assert last_ev is not None
        self.assertEqual(last_ev.op, "POP")
        self.assertEqual(last_ev.cell, (0, 2))

        st.clear()
        self.assertTrue(st.is_empty())
        with self.assertRaises(IndexError):
            st.pop()


class TestMazeAndSolver(unittest.TestCase):
    def test_generated_maze_is_connected_and_wall_symmetric(self) -> None:
        for size in (8, 10, 12, 15):
            maze = generate_maze(size=size, seed=42 + size)
            self.assertEqual(maze.start, (0, 0))
            self.assertEqual(maze.goal, (size - 1, size - 1))

            # Check internal wall symmetry
            for r in range(size):
                for c in range(size):
                    for d_name, opp_name, dr, dc in DIRECTIONS:
                        nr, nc = r + dr, c + dc
                        if maze.in_bounds(nr, nc):
                            self.assertEqual(
                                maze.grid[r][c].walls[d_name],
                                maze.grid[nr][nc].walls[opp_name],
                                f"Wall mismatch at {(r, c)} -> {(nr, nc)}",
                            )

            # BFS to verify every cell is reachable from A
            visited = {maze.start}
            q = deque([maze.start])
            while q:
                cur = q.popleft()
                for nb in maze.open_neighbors(cur):
                    if nb not in visited:
                        visited.add(nb)
                        q.append(nb)
            self.assertEqual(len(visited), size * size)

    def test_dfs_solver_reaches_goal_with_valid_path_and_dead_ends(self) -> None:
        for size in (8, 10, 12, 15):
            maze = generate_maze(size=size, seed=100 + size)
            engine = FreedoxEngine(maze)

            self.assertEqual(engine.stack.items(), [maze.start])
            self.assertTrue(maze.cell(maze.start).visited)
            self.assertFalse(engine.finished)

            steps = 0
            max_steps = size * size * 4
            while not engine.finished and steps < max_steps:
                res = engine.step_dfs()
                steps += 1
                self.assertIn(res.action, ("PUSH", "POP", "WON"))
                if res.action == "POP":
                    self.assertTrue(maze.cell(res.from_cell).popped)
                    self.assertFalse(maze.cell(res.from_cell).in_stack)

            self.assertTrue(engine.finished)
            path = engine.final_path()
            self.assertEqual(path[0], maze.start)
            self.assertEqual(path[-1], maze.goal)
            self.assertGreater(engine.popped_count, 0)
            self.assertEqual(engine.popped_count, len(engine.popped_cells))

            # Verify every step in final_path is an open passage with no duplicates
            self.assertEqual(len(path), len(set(path)))
            for a, b in zip(path, path[1:]):
                self.assertTrue(maze.has_passage(a, b), f"Wall crossed between {a} and {b}")

            # Every popped cell must be marked popped in red and not in final_path
            for p_cell in engine.popped_cells:
                self.assertTrue(maze.cell(p_cell).popped)
                self.assertNotIn(p_cell, path)

    def test_manual_mode_push_pop_and_wall_blocking(self) -> None:
        # Build a deterministic 3x3 maze with a known dead end at (0, 1)
        # (0,0) <-> (0,1) [dead end]
        #   |
        # (1,0) <-> (1,1) <-> (1,2) <-> (2,2)
        maze = Maze(3)
        maze.remove_wall((0, 0), (0, 1))
        maze.remove_wall((0, 0), (1, 0))
        maze.remove_wall((1, 0), (1, 1))
        maze.remove_wall((1, 1), (1, 2))
        maze.remove_wall((1, 2), (2, 2))

        engine = FreedoxEngine(maze)
        # Blocked wall move (0,0) -> (0,1) is open, (0,0) -> (0,0) or invalid wall
        res_wall = engine.manual_move((0, 2))
        self.assertEqual(res_wall.action, "BLOCKED")

        # Enter dead end (0, 1)
        res_push = engine.manual_move((0, 1))
        self.assertEqual(res_push.action, "PUSH")
        self.assertTrue(engine.is_at_dead_end())

        # Pop dead end (0, 1)
        res_pop = engine.manual_pop()
        self.assertEqual(res_pop.action, "POP")
        self.assertTrue(maze.cell((0, 1)).popped)
        self.assertEqual(engine.current_pos, (0, 0))
        self.assertEqual(engine.popped_count, 1)

        # Follow path to B (2, 2)
        for cell in ((1, 0), (1, 1), (1, 2), (2, 2)):
            res = engine.manual_move(cell)
        self.assertEqual(res.action, "WON")
        self.assertTrue(engine.finished)
        self.assertEqual(engine.final_path(), [(0, 0), (1, 0), (1, 1), (1, 2), (2, 2)])


class TestHeadlessRendering(unittest.TestCase):
    def test_render_home_game_and_victory_screens(self) -> None:
        pygame.init()
        try:
            surface = pygame.Surface((1260, 790))
            renderer = FreedoxRenderer()

            # 1. Home screen
            renderer.render_home(
                surface,
                selected_size=10,
                on_select_size=lambda _s: None,
                on_start_auto=lambda: None,
                on_start_manual=lambda: None,
                mouse_pos=(200, 200),
            )
            self.assertGreaterEqual(len(renderer.buttons), 6)

            # 2. Mid-solve Game screen
            maze = generate_maze(10, seed=7)
            engine = FreedoxEngine(maze)
            animator = SpiderAnimator(maze.start)
            for _ in range(25):
                if not engine.finished:
                    res = engine.step_dfs()
                    animator.trigger_move(res, 0.1)
                    animator.update(0.2)

            noop_cbs = {
                "change_size": lambda _s: None,
                "home": lambda: None,
                "new_maze": lambda: None,
                "reset": lambda: None,
                "toggle_play": lambda: None,
                "step_once": lambda: None,
                "set_speed": lambda _s: None,
                "toggle_mode": lambda: None,
                "manual_pop": lambda: None,
                "toggle_victory_modal": lambda: None,
            }
            renderer.render_game(
                surface,
                engine=engine,
                animator=animator,
                mode="AUTO",
                auto_running=True,
                speed_mult=2,
                show_victory_modal=True,
                mouse_pos=(300, 300),
                callbacks=noop_cbs,
            )

            # 3. Solved Game screen (modal + compact view)
            while not engine.finished:
                res = engine.step_dfs()
                animator.trigger_move(res, 0.1)
                animator.update(0.5)

            renderer.render_game(
                surface,
                engine=engine,
                animator=animator,
                mode="AUTO",
                auto_running=False,
                speed_mult=2,
                show_victory_modal=True,
                mouse_pos=(300, 300),
                callbacks=noop_cbs,
            )
            renderer.render_game(
                surface,
                engine=engine,
                animator=animator,
                mode="MANUAL",
                auto_running=False,
                speed_mult=1,
                show_victory_modal=False,
                mouse_pos=(300, 300),
                callbacks=noop_cbs,
            )
        finally:
            pygame.quit()


class TestWebServer(unittest.TestCase):
    def test_build_maze_payload_and_http_endpoints(self) -> None:
        payload = build_maze_payload(8)
        self.assertEqual(payload["size"], 8)
        self.assertEqual(payload["start"], [0, 0])
        self.assertEqual(payload["goal"], [7, 7])
        self.assertEqual(len(payload["walls"]), 8)

        handler = partial(FreedoxHTTPHandler, directory=str(ROOT_DIR))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/") as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("FREEDOX", html)

            with urlopen(f"http://127.0.0.1:{port}/api/maze?size=10") as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data["size"], 10)
                self.assertEqual(len(data["walls"]), 10)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)

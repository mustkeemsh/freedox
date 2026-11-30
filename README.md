# Freedox (Free the Spider)

An interactive Python + Pygame maze game and data-structure visualizer demonstrating **Stack-based Depth-First Search (DFS) and Backtracking**.

## Story

A spider is trapped at the entrance **A `(0, 0)`** of a square maze and must reach the exit **B `(N-1, N-1)`**. Every forward step **PUSHes** the newly entered cell onto a LIFO stack. Whenever the spider enters a dead end with no unvisited open neighbors, the dead-end cell is **POPped** (marked in **red**) and the spider backtracks along the stack to check another branch until it reaches **B**.

## Features

- **Home Screen** with story/legend, selectable maze sizes (`8x8`, `10x10`, `12x12`, `15x15`), and mode selection.
- **Two Modes**:
  - **Auto DFS Mode**: Watch the Stack DFS algorithm solve the maze step by step (`Play/Pause`, single `Step`, `1x / 2x / 4x / 8x` speed controls).
  - **Manual Play Mode**: Guide the spider yourself using Arrow Keys, `WASD`, or mouse clicks on adjacent open cells, and click **POP (Backtrack)** (or `Backspace` / `Z`) when you hit a dead end. Switch to **Auto-Finish DFS** anytime.
- **Live Stack & Dead-End Side Panel**:
  - Real-time `MOVES`, `POPPED`, and `STACK SIZE` counters.
  - Active `PUSH` / `POP` operation indicators and live event log (e.g., `POP (2, 1): dead end`).
  - Scrollable LIFO `STACK` visualization from base **A** up to **TOP**.
  - `POPPED DEAD ENDS` tracker and red `X` cell markers on the maze.
- **Final Escape Summary**: Displays the final path from **A** to **B** remaining on the stack, total moves, and number of popped dead-end cells (with an option to hide the modal and inspect the solved maze).

## Project Structure

- `index.html`, `web/styles.css`, `web/app.js` — Browser/website version (HTML5 Canvas + responsive Stack UI; works both with `web_server.py` and as a static site on GitHub Pages / Vercel).
- `web_server.py` — Built-in Python web server (`http://127.0.0.1:8000`) serving the web app and `/api/maze` powered by `maze.py`.
- `main.py` — Desktop Pygame entry point, game loop, and keyboard/mouse input handling.
- `maze.py` — Square grid/graph `Maze` and `Cell` representation plus randomized maze generation.
- `stack_ds.py` — Explicit `PathStack` (LIFO stack) and `StackEvent` tracking.
- `solver.py` — `FreedoxEngine` implementing step-by-step Stack DFS, backtracking, and manual play rules.
- `renderer.py` — Pygame UI renderer, Home/Game screens, and animated 8-legged spider.
- `test_freedox.py` — Unit, headless rendering, and web server tests.

## Run on a Website (Browser)

### Option 1: Local Python Web Server (zero extra dependencies)
```bash
python web_server.py --open
```
Then open `http://127.0.0.1:8000/` in your browser.

### Option 2: GitHub Pages / Static Hosting
1. Open your GitHub repository **Settings → Pages**.
2. Under **Build and deployment**, select **Deploy from a branch**.
3. Choose branch `main` and folder `/ (root)`, then click **Save**.

## Run Desktop Version (Pygame)

```bash
pip install -r requirements.txt
python main.py
```

## Running Tests

```bash
python -m unittest test_freedox.py -v
```

(() => {
  "use strict";

  const DIRECTIONS = [
    ["E", "W", 0, 1],
    ["S", "N", 1, 0],
    ["W", "E", 0, -1],
    ["N", "S", -1, 0],
  ];

  const SPEED_TIMINGS = {
    1: { interval: 0.36, anim: 0.18 },
    2: { interval: 0.19, anim: 0.10 },
    4: { interval: 0.095, anim: 0.05 },
    8: { interval: 0.045, anim: 0.026 },
  };

  function coordKey(r, c) {
    return `${r},${c}`;
  }

  class PathStack {
    constructor() {
      this._items = [];
      this.events = [];
      this._stepCounter = 0;
    }

    push(cell, reason = "forward") {
      this._items.push(cell);
      this._stepCounter += 1;
      this.events.push({ op: "PUSH", cell, reason, step: this._stepCounter });
    }

    pop(reason = "dead end") {
      if (this._items.length === 0) throw new Error("Empty stack");
      const cell = this._items.pop();
      this._stepCounter += 1;
      this.events.push({ op: "POP", cell, reason, step: this._stepCounter });
      return cell;
    }

    peek() {
      return this._items.length ? this._items[this._items.length - 1] : null;
    }

    previous() {
      return this._items.length >= 2 ? this._items[this._items.length - 2] : null;
    }

    items() {
      return this._items.slice();
    }

    clear() {
      this._items = [];
      this.events = [];
      this._stepCounter = 0;
    }

    get length() {
      return this._items.length;
    }
  }

  class Maze {
    constructor(size, prebuiltWalls = null) {
      this.size = size;
      this.start = [0, 0];
      this.goal = [size - 1, size - 1];
      this.grid = Array.from({ length: size }, (_, r) =>
        Array.from({ length: size }, (__, c) => ({
          row: r,
          col: c,
          walls: prebuiltWalls
            ? { ...prebuiltWalls[r][c] }
            : { N: true, S: true, E: true, W: true },
          visited: false,
          popped: false,
          inStack: false,
        }))
      );
    }

    cell([r, c]) {
      return this.grid[r][c];
    }

    inBounds(r, c) {
      return r >= 0 && r < this.size && c >= 0 && c < this.size;
    }

    removeWall([r1, c1], [r2, c2]) {
      const dr = r2 - r1;
      const dc = c2 - c1;
      for (const [dName, oppName, sr, sc] of DIRECTIONS) {
        if (dr === sr && dc === sc) {
          this.grid[r1][c1].walls[dName] = false;
          this.grid[r2][c2].walls[oppName] = false;
          return;
        }
      }
    }

    hasPassage([r1, c1], [r2, c2]) {
      if (!this.inBounds(r1, c1) || !this.inBounds(r2, c2)) return false;
      const dr = r2 - r1;
      const dc = c2 - c1;
      for (const [dName, , sr, sc] of DIRECTIONS) {
        if (dr === sr && dc === sc) {
          return !this.grid[r1][c1].walls[dName];
        }
      }
      return false;
    }

    openNeighbors([r, c]) {
      const cell = this.grid[r][c];
      const out = [];
      for (const [dName, , dr, dc] of DIRECTIONS) {
        if (!cell.walls[dName]) {
          const nr = r + dr;
          const nc = c + dc;
          if (this.inBounds(nr, nc)) out.push([nr, nc]);
        }
      }
      return out;
    }

    unvisitedOpenNeighbors(coord) {
      return this.openNeighbors(coord).filter((nb) => !this.cell(nb).visited);
    }

    resetState() {
      for (let r = 0; r < this.size; r++) {
        for (let c = 0; c < this.size; c++) {
          this.grid[r][c].visited = false;
          this.grid[r][c].popped = false;
          this.grid[r][c].inStack = false;
        }
      }
    }
  }

  function carveGrowingTree(size) {
    const maze = new Maze(size);
    const carved = Array.from({ length: size }, () => Array(size).fill(false));
    carved[0][0] = true;
    const active = [[0, 0]];

    while (active.length > 0) {
      const idx =
        Math.random() < 0.55
          ? active.length - 1
          : Math.floor(Math.random() * active.length);
      const [r, c] = active[idx];
      const candidates = [];
      for (const [, , dr, dc] of DIRECTIONS) {
        const nr = r + dr;
        const nc = c + dc;
        if (maze.inBounds(nr, nc) && !carved[nr][nc]) {
          candidates.push([nr, nc]);
        }
      }
      if (candidates.length > 0) {
        const [nr, nc] = candidates[Math.floor(Math.random() * candidates.length)];
        maze.removeWall([r, c], [nr, nc]);
        carved[nr][nc] = true;
        active.push([nr, nc]);
      } else {
        active.splice(idx, 1);
      }
    }

    maze.grid[0][0].walls.W = false;
    maze.grid[size - 1][size - 1].walls.E = false;
    return maze;
  }

  function countDfsDeadEnds(maze) {
    maze.resetState();
    const stack = [maze.start];
    maze.cell(maze.start).visited = true;
    let popped = 0;

    while (stack.length > 0) {
      const top = stack[stack.length - 1];
      if (top[0] === maze.goal[0] && top[1] === maze.goal[1]) break;
      const nxtList = maze.unvisitedOpenNeighbors(top);
      if (nxtList.length > 0) {
        const nxt = nxtList[0];
        maze.cell(nxt).visited = true;
        stack.push(nxt);
      } else {
        stack.pop();
        popped += 1;
      }
    }
    maze.resetState();
    return popped;
  }

  function generateMazeLocal(size) {
    const minDeadEnds = Math.max(2, Math.floor(size / 2));
    let best = null;
    let bestCount = -1;
    for (let i = 0; i < 24; i++) {
      const candidate = carveGrowingTree(size);
      const count = countDfsDeadEnds(candidate);
      if (count > bestCount) {
        bestCount = count;
        best = candidate;
      }
      if (count >= minDeadEnds) break;
    }
    best.resetState();
    return best;
  }

  async function fetchOrGenerateMaze(size) {
    // Use Python backend maze.py when served via web_server.py; fallback locally for static hosting
    if (window.location.protocol.startsWith("http")) {
      try {
        const controller = new AbortController();
        const tid = setTimeout(() => controller.abort(), 350);
        const resp = await fetch(`/api/maze?size=${size}`, { signal: controller.signal });
        clearTimeout(tid);
        if (resp.ok) {
          const data = await resp.json();
          if (data && Array.isArray(data.walls) && data.size === size) {
            return new Maze(size, data.walls);
          }
        }
      } catch (_) {
        // Static hosting or offline: silent fallback
      }
    }
    return generateMazeLocal(size);
  }

  class FreedoxEngine {
    constructor(maze) {
      this.maze = maze;
      this.stack = new PathStack();
      this.currentPos = [...maze.start];
      this.movesCount = 0;
      this.poppedCount = 0;
      this.poppedCells = [];
      this.finished = false;
      this.lastAction = "PUSH";
      this.lastMessage = "";
      this.reset();
    }

    reset() {
      this.maze.resetState();
      this.stack.clear();
      this.poppedCells = [];
      this.movesCount = 0;
      this.poppedCount = 0;
      this.finished = false;

      const start = [...this.maze.start];
      const cell = this.maze.cell(start);
      cell.visited = true;
      cell.inStack = true;
      this.stack.push(start, "start at A");
      this.currentPos = start;
      this.lastAction = "PUSH";
      this.lastMessage = `PUSH A (${start[0]}, ${start[1]}): spider enters maze`;
    }

    isGoal(coord) {
      return coord[0] === this.maze.goal[0] && coord[1] === this.maze.goal[1];
    }

    isAtDeadEnd() {
      if (this.finished || this.isGoal(this.currentPos)) return false;
      return this.maze.unvisitedOpenNeighbors(this.currentPos).length === 0;
    }

    stepDfs() {
      if (this.finished || this.stack.length === 0) {
        return {
          action: "DONE",
          fromCell: this.currentPos,
          toCell: this.currentPos,
          message: "Maze solved! Spider is free.",
        };
      }

      const top = this.stack.peek();
      if (this.isGoal(top)) {
        this.finished = true;
        this.lastAction = "WON";
        this.lastMessage = `Reached B (${top[0]}, ${top[1]})! Spider is free!`;
        return { action: "WON", fromCell: top, toCell: top, message: this.lastMessage };
      }

      const unvisited = this.maze.unvisitedOpenNeighbors(top);
      if (unvisited.length > 0) {
        const nxt = unvisited[0];
        const nxtCell = this.maze.cell(nxt);
        nxtCell.visited = true;
        nxtCell.inStack = true;
        this.stack.push(nxt, "forward");
        this.currentPos = nxt;
        this.movesCount += 1;

        if (this.isGoal(nxt)) {
          this.finished = true;
          this.lastAction = "WON";
          this.lastMessage = `PUSH B (${nxt[0]}, ${nxt[1]}): Spider reached the exit!`;
          return { action: "WON", fromCell: top, toCell: nxt, message: this.lastMessage };
        }

        this.lastAction = "PUSH";
        this.lastMessage = `PUSH (${nxt[0]}, ${nxt[1]})`;
        return { action: "PUSH", fromCell: top, toCell: nxt, message: this.lastMessage };
      }

      // Dead end -> POP and backtrack
      const popped = this.stack.pop("dead end");
      const poppedCell = this.maze.cell(popped);
      poppedCell.inStack = false;
      poppedCell.popped = true;
      this.poppedCount += 1;
      this.poppedCells.push(popped);

      const backTo = this.stack.peek();
      if (backTo) {
        this.currentPos = backTo;
        this.movesCount += 1;
      }
      this.lastAction = "POP";
      this.lastMessage = `POP (${popped[0]}, ${popped[1]}): dead end`;
      return {
        action: "POP",
        fromCell: popped,
        toCell: backTo || popped,
        message: this.lastMessage,
      };
    }

    manualMove(target) {
      if (this.finished) {
        return { action: "DONE", fromCell: this.currentPos, toCell: this.currentPos, message: "Spider is already free!" };
      }
      const top = this.stack.peek();
      if (!this.maze.hasPassage(top, target)) {
        this.lastMessage = "Wall blocking path!";
        return { action: "BLOCKED", fromCell: top, toCell: top, message: this.lastMessage };
      }

      const prev = this.stack.previous();
      if (prev && prev[0] === target[0] && prev[1] === target[1]) {
        return this.manualPop();
      }

      const targetCell = this.maze.cell(target);
      if (targetCell.popped) {
        this.lastMessage = `(${target[0]}, ${target[1]}) is a popped dead end!`;
        return { action: "BLOCKED", fromCell: top, toCell: top, message: this.lastMessage };
      }
      if (targetCell.visited) {
        this.lastMessage = `(${target[0]}, ${target[1]}) is already on your path!`;
        return { action: "BLOCKED", fromCell: top, toCell: top, message: this.lastMessage };
      }

      targetCell.visited = true;
      targetCell.inStack = true;
      this.stack.push(target, "forward");
      this.currentPos = target;
      this.movesCount += 1;

      if (this.isGoal(target)) {
        this.finished = true;
        this.lastAction = "WON";
        this.lastMessage = `PUSH B (${target[0]}, ${target[1]}): Spider is free!`;
        return { action: "WON", fromCell: top, toCell: target, message: this.lastMessage };
      }

      this.lastAction = "PUSH";
      this.lastMessage = this.isAtDeadEnd()
        ? `PUSH (${target[0]}, ${target[1]}) — Dead end! Click POP`
        : `PUSH (${target[0]}, ${target[1]})`;
      return { action: "PUSH", fromCell: top, toCell: target, message: this.lastMessage };
    }

    manualPop() {
      if (this.finished) {
        return { action: "DONE", fromCell: this.currentPos, toCell: this.currentPos, message: "Spider is already free!" };
      }
      if (this.stack.length <= 1) {
        this.lastMessage = `At start A (0, 0) — cannot pop!`;
        return { action: "BLOCKED", fromCell: this.currentPos, toCell: this.currentPos, message: this.lastMessage };
      }

      const top = this.stack.peek();
      const isDeadEnd = this.maze.unvisitedOpenNeighbors(top).length === 0;
      const popped = this.stack.pop(isDeadEnd ? "dead end" : "manual backtrack");
      const poppedCell = this.maze.cell(popped);
      poppedCell.inStack = false;

      if (isDeadEnd) {
        poppedCell.popped = true;
        this.poppedCount += 1;
        this.poppedCells.push(popped);
        this.lastMessage = `POP (${popped[0]}, ${popped[1]}): dead end`;
      } else {
        poppedCell.visited = false;
        this.lastMessage = `POP (${popped[0]}, ${popped[1]}): backtracked`;
      }

      const backTo = this.stack.peek();
      this.currentPos = backTo;
      this.movesCount += 1;
      this.lastAction = "POP";
      return {
        action: "POP",
        fromCell: popped,
        toCell: backTo,
        message: this.lastMessage,
      };
    }

    finalPath() {
      return this.stack.items();
    }
  }

  class SpiderAnimator {
    constructor(startCell) {
      this.reset(startCell);
    }

    reset(startCell) {
      this.fromCell = [...startCell];
      this.toCell = [...startCell];
      this.progress = 1.0;
      this.duration = 0.16;
      this.angle = 0.0;
      this.walkPhase = 0.0;
      this.popFlashCell = null;
      this.popFlashTimer = 0.0;
      this.pushBadgeTimer = 0.0;
      this.popBadgeTimer = 0.0;
      this.shakeTimer = 0.0;
    }

    triggerMove(result, duration) {
      if (result.action === "BLOCKED") {
        this.shakeTimer = 0.25;
        return;
      }
      if (
        result.fromCell[0] !== result.toCell[0] ||
        result.fromCell[1] !== result.toCell[1]
      ) {
        this.fromCell = [...result.fromCell];
        this.toCell = [...result.toCell];
        this.progress = 0.0;
        this.duration = Math.max(0.025, duration);
        const dr = result.toCell[0] - result.fromCell[0];
        const dc = result.toCell[1] - result.fromCell[1];
        this.angle = Math.atan2(dr, dc);
      }

      if (result.action === "PUSH" || result.action === "WON") {
        this.pushBadgeTimer = 0.45;
      } else if (result.action === "POP") {
        this.popBadgeTimer = 0.55;
        this.popFlashCell = [...result.fromCell];
        this.popFlashTimer = 0.45;
      }
    }

    update(dt) {
      if (this.progress < 1.0) {
        this.progress = Math.min(1.0, this.progress + dt / this.duration);
        this.walkPhase += dt * 26.0;
      } else {
        this.walkPhase += dt * 3.0;
      }
      this.popFlashTimer = Math.max(0.0, this.popFlashTimer - dt);
      if (this.popFlashTimer === 0.0) this.popFlashCell = null;
      this.pushBadgeTimer = Math.max(0.0, this.pushBadgeTimer - dt);
      this.popBadgeTimer = Math.max(0.0, this.popBadgeTimer - dt);
      this.shakeTimer = Math.max(0.0, this.shakeTimer - dt);
    }

    isMoving() {
      return this.progress < 1.0;
    }

    currentGridPos() {
      const t = this.progress;
      const eased = t * t * (3.0 - 2.0 * t);
      const r = this.fromCell[0] + (this.toCell[0] - this.fromCell[0]) * eased;
      let c = this.fromCell[1] + (this.toCell[1] - this.fromCell[1]) * eased;
      if (this.shakeTimer > 0.0) {
        c += Math.sin(this.shakeTimer * 65.0) * 0.09;
      }
      return [r, c];
    }
  }

  function drawSpider(ctx, cx, cy, radius, angle, walkPhase, atDeadEnd, won) {
    const r = Math.max(8, radius);
    const cosA = Math.cos(angle);
    const sinA = Math.sin(angle);
    const perpX = -sinA;
    const perpY = cosA;

    // Shadow
    ctx.save();
    ctx.fillStyle = "rgba(0, 0, 0, 0.38)";
    ctx.beginPath();
    ctx.arc(cx, cy + r * 0.14, r * 0.92, 0, Math.PI * 2);
    ctx.fill();

    // 8 articulated legs
    const legColor = won ? "#e2e8f0" : atDeadEnd ? "#fca5a5" : "#94a3b8";
    const legAngles = [-0.95, -0.4, 0.2, 0.78];
    const legW = Math.max(1.8, r * 0.14);
    ctx.strokeStyle = legColor;
    ctx.fillStyle = legColor;
    ctx.lineWidth = legW;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    for (const side of [-1, 1]) {
      legAngles.forEach((baseOff, idx) => {
        const gait = Math.sin(walkPhase + idx * 1.4 + (side === 1 ? 0 : Math.PI));
        const legDir = angle + side * (Math.PI * 0.5 + baseOff) + gait * 0.22;
        const rootX = cx + cosA * (r * (0.15 - idx * 0.12)) + perpX * (side * r * 0.3);
        const rootY = cy + sinA * (r * (0.15 - idx * 0.12)) + perpY * (side * r * 0.3);
        const kneeX = rootX + Math.cos(legDir) * (r * 0.78);
        const kneeY = rootY + Math.sin(legDir) * (r * 0.78);
        const footDir = legDir + side * 0.55;
        const footX = kneeX + Math.cos(footDir) * (r * 0.58);
        const footY = kneeY + Math.sin(footDir) * (r * 0.58);

        ctx.beginPath();
        ctx.moveTo(rootX, rootY);
        ctx.lineTo(kneeX, kneeY);
        ctx.lineTo(footX, footY);
        ctx.stroke();
      });
    }

    const bodyFill = "#162238";
    const bodyRim = won ? "#34d399" : atDeadEnd ? "#ef4444" : "#22d3ee";

    // Abdomen
    const abX = cx - cosA * r * 0.34;
    const abY = cy - sinA * r * 0.34;
    ctx.fillStyle = bodyFill;
    ctx.strokeStyle = bodyRim;
    ctx.lineWidth = Math.max(1.4, r * 0.11);
    ctx.beginPath();
    ctx.arc(abX, abY, r * 0.54, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = bodyRim;
    ctx.beginPath();
    ctx.arc(abX, abY, Math.max(2, r * 0.16), 0, Math.PI * 2);
    ctx.fill();

    // Head
    const headX = cx + cosA * r * 0.28;
    const headY = cy + sinA * r * 0.28;
    ctx.fillStyle = bodyFill;
    ctx.beginPath();
    ctx.arc(headX, headY, r * 0.38, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Eyes
    ctx.fillStyle = won ? "#fbbf24" : atDeadEnd ? "#f87171" : "#f8fafc";
    const eyeR = Math.max(1.8, r * 0.11);
    for (const side of [-1, 1]) {
      const ex = headX + cosA * r * 0.2 + perpX * side * r * 0.14;
      const ey = headY + sinA * r * 0.2 + perpY * side * r * 0.14;
      ctx.beginPath();
      ctx.arc(ex, ey, eyeR, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  // DOM References
  const homeScreen = document.getElementById("home-screen");
  const gameScreen = document.getElementById("game-screen");
  const homeSpiderCanvas = document.getElementById("home-spider-canvas");
  const mazeCard = document.getElementById("maze-card");
  const mazeCanvas = document.getElementById("maze-canvas");

  const modeBadge = document.getElementById("mode-badge");
  const autoControls = document.getElementById("auto-controls");
  const manualControls = document.getElementById("manual-controls");
  const winBanner = document.getElementById("win-banner");
  const winBannerText = document.getElementById("win-banner-text");
  const manualHint = document.getElementById("manual-hint");

  const btnPlayPause = document.getElementById("btn-play-pause");
  const btnStep = document.getElementById("btn-step");
  const btnManualPop = document.getElementById("btn-manual-pop");
  const btnToAuto = document.getElementById("btn-to-auto");

  const statMoves = document.getElementById("stat-moves");
  const statPopped = document.getElementById("stat-popped");
  const statStackSize = document.getElementById("stat-stack-size");
  const badgePush = document.getElementById("badge-push");
  const badgePop = document.getElementById("badge-pop");
  const eventBanner = document.getElementById("event-banner");
  const stackContainer = document.getElementById("stack-container");
  const poppedCountLbl = document.getElementById("popped-count-lbl");
  const poppedList = document.getElementById("popped-list");

  const victoryModal = document.getElementById("victory-modal");
  const victorySub = document.getElementById("victory-sub");
  const vPathLen = document.getElementById("v-path-len");
  const vMoves = document.getElementById("v-moves");
  const vPopped = document.getElementById("v-popped");
  const vPathList = document.getElementById("v-path-list");

  // Mobile / Website Joystick
  const btnToggleJoy = document.getElementById("btn-toggle-joy");
  const joystickPad = document.getElementById("joystick-pad");
  const joyUp = document.getElementById("joy-up");
  const joyDown = document.getElementById("joy-down");
  const joyLeft = document.getElementById("joy-left");
  const joyRight = document.getElementById("joy-right");
  const joyPop = document.getElementById("joy-pop");

  // App State
  const state = {
    screen: "HOME",
    selectedSize: 10,
    mode: "AUTO",
    autoRunning: true,
    speedMult: 1,
    showVictoryModal: true,
    showJoystick: true,
    maze: null,
    engine: null,
    animator: null,
    stepAccum: 0,
    hoverCell: null,
    mazeLayout: { ox: 0, oy: 0, cellSz: 40, gridPx: 400 },
    lastStackRenderKey: "",
    lastPoppedCount: -1,
  };

  function updateSizePills() {
    document.querySelectorAll("[data-size]").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.size) === state.selectedSize);
    });
  }

  function updateSpeedPills() {
    document.querySelectorAll(".speed-btn").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.speed) === state.speedMult);
    });
  }

  function syncUiPanels() {
    if (!state.engine) return;
    const eng = state.engine;
    const anim = state.animator;

    // Mode Badge & Control Bar visibility
    modeBadge.textContent = state.mode === "AUTO" ? "AUTO DFS" : "MANUAL PLAY";
    modeBadge.className = `mode-badge ${state.mode === "AUTO" ? "auto" : "manual"}`;

    const finishedSettled = eng.finished && !anim.isMoving();
    if (finishedSettled && !state.showVictoryModal) {
      autoControls.classList.add("hidden");
      manualControls.classList.add("hidden");
      winBanner.classList.remove("hidden");
      const isMobile = window.innerWidth <= 680;
      winBannerText.textContent = isMobile
        ? `🎉 FREE! Path: ${eng.finalPath().length} • Moves: ${eng.movesCount}`
        : `SPIDER IS FREE! • Final Path: ${eng.finalPath().length} cells • Total Moves: ${eng.movesCount} • Popped: ${eng.poppedCount}`;
    } else {
      winBanner.classList.add("hidden");
      autoControls.classList.toggle("hidden", state.mode !== "AUTO");
      manualControls.classList.toggle("hidden", state.mode !== "MANUAL");
    }

    // Victory Modal
    if (finishedSettled && state.showVictoryModal) {
      const path = eng.finalPath();
      victorySub.textContent = `Escaped from A (0,0) to B (${eng.maze.goal[0]},${eng.maze.goal[1]}) via Stack DFS`;
      vPathLen.textContent = `${path.length} cells`;
      vMoves.textContent = String(eng.movesCount);
      vPopped.textContent = String(eng.poppedCount);
      vPathList.textContent = path.map(([r, c]) => `(${r},${c})`).join(" → ");
      victoryModal.classList.remove("hidden");
    } else {
      victoryModal.classList.add("hidden");
    }

    // Auto / Manual control states
    btnPlayPause.textContent = state.autoRunning
      ? "Pause"
      : eng.finished
      ? "Solved"
      : "Play";
    btnPlayPause.disabled = eng.finished;
    btnStep.disabled = eng.finished;

    const atDeadEnd = eng.isAtDeadEnd();
    const canPop = eng.stack.length > 1 && !eng.finished;
    btnManualPop.disabled = !canPop;
    btnManualPop.classList.toggle("dead-end", atDeadEnd && canPop);
    btnToAuto.disabled = eng.finished;
    manualHint.textContent = atDeadEnd
      ? "DEAD END! Click POP or press Backspace"
      : "Arrows / WASD / Click adjacent dot";
    manualHint.classList.toggle("dead-end", atDeadEnd);

    // Joystick Pad visibility & state
    if (joystickPad) {
      const showJoy = state.mode === "MANUAL" && !finishedSettled && state.showJoystick;
      joystickPad.classList.toggle("hidden", !showJoy);
      if (btnToggleJoy) {
        btnToggleJoy.classList.toggle("active", state.showJoystick);
      }
      if (joyPop) {
        joyPop.disabled = !canPop;
        joyPop.classList.toggle("dead-end", atDeadEnd && canPop);
      }
    }

    // Metrics
    statMoves.textContent = String(eng.movesCount);
    statPopped.textContent = String(eng.poppedCount);
    statStackSize.textContent = String(eng.stack.length);

    // PUSH / POP active badges
    const pushActive =
      anim.pushBadgeTimer > 0 ||
      ((eng.lastAction === "PUSH" || eng.lastAction === "WON") &&
        anim.popBadgeTimer === 0);
    const popActive =
      anim.popBadgeTimer > 0 ||
      (eng.lastAction === "POP" && anim.pushBadgeTimer === 0);

    badgePush.classList.toggle("active-push", pushActive);
    badgePop.classList.toggle("active-pop", popActive);

    eventBanner.textContent = eng.lastMessage;
    eventBanner.className = "event-banner";
    if (eng.lastAction === "POP") eventBanner.classList.add("pop");
    else if (eng.lastAction === "WON") eventBanner.classList.add("won");

    // Re-render Stack DOM only when contents or finish state change
    const items = eng.stack.items();
    const stackKey = `${items.map(([r, c]) => `${r},${c}`).join("|")}:${eng.finished}`;
    if (stackKey !== state.lastStackRenderKey) {
      state.lastStackRenderKey = stackKey;
      stackContainer.innerHTML = "";
      for (let idx = items.length - 1; idx >= 0; idx--) {
        const [r, c] = items[idx];
        const isBase = idx === 0;
        const isTop = idx === items.length - 1;
        const isGoal = eng.isGoal([r, c]);

        const slot = document.createElement("div");
        slot.className = "stack-slot";
        if (isBase) slot.classList.add("base");
        if (isTop) {
          slot.classList.add("top");
          if (eng.finished) slot.classList.add("won");
        }

        const prefix = isBase ? "A " : isGoal ? "B " : "";
        const label = document.createElement("span");
        label.textContent = `${prefix}(${r}, ${c})`;
        slot.appendChild(label);

        if (isTop) {
          const tag = document.createElement("span");
          tag.className = `slot-tag top${eng.finished ? " won" : ""}`;
          tag.textContent = "TOP";
          slot.appendChild(tag);
        } else if (isBase) {
          const tag = document.createElement("span");
          tag.className = "slot-tag base";
          tag.textContent = "BASE";
          slot.appendChild(tag);
        }
        stackContainer.appendChild(slot);
      }
      // Keep TOP visible at the top of the scrollable container
      stackContainer.scrollTop = 0;
    }

    // Re-render Popped Dead Ends chips when count changes
    if (eng.poppedCells.length !== state.lastPoppedCount) {
      state.lastPoppedCount = eng.poppedCells.length;
      poppedCountLbl.textContent = String(eng.poppedCells.length);
      poppedList.innerHTML = "";
      if (eng.poppedCells.length === 0) {
        const empty = document.createElement("span");
        empty.className = "popped-empty";
        empty.textContent = "None yet — spider hasn't hit a dead end.";
        poppedList.appendChild(empty);
      } else {
        eng.poppedCells.forEach(([r, c], idx) => {
          const chip = document.createElement("span");
          chip.className = "popped-chip";
          if (idx === eng.poppedCells.length - 1) chip.classList.add("latest");
          chip.textContent = `(${r},${c})`;
          poppedList.appendChild(chip);
        });
        poppedList.scrollTop = poppedList.scrollHeight;
      }
    }
  }

  async function startGame(mode, newMaze = true) {
    state.mode = mode;
    state.autoRunning = mode === "AUTO";
    state.showVictoryModal = true;
    state.stepAccum = 0;

    if (newMaze || !state.maze) {
      state.maze = await fetchOrGenerateMaze(state.selectedSize);
      state.engine = new FreedoxEngine(state.maze);
      state.animator = new SpiderAnimator(state.maze.start);
    } else {
      state.engine.reset();
      state.animator.reset(state.maze.start);
    }

    state.lastStackRenderKey = "";
    state.lastPoppedCount = -1;
    state.screen = "GAME";
    homeScreen.classList.remove("active");
    gameScreen.classList.add("active");
    updateSizePills();
    updateSpeedPills();
    resizeMazeCanvas();
    syncUiPanels();
  }

  function resetMaze() {
    if (!state.engine) return;
    state.engine.reset();
    state.animator.reset(state.maze.start);
    state.autoRunning = state.mode === "AUTO";
    state.showVictoryModal = true;
    state.stepAccum = 0;
    state.lastStackRenderKey = "";
    state.lastPoppedCount = -1;
    syncUiPanels();
  }

  function goHome() {
    state.screen = "HOME";
    state.autoRunning = false;
    gameScreen.classList.remove("active");
    homeScreen.classList.add("active");
  }

  function applyStepResult(res) {
    const timing = SPEED_TIMINGS[state.speedMult] || SPEED_TIMINGS[1];
    const dur = state.mode === "MANUAL" ? 0.12 : timing.anim;
    state.animator.triggerMove(res, dur);
    if (res.action === "WON") {
      state.autoRunning = false;
      state.showVictoryModal = true;
    }
    syncUiPanels();
  }

  function stepOnce() {
    if (!state.engine || state.engine.finished || state.animator.isMoving()) return;
    applyStepResult(state.engine.stepDfs());
  }

  function manualPop() {
    if (!state.engine || state.engine.finished || state.animator.isMoving()) return;
    applyStepResult(state.engine.manualPop());
  }

  function manualMoveDelta(dr, dc) {
    if (!state.engine || state.engine.finished || state.animator.isMoving()) return;
    const [r, c] = state.engine.currentPos;
    const nr = r + dr;
    const nc = c + dc;
    if (!state.maze.inBounds(nr, nc)) {
      state.engine.lastMessage = "Maze boundary wall!";
      state.animator.shakeTimer = 0.2;
      syncUiPanels();
      return;
    }
    applyStepResult(state.engine.manualMove([nr, nc]));
  }

  function resizeMazeCanvas() {
    if (state.screen !== "GAME") return;
    const rect = mazeCard.getBoundingClientRect();
    const availW = Math.max(240, rect.width - 24);
    const availH = Math.max(240, rect.height - 24);
    const cssSize = Math.floor(Math.min(availW, availH));
    const dpr = window.devicePixelRatio || 1;
    mazeCanvas.style.width = `${cssSize}px`;
    mazeCanvas.style.height = `${cssSize}px`;
    mazeCanvas.width = Math.floor(cssSize * dpr);
    mazeCanvas.height = Math.floor(cssSize * dpr);
  }

  function renderMazeCanvas(nowSec) {
    if (!state.maze || !state.engine) return;
    const ctx = mazeCanvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const sizePx = mazeCanvas.width / dpr;
    ctx.save();
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, sizePx, sizePx);

    const maze = state.maze;
    const eng = state.engine;
    const anim = state.animator;
    const n = maze.size;

    const padCoord = 28;
    const padRightBottom = 30;
    const gridPx = Math.max(120, sizePx - padCoord - padRightBottom);
    const cellSz = gridPx / n;
    const ox = padCoord;
    const oy = padCoord;
    state.mazeLayout = { ox, oy, cellSz, gridPx };

    // Coordinate labels 0..n-1
    const coordFontPx = Math.max(10, Math.min(14, Math.floor(cellSz * 0.3)));
    ctx.font = `700 ${coordFontPx}px Consolas, monospace`;
    ctx.fillStyle = "#64748b";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (let i = 0; i < n; i++) {
      ctx.fillText(String(i), ox + (i + 0.5) * cellSz, oy - 13);
      ctx.fillText(String(i), ox - 14, oy + (i + 0.5) * cellSz);
    }

    const stackItems = eng.stack.items();
    const stackSet = new Set(stackItems.map(([r, c]) => coordKey(r, c)));
    const unvisitedNbs = new Set(
      maze.unvisitedOpenNeighbors(eng.currentPos).map(([r, c]) => coordKey(r, c))
    );
    const prevCell = eng.stack.previous();

    // Cells
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        const cell = maze.grid[r][c];
        const x0 = ox + c * cellSz;
        const y0 = oy + r * cellSz;
        const key = coordKey(r, c);
        const isStart = r === 0 && c === 0;
        const isGoal = eng.isGoal([r, c]);

        let fill = "#10182b";
        if (isStart && !cell.popped) fill = "#0b4f3c";
        else if (isGoal && (eng.finished || cell.inStack)) fill = "#0e483e";
        else if (isGoal) fill = "#6e3e0e";
        else if (cell.popped) {
          const flashing =
            anim.popFlashCell &&
            anim.popFlashCell[0] === r &&
            anim.popFlashCell[1] === c &&
            anim.popFlashTimer > 0.15;
          fill = flashing ? "#b92638" : "#5f1622";
        } else if (stackSet.has(key)) {
          fill = eng.finished ? "#0e483e" : "#173254";
        }

        ctx.fillStyle = fill;
        ctx.fillRect(x0, y0, cellSz + 0.5, cellSz + 0.5);

        if (cell.popped) {
          ctx.strokeStyle = "#991b1b";
          ctx.lineWidth = 1;
          ctx.strokeRect(x0 + 1, y0 + 1, cellSz - 2, cellSz - 2);

          const inset = Math.max(5, cellSz * 0.24);
          ctx.strokeStyle = "#ef4444";
          ctx.lineWidth = Math.max(2, cellSz * 0.06);
          ctx.beginPath();
          ctx.moveTo(x0 + inset, y0 + inset);
          ctx.lineTo(x0 + cellSz - inset, y0 + cellSz - inset);
          ctx.moveTo(x0 + cellSz - inset, y0 + inset);
          ctx.lineTo(x0 + inset, y0 + cellSz - inset);
          ctx.stroke();
        }

        if (state.mode === "MANUAL" && !eng.finished && !anim.isMoving()) {
          const hovered =
            state.hoverCell && state.hoverCell[0] === r && state.hoverCell[1] === c;
          if (unvisitedNbs.has(key)) {
            ctx.fillStyle = hovered ? "#22d3ee" : "rgba(56, 130, 180, 0.75)";
            ctx.beginPath();
            ctx.arc(
              x0 + cellSz * 0.5,
              y0 + cellSz * 0.5,
              Math.max(4, cellSz * (hovered ? 0.16 : 0.1)),
              0,
              Math.PI * 2
            );
            ctx.fill();
          } else if (prevCell && prevCell[0] === r && prevCell[1] === c && hovered) {
            ctx.strokeStyle = "#f87171";
            ctx.lineWidth = 2;
            ctx.strokeRect(x0 + 4, y0 + 4, cellSz - 8, cellSz - 8);
          }
        }
      }
    }

    // Start A and Exit B badges
    const badgePx = Math.max(12, Math.min(18, Math.floor(cellSz * 0.36)));
    ctx.font = `800 ${badgePx}px Segoe UI, sans-serif`;
    ctx.fillStyle = "#34d399";
    ctx.textAlign = "left";
    ctx.textBaseline = "top";
    ctx.fillText("A", ox + 5, oy + 4);

    const bCx = ox + (n - 0.5) * cellSz;
    const bCy = oy + (n - 0.5) * cellSz;
    const pulse = 0.5 + 0.5 * Math.sin(nowSec * 4.5);
    const bCol = eng.finished ? "#34d399" : "#fbbf24";
    ctx.strokeStyle = bCol;
    ctx.lineWidth = Math.max(2, cellSz * 0.07);
    ctx.beginPath();
    ctx.arc(bCx, bCy, Math.max(6, cellSz * (0.28 + 0.03 * pulse)), 0, Math.PI * 2);
    ctx.stroke();

    ctx.fillStyle = bCol;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("B", bCx, bCy);

    // Active Path Line
    if (stackItems.length > 0) {
      const pts = [];
      const limit =
        anim.isMoving() && (eng.lastAction === "PUSH" || eng.lastAction === "WON")
          ? stackItems.length - 1
          : stackItems.length;
      for (let i = 0; i < limit; i++) {
        const [pr, pc] = stackItems[i];
        pts.push([ox + (pc + 0.5) * cellSz, oy + (pr + 0.5) * cellSz]);
      }
      if (anim.isMoving()) {
        const [sr, sc] = anim.currentGridPos();
        pts.push([ox + (sc + 0.5) * cellSz, oy + (sr + 0.5) * cellSz]);
      }

      if (pts.length >= 2) {
        const glowCol = eng.finished ? "#10b981" : "#0e7490";
        const lineCol = eng.finished ? "#34d399" : "#38bdf8";
        ctx.lineCap = "round";
        ctx.lineJoin = "round";

        ctx.strokeStyle = glowCol;
        ctx.lineWidth = Math.max(5, cellSz * 0.22);
        ctx.beginPath();
        ctx.moveTo(pts[0][0], pts[0][1]);
        for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
        ctx.stroke();

        ctx.strokeStyle = lineCol;
        ctx.lineWidth = Math.max(3, cellSz * 0.11);
        ctx.beginPath();
        ctx.moveTo(pts[0][0], pts[0][1]);
        for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
        ctx.stroke();

        ctx.fillStyle = lineCol;
        const dotR = Math.max(2.5, cellSz * 0.06);
        for (let i = 0; i < pts.length - 1; i++) {
          ctx.beginPath();
          ctx.arc(pts[i][0], pts[i][1], dotR, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    // Crisp Maze Walls
    ctx.strokeStyle = "#e2e8f0";
    ctx.lineWidth = Math.max(2, Math.min(5, cellSz * 0.09));
    ctx.lineCap = "round";
    ctx.beginPath();
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        const w = maze.grid[r][c].walls;
        const x0 = ox + c * cellSz;
        const y0 = oy + r * cellSz;
        const x1 = x0 + cellSz;
        const y1 = y0 + cellSz;
        if (w.N) {
          ctx.moveTo(x0, y0);
          ctx.lineTo(x1, y0);
        }
        if (w.S) {
          ctx.moveTo(x0, y1);
          ctx.lineTo(x1, y1);
        }
        if (w.W) {
          ctx.moveTo(x0, y0);
          ctx.lineTo(x0, y1);
        }
        if (w.E) {
          ctx.moveTo(x1, y0);
          ctx.lineTo(x1, y1);
        }
      }
    }
    ctx.stroke();

    // IN / OUT labels
    ctx.font = "800 11px Segoe UI, sans-serif";
    ctx.fillStyle = "#34d399";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    ctx.fillText("IN", ox - 5, oy + cellSz * 0.5);
    ctx.fillStyle = "#fbbf24";
    ctx.textAlign = "left";
    ctx.fillText("OUT", ox + gridPx + 5, oy + (n - 0.5) * cellSz);

    // Animated Spider
    const [sr, sc] = anim.currentGridPos();
    drawSpider(
      ctx,
      ox + (sc + 0.5) * cellSz,
      oy + (sr + 0.5) * cellSz,
      cellSz * 0.32,
      anim.angle,
      anim.walkPhase,
      eng.isAtDeadEnd() && !anim.isMoving(),
      eng.finished && !anim.isMoving()
    );

    ctx.restore();
  }

  function renderHomeSpider(nowSec) {
    const ctx = homeSpiderCanvas.getContext("2d");
    ctx.clearRect(0, 0, homeSpiderCanvas.width, homeSpiderCanvas.height);
    drawSpider(
      ctx,
      38,
      38,
      20,
      Math.sin(nowSec * 1.4) * 0.35,
      nowSec * 6.0,
      false,
      false
    );
  }

  function getMazeCellFromMouse(evt) {
    const rect = mazeCanvas.getBoundingClientRect();
    const x = evt.clientX - rect.left;
    const y = evt.clientY - rect.top;
    const { ox, oy, cellSz, gridPx } = state.mazeLayout;
    if (x < ox || y < oy || x >= ox + gridPx || y >= oy + gridPx) return null;
    const c = Math.floor((x - ox) / cellSz);
    const r = Math.floor((y - oy) / cellSz);
    return state.maze && state.maze.inBounds(r, c) ? [r, c] : null;
  }

  // Event Listeners
  document.querySelectorAll("[data-size]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedSize = Number(btn.dataset.size);
      updateSizePills();
      if (state.screen === "GAME") startGame(state.mode, true);
    });
  });

  document.getElementById("btn-start-auto").addEventListener("click", () => startGame("AUTO", true));
  document.getElementById("btn-start-manual").addEventListener("click", () => startGame("MANUAL", true));

  document.getElementById("btn-reset").addEventListener("click", resetMaze);
  document.getElementById("btn-new-maze").addEventListener("click", () => startGame(state.mode, true));
  document.getElementById("btn-home").addEventListener("click", goHome);

  btnPlayPause.addEventListener("click", () => {
    if (state.engine && !state.engine.finished) {
      state.autoRunning = !state.autoRunning;
      syncUiPanels();
    }
  });
  btnStep.addEventListener("click", () => {
    state.autoRunning = false;
    stepOnce();
  });

  document.querySelectorAll(".speed-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.speedMult = Number(btn.dataset.speed);
      updateSpeedPills();
    });
  });

  function toggleMode() {
    if (!state.engine) return;
    if (state.mode === "AUTO") {
      state.mode = "MANUAL";
      state.autoRunning = false;
    } else {
      state.mode = "AUTO";
      state.autoRunning = !state.engine.finished;
      state.stepAccum = 0;
    }
    syncUiPanels();
  }

  document.getElementById("btn-to-manual").addEventListener("click", toggleMode);
  btnToAuto.addEventListener("click", toggleMode);
  btnManualPop.addEventListener("click", manualPop);

  // Joystick button listeners (responsive to both touch and mouse clicks)
  function bindJoyButton(btn, action) {
    if (!btn) return;
    let lastTime = 0;
    const handler = (evt) => {
      if (evt.cancelable) evt.preventDefault();
      const now = performance.now();
      if (now - lastTime < 90) return;
      lastTime = now;
      action();
    };
    btn.addEventListener("pointerdown", handler);
    btn.addEventListener("click", handler);
  }

  bindJoyButton(joyUp, () => manualMoveDelta(-1, 0));
  bindJoyButton(joyDown, () => manualMoveDelta(1, 0));
  bindJoyButton(joyLeft, () => manualMoveDelta(0, -1));
  bindJoyButton(joyRight, () => manualMoveDelta(0, 1));
  bindJoyButton(joyPop, () => manualPop());

  if (btnToggleJoy) {
    btnToggleJoy.addEventListener("click", () => {
      state.showJoystick = !state.showJoystick;
      syncUiPanels();
    });
  }

  document.getElementById("btn-view-maze").addEventListener("click", () => {
    state.showVictoryModal = false;
    syncUiPanels();
  });
  document.getElementById("btn-show-summary").addEventListener("click", () => {
    state.showVictoryModal = true;
    syncUiPanels();
  });
  document.getElementById("btn-v-replay").addEventListener("click", resetMaze);
  document.getElementById("btn-v-new").addEventListener("click", () => startGame(state.mode, true));
  document.getElementById("btn-v-home").addEventListener("click", goHome);

  mazeCanvas.addEventListener("mousemove", (evt) => {
    state.hoverCell = getMazeCellFromMouse(evt);
  });
  mazeCanvas.addEventListener("mouseleave", () => {
    state.hoverCell = null;
  });
  mazeCanvas.addEventListener("click", (evt) => {
    if (state.mode !== "MANUAL" || !state.engine || state.engine.finished || state.animator.isMoving()) {
      return;
    }
    const clicked = getMazeCellFromMouse(evt);
    if (!clicked) return;
    const [curR, curC] = state.engine.currentPos;
    if (Math.abs(clicked[0] - curR) + Math.abs(clicked[1] - curC) === 1) {
      applyStepResult(state.engine.manualMove(clicked));
    }
  });

  // Touch swipe & tap controls on maze canvas for mobile
  let touchStartX = null;
  let touchStartY = null;

  mazeCanvas.addEventListener(
    "touchstart",
    (evt) => {
      if (state.mode !== "MANUAL" || !state.engine || state.engine.finished) return;
      if (evt.touches.length === 1) {
        touchStartX = evt.touches[0].clientX;
        touchStartY = evt.touches[0].clientY;
      }
    },
    { passive: true }
  );

  mazeCanvas.addEventListener(
    "touchmove",
    (evt) => {
      if (state.mode === "MANUAL" && touchStartX !== null) {
        if (evt.cancelable) evt.preventDefault();
      }
    },
    { passive: false }
  );

  mazeCanvas.addEventListener("touchend", (evt) => {
    if (state.mode !== "MANUAL" || !state.engine || state.engine.finished || state.animator.isMoving()) {
      touchStartX = null;
      touchStartY = null;
      return;
    }
    if (touchStartX === null || touchStartY === null || evt.changedTouches.length === 0) return;

    const t = evt.changedTouches[0];
    const dx = t.clientX - touchStartX;
    const dy = t.clientY - touchStartY;
    touchStartX = null;
    touchStartY = null;

    if (Math.hypot(dx, dy) < 18) {
      // Tap on cell
      const clicked = getMazeCellFromMouse(t);
      if (!clicked) return;
      const [curR, curC] = state.engine.currentPos;
      if (Math.abs(clicked[0] - curR) + Math.abs(clicked[1] - curC) === 1) {
        applyStepResult(state.engine.manualMove(clicked));
      }
      return;
    }

    // Directional swipe move
    if (Math.abs(dx) > Math.abs(dy)) {
      if (dx > 0) manualMoveDelta(0, 1);
      else manualMoveDelta(0, -1);
    } else {
      if (dy > 0) manualMoveDelta(1, 0);
      else manualMoveDelta(-1, 0);
    }
  });

  function handleResize() {
    resizeMazeCanvas();
    if (state.screen === "GAME") {
      syncUiPanels();
    }
  }

  window.addEventListener("resize", handleResize);
  window.addEventListener("orientationchange", handleResize);

  window.addEventListener("keydown", (evt) => {
    if (state.screen === "HOME") {
      if (evt.key === "Enter" || evt.key === " ") {
        evt.preventDefault();
        startGame("AUTO", true);
      } else if (evt.key.toLowerCase() === "m") {
        startGame("MANUAL", true);
      }
      return;
    }

    if (evt.key === "Escape") goHome();
    else if (evt.key.toLowerCase() === "r") resetMaze();
    else if (evt.key.toLowerCase() === "n") startGame(state.mode, true);
    else if (evt.key.toLowerCase() === "m") toggleMode();
    else if (state.mode === "AUTO") {
      if (evt.key === " ") {
        evt.preventDefault();
        if (!state.engine.finished) {
          state.autoRunning = !state.autoRunning;
          syncUiPanels();
        }
      } else if (evt.key === "ArrowRight" || evt.key.toLowerCase() === "s") {
        state.autoRunning = false;
        stepOnce();
      } else if (["1", "2", "3", "4"].includes(evt.key)) {
        const speeds = { "1": 1, "2": 2, "3": 4, "4": 8 };
        state.speedMult = speeds[evt.key];
        updateSpeedPills();
      }
    } else {
      if (evt.key === "ArrowUp" || evt.key.toLowerCase() === "w") {
        evt.preventDefault();
        manualMoveDelta(-1, 0);
      } else if (evt.key === "ArrowDown" || evt.key.toLowerCase() === "s") {
        evt.preventDefault();
        manualMoveDelta(1, 0);
      } else if (evt.key === "ArrowLeft" || evt.key.toLowerCase() === "a") {
        evt.preventDefault();
        manualMoveDelta(0, -1);
      } else if (evt.key === "ArrowRight" || evt.key.toLowerCase() === "d") {
        evt.preventDefault();
        manualMoveDelta(0, 1);
      } else if (evt.key === "Backspace" || evt.key.toLowerCase() === "z") {
        evt.preventDefault();
        manualPop();
      }
    }
  });

  // Main 60 FPS Animation Loop
  let lastTime = performance.now();
  function frame(now) {
    const dt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;
    const nowSec = now / 1000;

    if (state.screen === "HOME") {
      renderHomeSpider(nowSec);
    } else if (state.engine && state.animator) {
      const wasMoving = state.animator.isMoving();
      state.animator.update(dt);
      const justSettled = wasMoving && !state.animator.isMoving();

      if (
        state.mode === "AUTO" &&
        state.autoRunning &&
        !state.engine.finished &&
        !state.animator.isMoving()
      ) {
        const timing = SPEED_TIMINGS[state.speedMult] || SPEED_TIMINGS[1];
        state.stepAccum += dt;
        if (state.stepAccum >= timing.interval) {
          state.stepAccum = 0;
          stepOnce();
        }
      } else if (justSettled && state.engine.finished) {
        syncUiPanels();
      }

      renderMazeCanvas(nowSec);
    }

    requestAnimationFrame(frame);
  }

  requestAnimationFrame(frame);
})();

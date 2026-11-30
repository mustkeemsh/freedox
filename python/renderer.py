"""Pygame UI renderer, animations, and screens for Freedox (Free the Spider)."""

from dataclasses import dataclass
import math
import time
from typing import Callable, Dict, List, Optional, Tuple

import pygame

from maze import Coord, Maze
from solver import FreedoxEngine, StepResult

# Palette
BG_DARK = (11, 17, 32)
PANEL_BG = (20, 30, 51)
PANEL_ALT = (28, 41, 68)
PANEL_BORDER = (51, 65, 85)

CELL_UNVISITED = (16, 24, 43)
CELL_STACK = (23, 50, 84)
CELL_STACK_WON = (14, 72, 62)
CELL_POPPED = (95, 22, 34)
CELL_POPPED_FLASH = (185, 38, 56)
CELL_START = (11, 79, 60)
CELL_GOAL = (110, 62, 14)

WALL_COLOR = (226, 232, 240)
PATH_COLOR = (56, 189, 248)
PATH_GLOW = (14, 116, 144)
PATH_WON_COLOR = (52, 211, 153)
PATH_WON_GLOW = (16, 185, 129)

EMERALD = (16, 185, 129)
EMERALD_BRIGHT = (52, 211, 153)
AMBER = (245, 158, 11)
AMBER_LIGHT = (251, 191, 36)
RED = (239, 68, 68)
RED_SOFT = (248, 113, 113)
CYAN = (34, 211, 238)
INDIGO = (99, 102, 241)

TEXT_PRIMARY = (241, 245, 249)
TEXT_MUTED = (148, 163, 184)
TEXT_DIM = (100, 116, 139)


@dataclass
class Button:
    """Clickable UI button descriptor."""

    rect: pygame.Rect
    label: str
    on_click: Callable[[], None]
    bg: Tuple[int, int, int] = PANEL_ALT
    hover_bg: Tuple[int, int, int] = (43, 61, 98)
    border: Tuple[int, int, int] = PANEL_BORDER
    text_color: Tuple[int, int, int] = TEXT_PRIMARY
    active: bool = False
    disabled: bool = False
    pulse: bool = False


class FontCache:
    """Loads crisp sans and monospace fonts with graceful fallback."""

    def __init__(self) -> None:
        self._cache: Dict[Tuple[str, int, bool], pygame.font.Font] = {}

    def get(self, size: int, bold: bool = False, mono: bool = False) -> pygame.font.Font:
        key = ("mono" if mono else "sans", size, bold)
        if key not in self._cache:
            family = "consolas,cascadiamono,couriernew" if mono else "segoeui,arial,helvetica"
            self._cache[key] = pygame.font.SysFont(family, size, bold=bold)
        return self._cache[key]


class SpiderAnimator:
    """Smoothly interpolates spider position, facing angle, and walking leg cycle."""

    def __init__(self, start_cell: Coord) -> None:
        self.from_cell: Coord = start_cell
        self.to_cell: Coord = start_cell
        self.progress: float = 1.0
        self.duration: float = 0.16
        self.angle: float = 0.0  # radians, 0 = facing East
        self.walk_phase: float = 0.0
        self.pop_flash_cell: Optional[Coord] = None
        self.pop_flash_timer: float = 0.0
        self.push_badge_timer: float = 0.0
        self.pop_badge_timer: float = 0.0
        self.shake_timer: float = 0.0

    def reset(self, start_cell: Coord) -> None:
        self.from_cell = start_cell
        self.to_cell = start_cell
        self.progress = 1.0
        self.angle = 0.0
        self.walk_phase = 0.0
        self.pop_flash_cell = None
        self.pop_flash_timer = 0.0
        self.push_badge_timer = 0.0
        self.pop_badge_timer = 0.0
        self.shake_timer = 0.0

    def trigger_move(self, result: StepResult, duration: float) -> None:
        if result.action == "BLOCKED":
            self.shake_timer = 0.25
            return

        if result.from_cell != result.to_cell:
            self.from_cell = result.from_cell
            self.to_cell = result.to_cell
            self.progress = 0.0
            self.duration = max(0.03, duration)
            dr = result.to_cell[0] - result.from_cell[0]
            dc = result.to_cell[1] - result.from_cell[1]
            self.angle = math.atan2(dr, dc)

        if result.action in ("PUSH", "WON"):
            self.push_badge_timer = 0.45
        elif result.action == "POP":
            self.pop_badge_timer = 0.55
            self.pop_flash_cell = result.from_cell
            self.pop_flash_timer = 0.50

    def update(self, dt: float) -> None:
        if self.progress < 1.0:
            self.progress = min(1.0, self.progress + dt / self.duration)
            self.walk_phase += dt * 26.0
        else:
            # Subtle idle leg breathing
            self.walk_phase += dt * 3.0

        self.pop_flash_timer = max(0.0, self.pop_flash_timer - dt)
        if self.pop_flash_timer == 0.0:
            self.pop_flash_cell = None
        self.push_badge_timer = max(0.0, self.push_badge_timer - dt)
        self.pop_badge_timer = max(0.0, self.pop_badge_timer - dt)
        self.shake_timer = max(0.0, self.shake_timer - dt)

    def current_grid_pos(self) -> Tuple[float, float]:
        t = self.progress
        # Smoothstep easing
        eased = t * t * (3.0 - 2.0 * t)
        r = self.from_cell[0] + (self.to_cell[0] - self.from_cell[0]) * eased
        c = self.from_cell[1] + (self.to_cell[1] - self.from_cell[1]) * eased
        if self.shake_timer > 0.0:
            c += math.sin(self.shake_timer * 65.0) * 0.09
        return r, c

    def is_moving(self) -> bool:
        return self.progress < 1.0


def draw_rounded_box(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg: Tuple[int, int, int],
    border: Optional[Tuple[int, int, int]] = None,
    radius: int = 10,
    border_width: int = 1,
) -> None:
    """Draw a rounded rectangle with optional border."""
    pygame.draw.rect(surface, bg, rect, border_radius=radius)
    if border is not None and border_width > 0:
        pygame.draw.rect(surface, border, rect, width=border_width, border_radius=radius)


def draw_button(
    surface: pygame.Surface,
    btn: Button,
    fonts: FontCache,
    mouse_pos: Tuple[int, int],
    now: float,
) -> None:
    """Render an interactive button with hover, active, and pulse states."""
    hovered = btn.rect.collidepoint(mouse_pos) and not btn.disabled
    bg = btn.hover_bg if hovered else btn.bg
    border = btn.border
    text_color = btn.text_color

    if btn.disabled:
        bg = (22, 31, 49)
        border = (40, 52, 74)
        text_color = TEXT_DIM
    elif btn.active:
        border = CYAN
    elif btn.pulse:
        pulse_val = 0.5 + 0.5 * math.sin(now * 7.0)
        border = (
            int(180 + 75 * pulse_val),
            int(50 + 30 * pulse_val),
            int(60 + 25 * pulse_val),
        )

    draw_rounded_box(surface, btn.rect, bg, border=border, radius=8, border_width=2 if (btn.active or btn.pulse) else 1)
    font = fonts.get(15, bold=True)
    txt = font.render(btn.label, True, text_color)
    surface.blit(txt, txt.get_rect(center=btn.rect.center))


def draw_spider(
    surface: pygame.Surface,
    cx: float,
    cy: float,
    radius: float,
    angle: float,
    walk_phase: float,
    at_dead_end: bool = False,
    won: bool = False,
) -> None:
    """Draw an animated 8-legged spider centered at (cx, cy)."""
    r = max(8.0, radius)
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    perp_x = -sin_a
    perp_y = cos_a

    # Drop shadow
    shadow_surf = pygame.Surface((int(r * 3.4), int(r * 3.4)), pygame.SRCALPHA)
    pygame.draw.circle(shadow_surf, (0, 0, 0, 95), (int(r * 1.7), int(r * 1.85)), int(r * 0.95))
    surface.blit(shadow_surf, (cx - r * 1.7, cy - r * 1.7))

    # 8 articulated legs (4 per side)
    leg_color = (226, 232, 240) if won else ((252, 165, 165) if at_dead_end else (148, 163, 184))
    leg_angles = (-0.95, -0.40, 0.20, 0.78)
    leg_w = max(2, int(r * 0.14))

    for side in (-1, 1):
        for idx, base_off in enumerate(leg_angles):
            # Alternating gait across legs
            gait = math.sin(walk_phase + idx * 1.4 + (0.0 if side == 1 else math.pi))
            swing = gait * 0.22
            leg_dir = angle + side * (math.pi * 0.5 + base_off) + swing

            root_x = cx + cos_a * (r * (0.15 - idx * 0.12)) + perp_x * (side * r * 0.30)
            root_y = cy + sin_a * (r * (0.15 - idx * 0.12)) + perp_y * (side * r * 0.30)

            knee_len = r * 0.78
            knee_x = root_x + math.cos(leg_dir) * knee_len
            knee_y = root_y + math.sin(leg_dir) * knee_len

            foot_dir = leg_dir + side * 0.55
            foot_len = r * 0.58
            foot_x = knee_x + math.cos(foot_dir) * foot_len
            foot_y = knee_y + math.sin(foot_dir) * foot_len

            pygame.draw.line(surface, leg_color, (root_x, root_y), (knee_x, knee_y), leg_w)
            pygame.draw.line(surface, leg_color, (knee_x, knee_y), (foot_x, foot_y), leg_w)
            pygame.draw.circle(surface, leg_color, (int(foot_x), int(foot_y)), max(1, leg_w // 2))

    # Abdomen (rear segment) & Cephalothorax (front head)
    ab_x = cx - cos_a * r * 0.34
    ab_y = cy - sin_a * r * 0.34
    head_x = cx + cos_a * r * 0.28
    head_y = cy + sin_a * r * 0.28

    body_fill = (22, 34, 56)
    body_rim = EMERALD_BRIGHT if won else (RED if at_dead_end else CYAN)

    pygame.draw.circle(surface, body_fill, (int(ab_x), int(ab_y)), int(r * 0.54))
    pygame.draw.circle(surface, body_rim, (int(ab_x), int(ab_y)), int(r * 0.54), max(1, int(r * 0.11)))

    # Cute hourglass / dorsal dot on abdomen
    pygame.draw.circle(surface, body_rim, (int(ab_x), int(ab_y)), max(2, int(r * 0.16)))

    pygame.draw.circle(surface, body_fill, (int(head_x), int(head_y)), int(r * 0.38))
    pygame.draw.circle(surface, body_rim, (int(head_x), int(head_y)), int(r * 0.38), max(1, int(r * 0.10)))

    # Glowing eyes facing direction of travel
    eye_color = AMBER_LIGHT if won else (RED_SOFT if at_dead_end else (248, 250, 252))
    eye_r = max(2, int(r * 0.11))
    for side in (-1, 1):
        ex = head_x + cos_a * r * 0.20 + perp_x * side * r * 0.14
        ey = head_y + sin_a * r * 0.20 + perp_y * side * r * 0.14
        pygame.draw.circle(surface, eye_color, (int(ex), int(ey)), eye_r)


class FreedoxRenderer:
    """Renders both the Home Screen and the interactive Freedox Game Screen."""

    def __init__(self) -> None:
        self.fonts = FontCache()
        self.buttons: List[Button] = []
        self.maze_rect: pygame.Rect = pygame.Rect(0, 0, 100, 100)
        self.cell_size: float = 40.0
        self.stack_box_rect: pygame.Rect = pygame.Rect(0, 0, 100, 100)
        self.stack_scroll_offset: int = 0
        self.cell_rects: Dict[Coord, pygame.Rect] = {}

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        """Invoke any button clicked at pos. Returns True if a button handled it."""
        for btn in self.buttons:
            if not btn.disabled and btn.rect.collidepoint(pos):
                btn.on_click()
                return True
        return False

    def cell_at_pos(self, pos: Tuple[int, int]) -> Optional[Coord]:
        """Return maze (row, col) under screen pos, if any."""
        if not self.maze_rect.collidepoint(pos):
            return None
        for coord, rect in self.cell_rects.items():
            if rect.collidepoint(pos):
                return coord
        return None

    def render_home(
        self,
        surface: pygame.Surface,
        selected_size: int,
        on_select_size: Callable[[int], None],
        on_start_auto: Callable[[], None],
        on_start_manual: Callable[[], None],
        mouse_pos: Tuple[int, int],
    ) -> None:
        """Render the FREEDOX Home Screen."""
        self.buttons.clear()
        self.cell_rects.clear()
        w, h = surface.get_size()
        now = time.monotonic()

        surface.fill(BG_DARK)
        self._draw_decorative_web(surface, w, h, now)

        # Central card
        card_w = min(840, w - 60)
        card_h = min(640, h - 50)
        card = pygame.Rect((w - card_w) // 2, (h - card_h) // 2, card_w, card_h)
        draw_rounded_box(surface, card, (16, 25, 44), border=PANEL_BORDER, radius=18, border_width=2)

        cx = card.centerx
        y = card.top + 34

        # Animated spider badge at top
        badge_y = y + 26
        pygame.draw.circle(surface, (23, 45, 78), (cx, badge_y), 32)
        pygame.draw.circle(surface, EMERALD, (cx, badge_y), 32, 2)
        draw_spider(
            surface,
            float(cx),
            float(badge_y),
            18.0,
            math.sin(now * 1.4) * 0.35,
            now * 6.0,
            won=False,
        )

        y = badge_y + 48
        title = self.fonts.get(46, bold=True).render("FREEDOX", True, TEXT_PRIMARY)
        surface.blit(title, title.get_rect(center=(cx, y)))

        y += 34
        subtitle = self.fonts.get(18, bold=True).render(
            "Free the Spider  •  Stack (DFS & Backtracking)", True, CYAN
        )
        surface.blit(subtitle, subtitle.get_rect(center=(cx, y)))

        # Story & Rules two-column card
        y += 30
        info_rect = pygame.Rect(card.left + 36, y, card_w - 72, 186)
        draw_rounded_box(surface, info_rect, PANEL_BG, border=PANEL_BORDER, radius=12)

        story_lines = [
            "THE STORY",
            "A spider is trapped at entrance A (0,0) of a square maze.",
            "Every forward step PUSHes the new cell onto a Stack.",
            "When a cell has no unvisited way forward, it is a dead end:",
            "the cell is POPped in red, and the spider backtracks until",
            "it finds another path — repeating until it escapes at B!",
        ]
        sy = info_rect.top + 16
        for i, line in enumerate(story_lines):
            font = self.fonts.get(13 if i == 0 else 15, bold=(i == 0))
            color = EMERALD_BRIGHT if i == 0 else TEXT_PRIMARY
            surface.blit(font.render(line, True, color), (info_rect.left + 20, sy))
            sy += 24 if i == 0 else 26

        # Mini legend strip inside right side of info_rect
        legend_x = info_rect.right - 220
        if card_w >= 720:
            pygame.draw.line(
                surface,
                PANEL_BORDER,
                (legend_x - 18, info_rect.top + 14),
                (legend_x - 18, info_rect.bottom - 14),
                1,
            )
            legend_items = [
                (EMERALD, "A : Entrance (Stack Base)"),
                (AMBER_LIGHT, "B : Exit (Freedom)"),
                (PATH_COLOR, "Line : Active Stack Path"),
                (RED, "Red : Popped Dead End"),
                (CYAN, "TOP : Current Spider Cell"),
            ]
            ly = info_rect.top + 22
            surface.blit(
                self.fonts.get(13, bold=True).render("VISUAL GUIDE", True, AMBER_LIGHT),
                (legend_x, ly - 6),
            )
            ly += 22
            for color, label in legend_items:
                pygame.draw.circle(surface, color, (legend_x + 7, ly + 8), 6)
                surface.blit(self.fonts.get(14).render(label, True, TEXT_MUTED), (legend_x + 22, ly))
                ly += 27

        # Grid size selector
        y = info_rect.bottom + 26
        size_lbl = self.fonts.get(14, bold=True).render("SELECT MAZE SIZE", True, TEXT_MUTED)
        surface.blit(size_lbl, size_lbl.get_rect(center=(cx, y)))

        y += 20
        sizes = [8, 10, 12, 15]
        btn_w, btn_h, gap = 104, 42, 14
        total_sw = len(sizes) * btn_w + (len(sizes) - 1) * gap
        sx = cx - total_sw // 2
        for sz in sizes:
            r = pygame.Rect(sx, y, btn_w, btn_h)
            is_sel = sz == selected_size
            self.buttons.append(
                Button(
                    rect=r,
                    label=f"{sz} x {sz}",
                    on_click=lambda s=sz: on_select_size(s),
                    bg=(22, 62, 92) if is_sel else PANEL_ALT,
                    hover_bg=(30, 82, 120) if is_sel else (40, 56, 88),
                    active=is_sel,
                )
            )
            sx += btn_w + gap

        # Launch Mode Buttons
        y += 66
        launch_w, launch_h, launch_gap = 250, 54, 24
        lx = cx - (launch_w * 2 + launch_gap) // 2

        self.buttons.append(
            Button(
                rect=pygame.Rect(lx, y, launch_w, launch_h),
                label="WATCH AUTO DFS",
                on_click=on_start_auto,
                bg=(12, 110, 82),
                hover_bg=(16, 140, 104),
                border=EMERALD_BRIGHT,
            )
        )
        self.buttons.append(
            Button(
                rect=pygame.Rect(lx + launch_w + launch_gap, y, launch_w, launch_h),
                label="PLAY MANUAL MODE",
                on_click=on_start_manual,
                bg=(58, 63, 148),
                hover_bg=(77, 83, 185),
                border=(129, 140, 248),
            )
        )

        for btn in self.buttons:
            draw_button(surface, btn, self.fonts, mouse_pos, now)

        # Footer shortcut hint
        hint = self.fonts.get(13).render(
            "Shortcuts: ENTER = Watch Auto DFS   •   M = Play Manual   •   ESC = Exit",
            True,
            TEXT_DIM,
        )
        surface.blit(hint, hint.get_rect(center=(cx, card.bottom - 24)))

    def _draw_decorative_web(
        self, surface: pygame.Surface, w: int, h: int, now: float
    ) -> None:
        """Draw subtle spiderweb corner geometry on the Home Screen."""
        web_color = (24, 36, 62)
        for origin in ((0, 0), (w, h)):
            ox, oy = origin
            for ring in range(1, 7):
                pygame.draw.circle(surface, web_color, (ox, oy), ring * 95, 1)
            for k in range(8):
                ang = (math.pi / 14.0) * k + (0.0 if ox == 0 else math.pi)
                ex = ox + math.cos(ang) * 620
                ey = oy + math.sin(ang) * 620
                pygame.draw.line(surface, web_color, (ox, oy), (ex, ey), 1)

        # Subtle floating grid dots
        phase = math.sin(now * 1.5) * 4
        for gx in range(80, w, 120):
            for gy in range(80, h, 120):
                pygame.draw.circle(surface, (21, 32, 54), (gx, int(gy + phase)), 2)

    def render_game(
        self,
        surface: pygame.Surface,
        engine: FreedoxEngine,
        animator: SpiderAnimator,
        mode: str,  # "AUTO" or "MANUAL"
        auto_running: bool,
        speed_mult: int,
        show_victory_modal: bool,
        mouse_pos: Tuple[int, int],
        callbacks: Dict[str, Callable],
    ) -> None:
        """Render the active Freedox Game Screen (Header, Maze, Controls, Stack Side Panel)."""
        self.buttons.clear()
        self.cell_rects.clear()
        w, h = surface.get_size()
        now = time.monotonic()

        surface.fill(BG_DARK)

        # 1. Top Bar
        header_h = 58
        self._draw_header(surface, w, header_h, engine.maze.size, mode, callbacks)

        # Layout split: Left/Center Maze + Bottom Controls, Right Stack Side Panel
        side_w = max(350, min(430, int(w * 0.34)))
        margin = 16
        left_w = w - side_w - margin * 3
        top_y = header_h + margin
        controls_h = 62
        maze_avail_h = h - top_y - controls_h - margin * 2

        # 2. Maze Area
        maze_panel = pygame.Rect(margin, top_y, left_w, maze_avail_h)
        draw_rounded_box(surface, maze_panel, PANEL_BG, border=PANEL_BORDER, radius=12)
        self._draw_maze(surface, maze_panel, engine, animator, mode, mouse_pos, now)

        # 3. Bottom Control Bar under Maze (or compact victory bar when inspecting maze)
        ctrl_rect = pygame.Rect(margin, maze_panel.bottom + margin - 4, left_w, controls_h - 4)
        if engine.finished and not animator.is_moving() and not show_victory_modal:
            self._draw_compact_win_banner(surface, ctrl_rect, engine, callbacks)
        else:
            draw_rounded_box(surface, ctrl_rect, PANEL_BG, border=PANEL_BORDER, radius=10)
            self._draw_controls(
                surface, ctrl_rect, engine, mode, auto_running, speed_mult, callbacks
            )

        # 4. Right Side Panel (Stats + PUSH/POP + Stack + Popped Dead Ends)
        side_rect = pygame.Rect(maze_panel.right + margin, top_y, side_w, h - top_y - margin)
        draw_rounded_box(surface, side_rect, PANEL_BG, border=PANEL_BORDER, radius=12)
        self._draw_side_panel(surface, side_rect, engine, animator, now)

        # 5. Victory Overlay when spider reaches B
        if engine.finished and not animator.is_moving() and show_victory_modal:
            self._draw_victory_modal(surface, maze_panel, engine, callbacks)

        # Draw all interactive buttons last so labels and borders stay sharp
        for btn in self.buttons:
            draw_button(surface, btn, self.fonts, mouse_pos, now)

    def _draw_header(
        self,
        surface: pygame.Surface,
        w: int,
        h: int,
        maze_size: int,
        mode: str,
        callbacks: Dict[str, Callable],
    ) -> None:
        header = pygame.Rect(0, 0, w, h)
        pygame.draw.rect(surface, (15, 23, 42), header)
        pygame.draw.line(surface, PANEL_BORDER, (0, h - 1), (w, h - 1), 1)

        title = self.fonts.get(22, bold=True).render("FREEDOX", True, TEXT_PRIMARY)
        surface.blit(title, (20, 14))

        mode_color = EMERALD_BRIGHT if mode == "AUTO" else (129, 140, 248)
        mode_text = "AUTO DFS" if mode == "AUTO" else "MANUAL PLAY"
        pill = pygame.Rect(132, 15, 118, 28)
        draw_rounded_box(surface, pill, PANEL_ALT, border=mode_color, radius=14)
        m_lbl = self.fonts.get(12, bold=True).render(mode_text, True, mode_color)
        surface.blit(m_lbl, m_lbl.get_rect(center=pill.center))

        # Size selector buttons in header
        sx = 272
        if w >= 1020:
            sz_title = self.fonts.get(12, bold=True).render("SIZE:", True, TEXT_MUTED)
            surface.blit(sz_title, (sx, 21))
            sx += 42
            for sz in (8, 10, 12, 15):
                r = pygame.Rect(sx, 13, 52, 32)
                self.buttons.append(
                    Button(
                        rect=r,
                        label=f"{sz}x{sz}",
                        on_click=lambda s=sz: callbacks["change_size"](s),
                        bg=(22, 62, 92) if sz == maze_size else PANEL_ALT,
                        active=(sz == maze_size),
                    )
                )
                sx += 58

        # Right-aligned action buttons
        rx = w - 20
        for label, key, bg, border in (
            ("Home", "home", PANEL_ALT, PANEL_BORDER),
            ("New Maze", "new_maze", (22, 62, 92), CYAN),
            ("Reset", "reset", PANEL_ALT, PANEL_BORDER),
        ):
            bw = 94 if key == "new_maze" else 78
            rx -= bw
            self.buttons.append(
                Button(
                    rect=pygame.Rect(rx, 12, bw, 34),
                    label=label,
                    on_click=callbacks[key],
                    bg=bg,
                    border=border,
                )
            )
            rx -= 10

    def _draw_maze(
        self,
        surface: pygame.Surface,
        panel: pygame.Rect,
        engine: FreedoxEngine,
        animator: SpiderAnimator,
        mode: str,
        mouse_pos: Tuple[int, int],
        now: float,
    ) -> None:
        maze = engine.maze
        n = maze.size
        pad_coord = 28
        pad_outer = 18
        usable_w = panel.width - pad_outer * 2 - pad_coord
        usable_h = panel.height - pad_outer * 2 - pad_coord
        grid_px = max(120, min(usable_w, usable_h))
        cell_sz = grid_px / n
        self.cell_size = cell_sz

        ox = panel.left + (panel.width - grid_px + pad_coord) // 2
        oy = panel.top + (panel.height - grid_px + pad_coord) // 2
        self.maze_rect = pygame.Rect(int(ox), int(oy), int(grid_px), int(grid_px))

        # Coordinate labels (0..n-1) along top and left edges
        coord_font = self.fonts.get(max(10, min(14, int(cell_sz * 0.30))), bold=True, mono=True)
        for i in range(n):
            lbl = coord_font.render(str(i), True, TEXT_DIM)
            cx = ox + (i + 0.5) * cell_sz
            cy = oy + (i + 0.5) * cell_sz
            surface.blit(lbl, lbl.get_rect(center=(cx, oy - 13)))
            surface.blit(lbl, lbl.get_rect(center=(ox - 14, cy)))

        # Unvisited / Visited / Popped cell fills
        stack_set = set(engine.stack.items())
        unvisited_nbs = set(maze.unvisited_open_neighbors(engine.current_pos))
        prev_stack_cell = engine.stack.previous()

        for r in range(n):
            for c in range(n):
                coord = (r, c)
                cell = maze.grid[r][c]
                x0 = int(round(ox + c * cell_sz))
                y0 = int(round(oy + r * cell_sz))
                x1 = int(round(ox + (c + 1) * cell_sz))
                y1 = int(round(oy + (r + 1) * cell_sz))
                crect = pygame.Rect(x0, y0, x1 - x0, y1 - y0)
                self.cell_rects[coord] = crect

                if coord == maze.start and not cell.popped:
                    fill = CELL_START
                elif coord == maze.goal and (engine.finished or cell.in_stack):
                    fill = CELL_STACK_WON
                elif coord == maze.goal:
                    fill = CELL_GOAL
                elif cell.popped:
                    fill = (
                        CELL_POPPED_FLASH
                        if animator.pop_flash_cell == coord and animator.pop_flash_timer > 0.2
                        else CELL_POPPED
                    )
                elif coord in stack_set:
                    fill = CELL_STACK_WON if engine.finished else CELL_STACK
                else:
                    fill = CELL_UNVISITED

                pygame.draw.rect(surface, fill, crect)

                # Popped dead-end visual marker (red X + border glow)
                if cell.popped:
                    inset = max(5, int(cell_sz * 0.24))
                    pygame.draw.rect(surface, (153, 27, 27), crect.inflate(-2, -2), 1)
                    pygame.draw.line(
                        surface,
                        RED,
                        (crect.left + inset, crect.top + inset),
                        (crect.right - inset, crect.bottom - inset),
                        max(2, int(cell_sz * 0.06)),
                    )
                    pygame.draw.line(
                        surface,
                        RED,
                        (crect.right - inset, crect.top + inset),
                        (crect.left + inset, crect.bottom - inset),
                        max(2, int(cell_sz * 0.06)),
                    )

                # Manual mode affordance: subtle cyan ring on clickable open neighbors
                if mode == "MANUAL" and not engine.finished and not animator.is_moving():
                    if coord in unvisited_nbs:
                        is_hover = crect.collidepoint(mouse_pos)
                        dot_col = CYAN if is_hover else (56, 130, 180)
                        pygame.draw.circle(
                            surface,
                            dot_col,
                            crect.center,
                            max(4, int(cell_sz * (0.16 if is_hover else 0.10))),
                        )
                    elif coord == prev_stack_cell and crect.collidepoint(mouse_pos):
                        pygame.draw.rect(surface, RED_SOFT, crect.inflate(-6, -6), 2, border_radius=4)

        # Start A and Exit B badges
        badge_font = self.fonts.get(max(12, min(18, int(cell_sz * 0.38))), bold=True)
        a_rect = self.cell_rects[maze.start]
        b_rect = self.cell_rects[maze.goal]

        a_lbl = badge_font.render("A", True, EMERALD_BRIGHT)
        surface.blit(a_lbl, (a_rect.left + 5, a_rect.top + 3))

        # Glowing portal ring on B
        pulse = 0.5 + 0.5 * math.sin(now * 4.5)
        b_ring_col = EMERALD_BRIGHT if engine.finished else AMBER_LIGHT
        pygame.draw.circle(
            surface,
            b_ring_col,
            b_rect.center,
            max(6, int(cell_sz * (0.28 + 0.03 * pulse))),
            max(2, int(cell_sz * 0.07)),
        )
        b_lbl = badge_font.render("B", True, b_ring_col)
        surface.blit(b_lbl, b_lbl.get_rect(center=b_rect.center))

        # Active Path Line connecting stack cells up to spider's live interpolated position
        stack_items = engine.stack.items()
        if stack_items:
            points: List[Tuple[float, float]] = []
            # During animation: draw line through stack minus destination if pushing, or including popped if retracting
            if animator.is_moving():
                if engine.last_action in ("PUSH", "WON") and len(stack_items) >= 2:
                    for c in stack_items[:-1]:
                        points.append(self._cell_center(ox, oy, cell_sz, c))
                elif engine.last_action == "POP":
                    for c in stack_items:
                        points.append(self._cell_center(ox, oy, cell_sz, c))
                else:
                    for c in stack_items:
                        points.append(self._cell_center(ox, oy, cell_sz, c))
                sr, sc = animator.current_grid_pos()
                points.append((ox + (sc + 0.5) * cell_sz, oy + (sr + 0.5) * cell_sz))
            else:
                for c in stack_items:
                    points.append(self._cell_center(ox, oy, cell_sz, c))

            if len(points) >= 2:
                glow_col = PATH_WON_GLOW if engine.finished else PATH_GLOW
                line_col = PATH_WON_COLOR if engine.finished else PATH_COLOR
                glow_w = max(5, int(cell_sz * 0.22))
                core_w = max(3, int(cell_sz * 0.11))
                pygame.draw.lines(surface, glow_col, False, points, glow_w)
                pygame.draw.lines(surface, line_col, False, points, core_w)
                for pt in points[:-1]:
                    pygame.draw.circle(surface, line_col, (int(pt[0]), int(pt[1])), max(3, core_w // 2 + 1))

        # Maze Walls (drawn cleanly with rounded corner caps)
        wall_w = max(2, min(5, int(cell_sz * 0.09)))
        cap_r = wall_w // 2
        for r in range(n):
            for c in range(n):
                crect = self.cell_rects[(r, c)]
                walls = maze.grid[r][c].walls
                if walls["N"]:
                    pygame.draw.line(surface, WALL_COLOR, crect.topleft, crect.topright, wall_w)
                if walls["S"]:
                    pygame.draw.line(surface, WALL_COLOR, crect.bottomleft, crect.bottomright, wall_w)
                if walls["W"]:
                    pygame.draw.line(surface, WALL_COLOR, crect.topleft, crect.bottomleft, wall_w)
                if walls["E"]:
                    pygame.draw.line(surface, WALL_COLOR, crect.topright, crect.bottomright, wall_w)
                # Fill wall intersection dots for seamless corners
                for corner in (crect.topleft, crect.topright, crect.bottomleft, crect.bottomright):
                    pygame.draw.circle(surface, WALL_COLOR, corner, cap_r)

        # Draw tiny IN / OUT arrows at A and B openings
        tag_font = self.fonts.get(11, bold=True)
        in_lbl = tag_font.render("IN", True, EMERALD_BRIGHT)
        surface.blit(in_lbl, (a_rect.left - 24, a_rect.centery - 6))
        out_lbl = tag_font.render("OUT", True, AMBER_LIGHT)
        surface.blit(out_lbl, (b_rect.right + 5, b_rect.centery - 6))

        # Animated Spider
        sr, sc = animator.current_grid_pos()
        sx = ox + (sc + 0.5) * cell_sz
        sy = oy + (sr + 0.5) * cell_sz
        draw_spider(
            surface,
            sx,
            sy,
            cell_sz * 0.32,
            animator.angle,
            animator.walk_phase,
            at_dead_end=engine.is_at_dead_end() and not animator.is_moving(),
            won=engine.finished and not animator.is_moving(),
        )

    @staticmethod
    def _cell_center(
        ox: float, oy: float, cell_sz: float, coord: Coord
    ) -> Tuple[float, float]:
        return ox + (coord[1] + 0.5) * cell_sz, oy + (coord[0] + 0.5) * cell_sz

    def _draw_controls(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        engine: FreedoxEngine,
        mode: str,
        auto_running: bool,
        speed_mult: int,
        callbacks: Dict[str, Callable],
    ) -> None:
        x = rect.left + 12
        y = rect.top + 11
        bh = rect.height - 22

        if mode == "AUTO":
            play_label = "Pause" if auto_running else ("Solved" if engine.finished else "Play")
            self.buttons.append(
                Button(
                    rect=pygame.Rect(x, y, 92, bh),
                    label=play_label,
                    on_click=callbacks["toggle_play"],
                    bg=(14, 95, 72) if auto_running else (22, 62, 92),
                    border=EMERALD_BRIGHT if auto_running else CYAN,
                    disabled=engine.finished,
                )
            )
            x += 102

            self.buttons.append(
                Button(
                    rect=pygame.Rect(x, y, 80, bh),
                    label="Step",
                    on_click=callbacks["step_once"],
                    disabled=engine.finished,
                )
            )
            x += 94

            spd_lbl = self.fonts.get(12, bold=True).render("SPEED", True, TEXT_MUTED)
            surface.blit(spd_lbl, (x, y + 10))
            x += 48
            for sp in (1, 2, 4, 8):
                self.buttons.append(
                    Button(
                        rect=pygame.Rect(x, y, 42, bh),
                        label=f"{sp}x",
                        on_click=lambda s=sp: callbacks["set_speed"](s),
                        bg=(22, 62, 92) if sp == speed_mult else PANEL_ALT,
                        active=(sp == speed_mult),
                    )
                )
                x += 48

            # Right side: Switch to Manual
            sw_w = 152
            if rect.right - sw_w - 12 > x + 6:
                self.buttons.append(
                    Button(
                        rect=pygame.Rect(rect.right - sw_w - 12, y, sw_w, bh),
                        label="Play Manual",
                        on_click=callbacks["toggle_mode"],
                        bg=(55, 58, 130),
                        border=(129, 140, 248),
                    )
                )
        else:
            at_dead_end = engine.is_at_dead_end()
            can_pop = len(engine.stack) > 1 and not engine.finished
            self.buttons.append(
                Button(
                    rect=pygame.Rect(x, y, 168, bh),
                    label="POP (Backtrack)",
                    on_click=callbacks["manual_pop"],
                    bg=(135, 30, 44) if at_dead_end else PANEL_ALT,
                    hover_bg=(170, 38, 56) if at_dead_end else (58, 42, 60),
                    border=RED if at_dead_end else PANEL_BORDER,
                    disabled=not can_pop,
                    pulse=at_dead_end and can_pop,
                )
            )
            x += 180

            self.buttons.append(
                Button(
                    rect=pygame.Rect(x, y, 150, bh),
                    label="Auto-Finish DFS",
                    on_click=callbacks["toggle_mode"],
                    bg=(12, 100, 76),
                    border=EMERALD_BRIGHT,
                    disabled=engine.finished,
                )
            )
            x += 164

            hint_txt = (
                "DEAD END! Click POP or press Backspace"
                if at_dead_end
                else "Arrows / WASD / Click adjacent dot"
            )
            hint_col = RED_SOFT if at_dead_end else TEXT_MUTED
            if rect.right - x > 140:
                surf = self.fonts.get(13, bold=at_dead_end).render(hint_txt, True, hint_col)
                surface.blit(surf, (x, y + 9))

    def _draw_side_panel(
        self,
        surface: pygame.Surface,
        panel: pygame.Rect,
        engine: FreedoxEngine,
        animator: SpiderAnimator,
        now: float,
    ) -> None:
        pad = 14
        x = panel.left + pad
        inner_w = panel.width - pad * 2
        y = panel.top + pad

        # 1. Live Metrics Row (Moves, Popped Dead Ends, Stack Depth)
        stat_gap = 8
        stat_w = (inner_w - stat_gap * 2) // 3
        stat_h = 56
        stats = [
            ("MOVES", str(engine.moves_count), CYAN),
            ("POPPED", str(engine.popped_count), RED_SOFT),
            ("STACK SIZE", str(len(engine.stack)), EMERALD_BRIGHT),
        ]
        for idx, (label, val, col) in enumerate(stats):
            sr = pygame.Rect(x + idx * (stat_w + stat_gap), y, stat_w, stat_h)
            draw_rounded_box(surface, sr, PANEL_ALT, border=PANEL_BORDER, radius=8)
            lbl_s = self.fonts.get(11, bold=True).render(label, True, TEXT_MUTED)
            val_s = self.fonts.get(22, bold=True, mono=True).render(val, True, col)
            surface.blit(lbl_s, lbl_s.get_rect(center=(sr.centerx, sr.top + 15)))
            surface.blit(val_s, val_s.get_rect(center=(sr.centerx, sr.top + 38)))

        y += stat_h + 12

        # 2. PUSH / POP Live Operation Badges + Event Message
        push_active = animator.push_badge_timer > 0 or (
            engine.last_action in ("PUSH", "WON") and animator.pop_badge_timer == 0
        )
        pop_active = animator.pop_badge_timer > 0 or (
            engine.last_action == "POP" and animator.push_badge_timer == 0
        )

        badge_w = (inner_w - 10) // 2
        push_r = pygame.Rect(x, y, badge_w, 32)
        pop_r = pygame.Rect(x + badge_w + 10, y, badge_w, 32)

        draw_rounded_box(
            surface,
            push_r,
            (13, 84, 66) if push_active else (18, 28, 46),
            border=EMERALD_BRIGHT if push_active else PANEL_BORDER,
            radius=8,
            border_width=2 if push_active else 1,
        )
        p_txt = self.fonts.get(13, bold=True).render(
            "PUSH", True, EMERALD_BRIGHT if push_active else TEXT_DIM
        )
        surface.blit(p_txt, p_txt.get_rect(center=push_r.center))

        draw_rounded_box(
            surface,
            pop_r,
            (110, 26, 38) if pop_active else (18, 28, 46),
            border=RED if pop_active else PANEL_BORDER,
            radius=8,
            border_width=2 if pop_active else 1,
        )
        q_txt = self.fonts.get(13, bold=True).render(
            "POP", True, RED_SOFT if pop_active else TEXT_DIM
        )
        surface.blit(q_txt, q_txt.get_rect(center=pop_r.center))

        y += 40

        # Live Action Banner
        msg_rect = pygame.Rect(x, y, inner_w, 34)
        msg_border = (
            EMERALD_BRIGHT
            if engine.last_action == "WON"
            else (RED if engine.last_action == "POP" else CYAN)
        )
        draw_rounded_box(surface, msg_rect, (15, 23, 42), border=msg_border, radius=8)
        msg_col = (
            EMERALD_BRIGHT
            if engine.last_action == "WON"
            else (RED_SOFT if engine.last_action == "POP" else TEXT_PRIMARY)
        )
        msg_font = self.fonts.get(13, bold=True, mono=True)
        msg_str = engine.last_message
        while msg_font.size(msg_str)[0] > inner_w - 16 and len(msg_str) > 8:
            msg_str = msg_str[:-4] + "..."
        msg_surf = msg_font.render(msg_str, True, msg_col)
        surface.blit(msg_surf, msg_surf.get_rect(center=msg_rect.center))

        y += 44

        # 3. STACK Section (Base A at bottom -> TOP at top)
        popped_section_h = 112
        stack_header_h = 24
        stack_box_h = max(140, panel.bottom - pad - popped_section_h - 10 - (y + stack_header_h))

        stk_hdr = self.fonts.get(14, bold=True).render("STACK", True, TEXT_PRIMARY)
        stk_sub = self.fonts.get(12).render("LIFO Path (Bottom: A → TOP)", True, TEXT_MUTED)
        surface.blit(stk_hdr, (x, y))
        surface.blit(stk_sub, (x + 60, y + 2))
        y += stack_header_h

        stack_rect = pygame.Rect(x, y, inner_w, stack_box_h)
        self.stack_box_rect = stack_rect
        draw_rounded_box(surface, stack_rect, (13, 20, 36), border=PANEL_BORDER, radius=10)

        items = engine.stack.items()
        slot_h = 30
        slot_gap = 5
        step_h = slot_h + slot_gap
        usable_stack_h = stack_rect.height - 44
        max_visible = max(1, usable_stack_h // step_h)

        # Keep scroll offset clamped; auto-show TOP items when stack grows
        max_scroll = max(0, len(items) - max_visible)
        if self.stack_scroll_offset > max_scroll:
            self.stack_scroll_offset = max_scroll

        # Show slice from bottom up, anchored at TOP unless user scrolled down
        end_idx = len(items) - self.stack_scroll_offset
        start_idx = max(0, end_idx - max_visible)
        visible_slice = items[start_idx:end_idx]

        # Draw from bottom of stack_rect upward so index 0 (A) sits at the bottom
        draw_y = stack_rect.bottom - 22 - slot_h
        item_font = self.fonts.get(14, bold=True, mono=True)
        tag_font = self.fonts.get(11, bold=True)

        for local_i, coord in enumerate(visible_slice):
            global_i = start_idx + local_i
            is_top = global_i == len(items) - 1
            is_start = coord == engine.maze.start
            is_goal = coord == engine.maze.goal

            slot_r = pygame.Rect(stack_rect.left + 10, draw_y, stack_rect.width - 20, slot_h)
            if is_top:
                slot_bg = (16, 78, 66) if engine.finished else (25, 68, 108)
                slot_bd = EMERALD_BRIGHT if engine.finished else CYAN
            elif is_start:
                slot_bg = (15, 55, 45)
                slot_bd = EMERALD
            else:
                slot_bg = PANEL_ALT
                slot_bd = PANEL_BORDER

            draw_rounded_box(
                surface, slot_r, slot_bg, border=slot_bd, radius=6, border_width=2 if is_top else 1
            )

            prefix = "A " if is_start else ("B " if is_goal else "")
            coord_txt = f"{prefix}({coord[0]}, {coord[1]})"
            txt_col = EMERALD_BRIGHT if is_start else (AMBER_LIGHT if is_goal else TEXT_PRIMARY)
            surface.blit(item_font.render(coord_txt, True, txt_col), (slot_r.left + 12, slot_r.top + 7))

            if is_top:
                top_pill = pygame.Rect(slot_r.right - 52, slot_r.top + 5, 44, 20)
                draw_rounded_box(
                    surface,
                    top_pill,
                    EMERALD if engine.finished else CYAN,
                    radius=5,
                    border_width=0,
                )
                tp_lbl = tag_font.render("TOP", True, BG_DARK)
                surface.blit(tp_lbl, tp_lbl.get_rect(center=top_pill.center))
            elif is_start:
                st_lbl = tag_font.render("BASE", True, EMERALD)
                surface.blit(st_lbl, (slot_r.right - 44, slot_r.top + 8))

            draw_y -= step_h

        if start_idx > 0:
            below_msg = self.fonts.get(11, bold=True).render(
                f"▼ +{start_idx} cell(s) below (base A) • scroll wheel", True, TEXT_MUTED
            )
            surface.blit(below_msg, (stack_rect.left + 14, stack_rect.bottom - 17))
        if end_idx < len(items):
            above_msg = self.fonts.get(11, bold=True).render(
                f"▲ +{len(items) - end_idx} cell(s) above (TOP)", True, CYAN
            )
            surface.blit(above_msg, (stack_rect.left + 14, stack_rect.top + 4))

        # 4. POPPED Dead Ends Panel
        py = stack_rect.bottom + 12
        popped_box = pygame.Rect(x, py, inner_w, panel.bottom - pad - py)
        draw_rounded_box(surface, popped_box, (28, 18, 28), border=(127, 29, 29), radius=10)

        p_hdr = self.fonts.get(12, bold=True).render(
            f"POPPED DEAD ENDS ({len(engine.popped_cells)})", True, RED_SOFT
        )
        surface.blit(p_hdr, (popped_box.left + 12, popped_box.top + 8))

        if not engine.popped_cells:
            empty_s = self.fonts.get(13).render("None yet — spider hasn't hit a dead end.", True, TEXT_DIM)
            surface.blit(empty_s, (popped_box.left + 12, popped_box.top + 34))
        else:
            chip_font = self.fonts.get(12, bold=True, mono=True)
            cx_pos = popped_box.left + 12
            cy_pos = popped_box.top + 32
            # Show most recent popped cells that fit cleanly inside box
            shown = engine.popped_cells[-18:]
            if len(engine.popped_cells) > len(shown):
                more_s = chip_font.render(
                    f"+{len(engine.popped_cells) - len(shown)} earlier", True, TEXT_MUTED
                )
                surface.blit(more_s, (popped_box.right - more_s.get_width() - 10, popped_box.top + 8))

            for idx, cell in enumerate(shown):
                label = f"({cell[0]},{cell[1]})"
                cw = chip_font.size(label)[0] + 12
                if cx_pos + cw > popped_box.right - 10:
                    cx_pos = popped_box.left + 12
                    cy_pos += 24
                if cy_pos + 22 > popped_box.bottom - 6:
                    break
                is_latest = idx == len(shown) - 1
                cr = pygame.Rect(cx_pos, cy_pos, cw, 20)
                draw_rounded_box(
                    surface,
                    cr,
                    (127, 29, 29) if is_latest else (69, 20, 28),
                    border=RED if is_latest else (153, 27, 27),
                    radius=5,
                )
                cs = chip_font.render(label, True, TEXT_PRIMARY if is_latest else RED_SOFT)
                surface.blit(cs, cs.get_rect(center=cr.center))
                cx_pos += cw + 6

    def _draw_victory_modal(
        self,
        surface: pygame.Surface,
        maze_panel: pygame.Rect,
        engine: FreedoxEngine,
        callbacks: Dict[str, Callable],
    ) -> None:
        """Render an inspectable celebratory summary card when spider reaches B."""
        dim = pygame.Surface((maze_panel.width, maze_panel.height), pygame.SRCALPHA)
        dim.fill((6, 10, 20, 175))
        surface.blit(dim, maze_panel.topleft)

        mw = min(490, maze_panel.width - 36)
        mh = min(370, maze_panel.height - 36)
        modal = pygame.Rect(0, 0, mw, mh)
        modal.center = maze_panel.center
        draw_rounded_box(surface, modal, (17, 27, 48), border=EMERALD_BRIGHT, radius=16, border_width=2)

        cx = modal.centerx
        y = modal.top + 26
        title = self.fonts.get(28, bold=True).render("SPIDER IS FREE!", True, EMERALD_BRIGHT)
        surface.blit(title, title.get_rect(center=(cx, y)))

        y += 30
        sub = self.fonts.get(14).render(
            f"Escaped from A {engine.maze.start} to B {engine.maze.goal} via Stack DFS",
            True,
            TEXT_MUTED,
        )
        surface.blit(sub, sub.get_rect(center=(cx, y)))

        # 3 Summary Stat Cards
        y += 28
        path = engine.final_path()
        box_w = (mw - 68) // 3
        stat_cards = [
            ("FINAL PATH", f"{len(path)} cells", EMERALD_BRIGHT),
            ("TOTAL MOVES", str(engine.moves_count), CYAN),
            ("CELLS POPPED", str(engine.popped_count), RED_SOFT),
        ]
        bx = modal.left + 22
        for lbl, val, col in stat_cards:
            r = pygame.Rect(bx, y, box_w, 66)
            draw_rounded_box(surface, r, PANEL_BG, border=PANEL_BORDER, radius=10)
            l_s = self.fonts.get(11, bold=True).render(lbl, True, TEXT_MUTED)
            v_s = self.fonts.get(20, bold=True, mono=True).render(val, True, col)
            surface.blit(l_s, l_s.get_rect(center=(r.centerx, r.top + 20)))
            surface.blit(v_s, v_s.get_rect(center=(r.centerx, r.top + 45)))
            bx += box_w + 12

        # Final path preview string
        y += 82
        path_box = pygame.Rect(modal.left + 22, y, mw - 44, 92)
        draw_rounded_box(surface, path_box, (12, 19, 34), border=PANEL_BORDER, radius=10)
        surface.blit(
            self.fonts.get(11, bold=True).render("FINAL PATH (A → B) REMAINING ON STACK", True, AMBER_LIGHT),
            (path_box.left + 12, path_box.top + 8),
        )
        path_str = " → ".join(f"({r},{c})" for r, c in path)
        p_font = self.fonts.get(12, mono=True)
        lines = self._wrap_text(path_str, p_font, path_box.width - 24, max_lines=3)
        ly = path_box.top + 28
        for ln in lines:
            surface.blit(p_font.render(ln, True, TEXT_PRIMARY), (path_box.left + 12, ly))
            ly += 19

        # Modal Buttons
        by = modal.bottom - 56
        btn_specs = [
            ("View Maze", callbacks["toggle_victory_modal"], PANEL_ALT, CYAN),
            ("Replay", callbacks["reset"], (22, 62, 92), CYAN),
            ("New Maze", callbacks["new_maze"], (12, 100, 76), EMERALD_BRIGHT),
            ("Home", callbacks["home"], PANEL_ALT, PANEL_BORDER),
        ]
        bw = (mw - 44 - 30) // 4
        bx = modal.left + 22
        for lbl, cb, bg, bd in btn_specs:
            self.buttons.append(
                Button(rect=pygame.Rect(bx, by, bw, 38), label=lbl, on_click=cb, bg=bg, border=bd)
            )
            bx += bw + 10

    def _draw_compact_win_banner(
        self,
        surface: pygame.Surface,
        ctrl_rect: pygame.Rect,
        engine: FreedoxEngine,
        callbacks: Dict[str, Callable],
    ) -> None:
        """Compact emerald victory bar in the bottom control bar when inspecting the solved maze."""
        draw_rounded_box(surface, ctrl_rect, (12, 62, 48), border=EMERALD_BRIGHT, radius=10, border_width=2)
        path_len = len(engine.final_path())
        txt = (
            f"SPIDER IS FREE!  •  Final Path: {path_len} cells  •  "
            f"Total Moves: {engine.moves_count}  •  Dead Ends Popped: {engine.popped_count}"
        )
        surf = self.fonts.get(14, bold=True).render(txt, True, TEXT_PRIMARY)
        surface.blit(surf, (ctrl_rect.left + 16, ctrl_rect.centery - surf.get_height() // 2))

        self.buttons.append(
            Button(
                rect=pygame.Rect(ctrl_rect.right - 140, ctrl_rect.top + 10, 128, ctrl_rect.height - 20),
                label="Show Summary",
                on_click=callbacks["toggle_victory_modal"],
                bg=(16, 110, 82),
                border=EMERALD_BRIGHT,
            )
        )

    @staticmethod
    def _wrap_text(
        text: str, font: pygame.font.Font, max_width: int, max_lines: int
    ) -> List[str]:
        words = text.split(" ")
        lines: List[str] = []
        current = ""
        for w in words:
            candidate = f"{current} {w}".strip()
            if font.size(candidate)[0] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = w
                if len(lines) == max_lines - 1:
                    break
        if current and len(lines) < max_lines:
            lines.append(current)
        if len(lines) == max_lines and len(" ".join(lines)) < len(text):
            last = lines[-1]
            while font.size(last + " ...")[0] > max_width and len(last) > 5:
                last = last[:-1]
            lines[-1] = last + " ..."
        return lines

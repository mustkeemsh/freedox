"""Entry point and main Pygame loop for Freedox (Free the Spider)."""

from typing import Callable, Dict, Tuple
import pygame

from maze import Coord, generate_maze
from renderer import FreedoxRenderer, SpiderAnimator
from solver import FreedoxEngine, StepResult

SPEED_TIMINGS: Dict[int, tuple] = {
    1: (0.36, 0.18),
    2: (0.19, 0.10),
    4: (0.095, 0.05),
    8: (0.045, 0.028),
}


class FreedoxApp:
    """Top-level application managing Home and Game screens."""

    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("FREEDOX — Free the Spider (Stack DFS & Backtracking)")
        self.screen = pygame.display.set_mode((1260, 790), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.running = True

        self.screen_state = "HOME"  # "HOME" or "GAME"
        self.selected_size = 10
        self.mode = "AUTO"  # "AUTO" or "MANUAL"
        self.auto_running = True
        self.speed_mult = 1
        self.show_victory_modal = True

        self.maze = generate_maze(self.selected_size)
        self.engine = FreedoxEngine(self.maze)
        self.animator = SpiderAnimator(self.maze.start)
        self.renderer = FreedoxRenderer()
        self.step_accum = 0.0

    def _start_game(self, mode: str, new_maze: bool = True) -> None:
        if new_maze:
            self.maze = generate_maze(self.selected_size)
            self.engine = FreedoxEngine(self.maze)
        else:
            self.engine.reset()
        self.animator.reset(self.maze.start)
        self.renderer.stack_scroll_offset = 0
        self.mode = mode
        self.auto_running = mode == "AUTO"
        self.show_victory_modal = True
        self.step_accum = 0.0
        self.screen_state = "GAME"

    def _change_size(self, new_size: int) -> None:
        self.selected_size = new_size
        if self.screen_state == "GAME":
            self._start_game(self.mode, new_maze=True)

    def _reset_maze(self) -> None:
        self.engine.reset()
        self.animator.reset(self.maze.start)
        self.renderer.stack_scroll_offset = 0
        self.auto_running = self.mode == "AUTO"
        self.show_victory_modal = True
        self.step_accum = 0.0

    def _new_maze(self) -> None:
        self._start_game(self.mode, new_maze=True)

    def _go_home(self) -> None:
        self.screen_state = "HOME"
        self.auto_running = False

    def _toggle_play(self) -> None:
        if not self.engine.finished:
            self.auto_running = not self.auto_running

    def _set_speed(self, mult: int) -> None:
        self.speed_mult = mult

    def _toggle_mode(self) -> None:
        if self.mode == "AUTO":
            self.mode = "MANUAL"
            self.auto_running = False
        else:
            self.mode = "AUTO"
            self.auto_running = not self.engine.finished
            self.step_accum = 0.0

    def _toggle_victory_modal(self) -> None:
        self.show_victory_modal = not self.show_victory_modal

    def _apply_step_result(self, result: StepResult) -> None:
        _, anim_dur = SPEED_TIMINGS.get(self.speed_mult, (0.36, 0.18))
        if self.mode == "MANUAL":
            anim_dur = 0.12
        self.animator.trigger_move(result, anim_dur)
        if result.action in ("PUSH", "POP", "WON"):
            self.renderer.stack_scroll_offset = 0
        if result.action == "WON":
            self.auto_running = False
            self.show_victory_modal = True

    def _step_once(self) -> None:
        if self.engine.finished or self.animator.is_moving():
            return
        res = self.engine.step_dfs()
        self._apply_step_result(res)

    def _manual_pop(self) -> None:
        if self.engine.finished or self.animator.is_moving():
            return
        res = self.engine.manual_pop()
        self._apply_step_result(res)

    def _manual_move_delta(self, dr: int, dc: int) -> None:
        if self.engine.finished or self.animator.is_moving():
            return
        r, c = self.engine.current_pos
        target: Coord = (r + dr, c + dc)
        if not self.maze.in_bounds(*target):
            self.engine.last_message = "Maze boundary wall!"
            self.animator.shake_timer = 0.20
            return
        res = self.engine.manual_move(target)
        self._apply_step_result(res)

    def _handle_maze_click(self, pos: tuple) -> None:
        if self.mode != "MANUAL" or self.engine.finished or self.animator.is_moving():
            return
        clicked = self.renderer.cell_at_pos(pos)
        if clicked is None:
            return
        cur_r, cur_c = self.engine.current_pos
        dr = clicked[0] - cur_r
        dc = clicked[1] - cur_c
        if abs(dr) + abs(dc) == 1:
            res = self.engine.manual_move(clicked)
            self._apply_step_result(res)

    def _callbacks(self) -> Dict[str, Callable]:
        return {
            "change_size": self._change_size,
            "home": self._go_home,
            "new_maze": self._new_maze,
            "reset": self._reset_maze,
            "toggle_play": self._toggle_play,
            "step_once": self._step_once,
            "set_speed": self._set_speed,
            "toggle_mode": self._toggle_mode,
            "manual_pop": self._manual_pop,
            "toggle_victory_modal": self._toggle_victory_modal,
        }

    def run(self) -> None:
        """Execute main 60 FPS event, update, and render loop."""
        while self.running:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.VIDEORESIZE:
                    w = max(920, event.w)
                    h = max(640, event.h)
                    self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if not self.renderer.handle_click(event.pos):
                        if self.screen_state == "GAME":
                            self._handle_maze_click(event.pos)
                elif event.type == pygame.MOUSEWHEEL and self.screen_state == "GAME":
                    if self.renderer.stack_box_rect.collidepoint(mouse_pos):
                        self.renderer.stack_scroll_offset = max(
                            0, self.renderer.stack_scroll_offset - event.y
                        )
                elif event.type == pygame.KEYDOWN:
                    self._handle_keydown(event.key)

            # Update animations & Auto DFS stepper
            if self.screen_state == "GAME":
                self.animator.update(dt)
                if (
                    self.mode == "AUTO"
                    and self.auto_running
                    and not self.engine.finished
                    and not self.animator.is_moving()
                ):
                    interval, _ = SPEED_TIMINGS.get(self.speed_mult, (0.36, 0.18))
                    self.step_accum += dt
                    if self.step_accum >= interval:
                        self.step_accum = 0.0
                        self._step_once()

            # Render
            if self.screen_state == "HOME":
                self.renderer.render_home(
                    self.screen,
                    selected_size=self.selected_size,
                    on_select_size=self._change_size,
                    on_start_auto=lambda: self._start_game("AUTO", new_maze=True),
                    on_start_manual=lambda: self._start_game("MANUAL", new_maze=True),
                    mouse_pos=mouse_pos,
                )
            else:
                self.renderer.render_game(
                    self.screen,
                    engine=self.engine,
                    animator=self.animator,
                    mode=self.mode,
                    auto_running=self.auto_running,
                    speed_mult=self.speed_mult,
                    show_victory_modal=self.show_victory_modal,
                    mouse_pos=mouse_pos,
                    callbacks=self._callbacks(),
                )

            pygame.display.flip()

        pygame.quit()

    def _handle_keydown(self, key: int) -> None:
        if self.screen_state == "HOME":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self._start_game("AUTO", new_maze=True)
            elif key == pygame.K_m:
                self._start_game("MANUAL", new_maze=True)
            elif key == pygame.K_ESCAPE:
                self.running = False
            return

        # GAME screen shortcuts
        if key == pygame.K_ESCAPE:
            self._go_home()
        elif key == pygame.K_r:
            self._reset_maze()
        elif key == pygame.K_n:
            self._new_maze()
        elif key == pygame.K_m:
            self._toggle_mode()
        elif self.mode == "AUTO":
            if key == pygame.K_SPACE:
                self._toggle_play()
            elif key in (pygame.K_RIGHT, pygame.K_s):
                self.auto_running = False
                self._step_once()
            elif key == pygame.K_1:
                self._set_speed(1)
            elif key == pygame.K_2:
                self._set_speed(2)
            elif key == pygame.K_3:
                self._set_speed(4)
            elif key == pygame.K_4:
                self._set_speed(8)
        else:  # MANUAL mode
            if key in (pygame.K_UP, pygame.K_w):
                self._manual_move_delta(-1, 0)
            elif key in (pygame.K_DOWN, pygame.K_s):
                self._manual_move_delta(1, 0)
            elif key in (pygame.K_LEFT, pygame.K_a):
                self._manual_move_delta(0, -1)
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self._manual_move_delta(0, 1)
            elif key in (pygame.K_BACKSPACE, pygame.K_z):
                self._manual_pop()


def main() -> None:
    app = FreedoxApp()
    app.run()


if __name__ == "__main__":
    main()

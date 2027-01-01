# narratrix_engine/main_gui.py
from __future__ import annotations

import argparse
from datetime import datetime
import json
import logging
import math
from pathlib import Path
import queue
import re
import sys
import threading
from typing import Any
import warnings

if __name__ == "__main__":
    from launch import ensure_venv_and_reexec

    ensure_venv_and_reexec(sys.argv[1:])
    if "--cli" in sys.argv[1:] or "--debug-cli" in sys.argv[1:]:
        from tools.cli_debug import main as cli_debug_main

        forwarded = [arg for arg in sys.argv[1:] if arg not in ("--cli", "--debug-cli")]
        raise SystemExit(cli_debug_main(forwarded))
    if "--web" in sys.argv[1:]:
        from tools.web_bridge import main as web_bridge_main

        forwarded = [arg for arg in sys.argv[1:] if arg not in ("--web", "--no-venv")]
        raise SystemExit(web_bridge_main(forwarded))

import pygame
import pygame.scrap

warnings.filterwarnings("ignore", category=UserWarning, module="pygame")

from engine.action_dispatcher import ActionDispatcher
from engine.game_state import GameState
from engine.handlers.system import SystemHandler
from engine.llm_bridge import LLMBridge
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.schema import AffordanceChip, GameSnapshot, InventoryTableData
from engine.story_loader import StoryLoader
from engine.strings import Texts
import engine.theme as theme
from engine.ui import (
    AssetLoader,
    RichTextRenderer,
    TextSegment,
    copy_to_clipboard,
    load_system_config,
)
from engine.ui.minimap import build_minimap_layout

logger = logging.getLogger(__name__)

SYS_CONFIG: dict[str, dict[str, Any]] = load_system_config()
INIT_WIDTH: int = int(SYS_CONFIG["system"].get("resolution_width", 1024))
INIT_HEIGHT: int = int(SYS_CONFIG["system"].get("resolution_height", 768))
PARSER_MODE: str = str(SYS_CONFIG["system"].get("parser_mode", "SPACY")).upper()


class GameGUI:
    def __init__(
        self,
        module_id: str | None = None,
        start_chapter: str | None = None,
        *,
        show_start_menu: bool = True,
        ui_mode: str | None = None,
    ) -> None:
        pygame.init()
        display_flags = pygame.RESIZABLE
        if SYS_CONFIG["system"].get("fullscreen", False):
            display_flags |= pygame.FULLSCREEN
        self.screen: pygame.Surface = pygame.display.set_mode(
            (INIT_WIDTH, INIT_HEIGHT), display_flags
        )
        pygame.display.set_caption(f"{SYS_CONFIG['game'].get('title', 'Narratrix')} v6.0")

        try:
            pygame.scrap.init()
        except pygame.error as exc:
            logger.warning("Clipboard konnte nicht initialisiert werden: %s", exc)

        self.clock: pygame.time.Clock = pygame.time.Clock()

        # Fonts & Renderer werden dynamisch durch das Theme geladen
        self.font_log: pygame.font.Font
        self.font_header: pygame.font.Font
        self.font_big: pygame.font.Font
        self.font_med: pygame.font.Font
        self.font_sensor: pygame.font.Font
        self.font_badge: pygame.font.Font
        self.renderer: RichTextRenderer
        self.line_height: int = 22
        self._reload_theme_fonts_and_renderer()

        self.assets: AssetLoader = AssetLoader()
        self._session_id: int = 0
        self._ollama_probe_id: int = 0
        self.result_queue: queue.Queue[tuple[int, str]] = queue.Queue()

        # Zwischenablage & Auswahl
        self.selection_start_idx: int | None = None
        self.selection_end_idx: int | None = None
        self.is_selecting: bool = False
        self.copy_btn_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.rendered_line_rects: list[tuple[int, pygame.Rect, str]] = []
        self.all_render_rows: list[list[TextSegment]] = []
        self._log_pane_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._log_wrap_cache: tuple[int, int, str, list[list[TextSegment]]] | None = None
        self._scaled_img_cache: dict[tuple[int, int, int], pygame.Surface] = {}
        self.toast_msg: str | None = None
        self.toast_timer: int = 0

        # Mini-Map & Eingabebox-State
        self.minimap_level: int = 0
        self._last_minimap_player_key: tuple[str, int] | None = None
        self._last_minimap_levels: list[int] = [0]
        self.minimap_minus_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.minimap_plus_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._minimap_node_rects: dict[str, pygame.Rect] = {}
        self.show_quest_hud: bool = bool(SYS_CONFIG["system"].get("show_quest_hud", False))
        self.show_affordances: bool = bool(SYS_CONFIG["system"].get("show_affordances", True))
        self._affordance_chip_rects: list[tuple[pygame.Rect, AffordanceChip]] = []
        self._affordances_pane_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.default_ui_mode: str = str(SYS_CONFIG["system"].get("ui_mode", "classic")).lower()
        self.ui_mode_override: str | None = ui_mode.lower() if ui_mode else None
        self.input_scroll_line: int = 0
        self._last_input_height: int = theme.INPUT_HEIGHT
        self._last_input_rect: pygame.Rect | None = None

        # Startmenü & Modus-Auswahl
        self.menu_state: str | None = "main" if show_start_menu else None
        self.menu_selected_idx: int = 0
        self.menu_item_rects: list[tuple[str, pygame.Rect]] = []
        self.menu_error: str | None = None
        self.llm_enabled_override: bool | None = None
        self.llm_model_override: str | None = None
        self.ollama_check_queue: queue.Queue[tuple[int, bool, list[str]]] = queue.Queue()
        self.ollama_active: bool = False
        self.ollama_models: list[str] = []
        self.selected_model_idx: int = 0
        self.save_list: list[dict[str, Any]] = []
        self.selected_save_idx: int = 0
        self.cursor_blink: int = 0

        configured_target = (
            start_chapter
            or module_id
            or SYS_CONFIG["game"].get("start_chapter")
            or StoryLoader.get_default_module_id(SYS_CONFIG["game"].get("default_module"))
        )
        self.initial_chapter: str = StoryLoader.resolve_start_chapter(str(configured_target))
        self.current_chapter: str = self.initial_chapter
        self.show_all_logs_in_main: bool = False

        if show_start_menu:
            mod_cfg = StoryLoader.get_module(str(configured_target))
            if mod_cfg and mod_cfg.get("theme"):
                theme.set_active_theme(mod_cfg["theme"])
                self._reload_theme_fonts_and_renderer()
        else:
            logger.info("Starte mit Kapitel: %s", self.current_chapter)
            self.load_game_chapter(self.current_chapter)

    def _reload_theme_fonts_and_renderer(self) -> None:
        try:
            self.font_log = pygame.font.SysFont("Consolas", theme.FONT_SIZE_LOG)
            self.font_header = pygame.font.SysFont("Verdana", theme.FONT_SIZE_HEADER, bold=True)
            self.font_big = pygame.font.SysFont("Verdana", theme.FONT_SIZE_GAME_OVER, bold=True)
            self.font_med = pygame.font.SysFont("Arial", 22)
            self.font_sensor = pygame.font.SysFont("Consolas", 14)
            self.font_badge = pygame.font.SysFont("Arial", 12, bold=True)
        except (pygame.error, OSError):
            self.font_log = pygame.font.SysFont("Arial", theme.FONT_SIZE_LOG)
            self.font_header = pygame.font.SysFont("Arial", theme.FONT_SIZE_HEADER)
            self.font_big = pygame.font.SysFont("Arial", theme.FONT_SIZE_GAME_OVER)
            self.font_med = pygame.font.SysFont("Arial", 22)
            self.font_sensor = pygame.font.SysFont("Arial", 12)
            self.font_badge = pygame.font.SysFont("Arial", 12)

        self.renderer = RichTextRenderer(self.font_log, theme.COLOR_TEXT)
        self.line_height = theme.FONT_SIZE_LOG + 4

    def load_game_chapter(
        self,
        chapter_path: str,
        transfer_state: dict[str, Any] | None = None,
        *,
        run_initial_look: bool = True,
    ) -> None:
        new_config = StoryLoader.load_chapter(chapter_path)

        if not new_config:
            logger.critical("Konnte Kapitel '%s' nicht laden!", chapter_path)
            sys.exit(1)

        self._session_id += 1
        self._scaled_img_cache.clear()
        self._log_wrap_cache = None
        try:
            while not self.result_queue.empty():
                self.result_queue.get_nowait()
        except queue.Empty:
            pass

        # 1. Theme- und Asset-Verzeichnis deklarativ aus Kapitel-/Modul-Config übernehmen
        theme_spec = new_config.get("theme") or "default"
        theme.set_active_theme(theme_spec)
        self._reload_theme_fonts_and_renderer()
        self.assets.set_base_dir(new_config.get("asset_dir"))

        use_llm = (
            self.llm_enabled_override
            if self.llm_enabled_override is not None
            else bool(SYS_CONFIG["system"].get("llm_enabled", False))
        )
        new_config["use_llm_dialogue"] = use_llm
        new_config["language"] = str(SYS_CONFIG["game"].get("language", "de"))
        new_config["show_knowledge_notifications"] = bool(
            SYS_CONFIG["system"].get(
                "show_knowledge_notifications",
                SYS_CONFIG["game"].get("show_knowledge_notifications", False),
            )
        )
        if not new_config.get("ui_mode"):
            new_config["ui_mode"] = self.default_ui_mode
        new_config["llm_url"] = SYS_CONFIG["system"].get("llm_url")
        new_config["llm_model"] = (
            self.llm_model_override
            if self.llm_model_override
            else SYS_CONFIG["system"].get("llm_model")
        )
        new_config["llm_api_key"] = SYS_CONFIG["system"].get("llm_api_key")
        new_config["llm_fallback_url"] = SYS_CONFIG["system"].get("llm_fallback_url")
        new_config["llm_fallback_model"] = SYS_CONFIG["system"].get("llm_fallback_model")
        new_config["llm_fallback_api_key"] = SYS_CONFIG["system"].get("llm_fallback_api_key")
        new_config["llm_providers"] = SYS_CONFIG["system"].get("llm_providers")
        self.game: GameState = GameState(new_config, transfer_state=transfer_state)
        self.current_chapter = chapter_path

        self.user_text: str = ""
        self.cursor_pos: int = 0
        self.cursor_blink: int = 0
        self.is_processing: bool = False
        self.history: list[str] = []
        self.history_index: int = 0
        self.scroll_offset: float = 0
        self.selection_start_idx = None
        self.selection_end_idx = None
        self.is_selecting = False

        self.parser: RuleBasedParser | SpacyParser
        if PARSER_MODE == "SPACY":
            spacy_parser = SpacyParser(self.game)
            self.parser = (
                spacy_parser if spacy_parser.available else RuleBasedParser(self.game)
            )
        else:
            self.parser = RuleBasedParser(self.game)

        if run_initial_look:
            self.submit_command("look", echo=False)

    def restart_game(self) -> None:
        self.current_chapter = self.initial_chapter
        self.load_game_chapter(self.current_chapter)

    def run(self) -> None:
        while True:
            self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(30)

    def copy_selection_or_log(self) -> None:
        """Kopiert die aktuelle Textauswahl oder den gesamten lesbaren Story-Verlauf in die Zwischenablage."""
        text_to_copy = ""
        if (
            self.selection_start_idx is not None
            and self.selection_end_idx is not None
            and self.all_render_rows
        ):
            min_idx = max(0, min(self.selection_start_idx, self.selection_end_idx))
            max_idx = min(len(self.all_render_rows) - 1, max(self.selection_start_idx, self.selection_end_idx))
            lines: list[str] = []
            for row in self.all_render_rows[min_idx : max_idx + 1]:
                raw_line = "".join(seg.get("raw", seg.get("text", "")) for seg in row).strip()
                if raw_line:
                    lines.append(raw_line)
            text_to_copy = "\n".join(lines)

        if not text_to_copy:
            clean_lines: list[str] = []
            for entry in self.game.get_logs():
                entry_type = entry.get("type", "")
                text = re.sub(
                    r"</?(?:alert|alarm|success|accent|info|cmd|user|char|story|yellow|red|blue|header)>",
                    "",
                    str(entry.get("text", "")),
                    flags=re.IGNORECASE,
                )
                if entry_type == "user":
                    clean_lines.append(text if text.startswith("> ") else f"> {text}")
                elif entry_type in ("story", "info", "location", "success", "event", "alarm", "character", "error"):
                    clean_lines.append(text)
            text_to_copy = "\n".join(clean_lines)

        if text_to_copy:
            success = copy_to_clipboard(text_to_copy)
            if success:
                self.toast_msg = "✓ In Zwischenablage kopiert"
            else:
                self.toast_msg = "X Kopieren fehlgeschlagen"
            self.toast_timer = 75

    def _get_row_index_at_y(self, my: int, mx: int | None = None) -> int | None:
        if not self.rendered_line_rects:
            return None
        if mx is not None and self._log_pane_rect.width > 0 and not (
            self._log_pane_rect.left <= mx <= self._log_pane_rect.right
        ):
            return None
        if self._log_pane_rect.height > 0 and not (
            self._log_pane_rect.top <= my <= self._log_pane_rect.bottom
        ):
            return None
        for row_idx, r_rect, _ in self.rendered_line_rects:
            if r_rect.collidepoint(r_rect.centerx, my):
                return row_idx
        return None

    def handle_events(self) -> None:
        try:
            while not self.result_queue.empty():
                msg_session, msg_tag = self.result_queue.get_nowait()
                if msg_tag == "DONE" and msg_session == self._session_id:
                    self.is_processing = False
        except queue.Empty:
            pass

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.VIDEORESIZE:
                self.screen = pygame.display.set_mode(
                    (max(640, event.w), max(480, event.h)), pygame.RESIZABLE
                )

            if self.menu_state is not None:
                self.handle_menu_event(event)
                continue

            if self.game.get_snapshot()["game_over"]:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_SPACE, pygame.K_r):
                        self.restart_game()
                    elif event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                continue

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    if self.minimap_minus_rect.collidepoint(event.pos):
                        self.step_minimap_level(-1)
                        continue
                    if self.minimap_plus_rect.collidepoint(event.pos):
                        self.step_minimap_level(1)
                        continue

                    # Klick auf Kopieren-Button
                    if self.copy_btn_rect.collidepoint(event.pos):
                        self.copy_selection_or_log()
                        continue

                    # Klick auf Parser-Affordanz-Chip (Linksklick -> Befehl ausführen)
                    clicked_chip = next(
                        (
                            chip
                            for c_rect, chip in getattr(self, "_affordance_chip_rects", [])
                            if c_rect.collidepoint(event.pos)
                        ),
                        None,
                    )
                    if clicked_chip is not None:
                        self._trigger_affordance_chip(clicked_chip, insert_only=False)
                        continue

                    # Klick in den Log-Bereich zur Textauswahl
                    clicked_idx = self._get_row_index_at_y(event.pos[1], event.pos[0])
                    if clicked_idx is not None:
                        self.selection_start_idx = clicked_idx
                        self.selection_end_idx = clicked_idx
                        self.is_selecting = True
                    else:
                        self.selection_start_idx = None
                        self.selection_end_idx = None

                elif event.button == 3:
                    # Rechtsklick auf Parser-Affordanz-Chip -> Text in Eingabefeld einfügen
                    clicked_chip = next(
                        (
                            chip
                            for c_rect, chip in getattr(self, "_affordance_chip_rects", [])
                            if c_rect.collidepoint(event.pos)
                        ),
                        None,
                    )
                    if clicked_chip is not None:
                        self._trigger_affordance_chip(clicked_chip, insert_only=True)
                        continue

                elif event.button == 4:
                    self.scroll_offset += theme.SCROLL_SPEED_MOUSE
                elif event.button == 5:
                    self.scroll_offset = max(
                        0.0, self.scroll_offset - theme.SCROLL_SPEED_MOUSE
                    )

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    self.is_selecting = False

            elif event.type == pygame.MOUSEMOTION:
                if self.is_selecting:
                    hover_idx = self._get_row_index_at_y(event.pos[1])
                    if hover_idx is not None:
                        self.selection_end_idx = hover_idx

            elif event.type == pygame.KEYDOWN:
                if self.is_processing:
                    continue

                if event.key == pygame.K_PAGEUP:
                    self.scroll_offset += theme.SCROLL_SPEED_KEY
                elif event.key == pygame.K_PAGEDOWN:
                    self.scroll_offset = max(
                        0.0, self.scroll_offset - theme.SCROLL_SPEED_KEY
                    )
                elif event.key == pygame.K_c and (
                    pygame.key.get_mods() & pygame.KMOD_CTRL
                ):
                    self.copy_selection_or_log()
                    continue
                elif event.key == pygame.K_F1:
                    self.show_all_logs_in_main = not self.show_all_logs_in_main
                    logger.debug("Show all logs = %s", self.show_all_logs_in_main)
                elif event.key == pygame.K_F2:
                    cur_mode = self.get_active_ui_mode(self.game.get_snapshot())
                    next_mode = "classic" if cur_mode == "cinematic" else "cinematic"
                    self.ui_mode_override = next_mode
                    self.toast_msg = (
                        "UI-Modus: Cinematic" if next_mode == "cinematic" else "UI-Modus: Classic"
                    )
                    self.toast_timer = 90
                elif event.key == pygame.K_F3:
                    self.show_affordances = not getattr(self, "show_affordances", True)
                    self.toast_msg = (
                        "Affordanzen: AN" if self.show_affordances else "Affordanzen: AUS"
                    )
                    self.toast_timer = 90
                elif event.key == pygame.K_LEFT:
                    self.cursor_pos = max(0, self.cursor_pos - 1)
                    self.cursor_blink = 0
                elif event.key == pygame.K_RIGHT:
                    self.cursor_pos = min(len(self.user_text), self.cursor_pos + 1)
                    self.cursor_blink = 0
                elif event.key == pygame.K_HOME:
                    self.cursor_pos = 0
                elif event.key == pygame.K_END:
                    self.cursor_pos = len(self.user_text)
                elif event.key == pygame.K_RETURN:
                    if self.user_text.strip():
                        cmd = self.user_text
                        self.history.append(cmd)
                        self.history_index = len(self.history)
                        self.user_text = ""
                        self.cursor_pos = 0
                        self.scroll_offset = 0
                        self.selection_start_idx = None
                        self.selection_end_idx = None
                        self.submit_command(cmd)
                elif event.key == pygame.K_UP:
                    if self.history:
                        self.history_index = max(0, self.history_index - 1)
                        self.user_text = self.history[self.history_index]
                        self.cursor_pos = len(self.user_text)
                elif event.key == pygame.K_DOWN:
                    if self.history:
                        self.history_index = min(
                            len(self.history), self.history_index + 1
                        )
                        self.user_text = (
                            self.history[self.history_index]
                            if self.history_index < len(self.history)
                            else ""
                        )
                        self.cursor_pos = len(self.user_text)
                elif event.key == pygame.K_BACKSPACE:
                    if self.cursor_pos > 0:
                        self.user_text = (
                            self.user_text[: self.cursor_pos - 1]
                            + self.user_text[self.cursor_pos :]
                        )
                        self.cursor_pos -= 1
                elif event.key == pygame.K_DELETE:
                    if self.cursor_pos < len(self.user_text):
                        self.user_text = (
                            self.user_text[: self.cursor_pos]
                            + self.user_text[self.cursor_pos + 1 :]
                        )
                elif (
                    len(self.user_text) < 1000
                    and event.unicode
                    and event.key != pygame.K_TAB
                ):
                    self.user_text = (
                        self.user_text[: self.cursor_pos]
                        + event.unicode
                        + self.user_text[self.cursor_pos :]
                    )
                    self.cursor_pos += 1

    def submit_command(self, text: str, echo: bool = True) -> None:
        if self.is_processing:
            return
        self.is_processing = True
        game = self.game
        parser = self.parser
        session_id = self._session_id
        if echo:
            game.log("user", f"> {text}")

        def worker() -> None:
            try:
                with game.lock:
                    in_dialogue = game.dialogue_active
                    in_disambiguation = bool(game.disambiguation)
                if in_dialogue:
                    ActionDispatcher.dialogue_step(game, text)
                elif in_disambiguation:
                    ActionDispatcher.dispatch(game, "disambiguate", [text])
                else:
                    parser.parse(text)
            except Exception as exc:
                logger.exception("Worker Thread Exception: %s", exc)
                game.log("error", f"Systemfehler: {exc}")
            finally:
                self.result_queue.put((session_id, "DONE"))

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

    def update(self) -> None:
        self.cursor_blink += 1
        if self.toast_timer > 0:
            self.toast_timer -= 1
            if self.toast_timer <= 0:
                self.toast_msg = None

        if self.menu_state is not None:
            try:
                while not self.ollama_check_queue.empty():
                    probe_id, active, models = self.ollama_check_queue.get_nowait()
                    if (
                        probe_id == self._ollama_probe_id
                        and self.menu_state == "ai_checking"
                    ):
                        self._apply_ollama_check_result(active, models)
            except queue.Empty:
                pass
            return

        with self.game.lock:
            pending_chapter = self.game.pending_chapter_load if not self.is_processing else None
        if pending_chapter:
            target_chapter = pending_chapter
            logger.info("Wechsle zu Kapitel: %s", target_chapter)
            transfer_state = self.game.export_transfer_state()
            self.load_game_chapter(target_chapter, transfer_state)

    def get_active_ui_mode(self, snap: GameSnapshot) -> str:
        """Ermittelt den aktiven UI-Modus ('classic' oder 'cinematic')."""
        candidate = self.ui_mode_override or str(snap.get("ui_mode") or "") or self.default_ui_mode
        return "cinematic" if str(candidate).lower() == "cinematic" else "classic"

    def _trigger_affordance_chip(
        self, chip: AffordanceChip, *, insert_only: bool = False
    ) -> None:
        """Führt den Parser-Befehl eines Chips aus oder fügt ihn ins Eingabefeld ein."""
        if getattr(self, "is_processing", False):
            return
        if insert_only:
            snippet = str(chip.get("insert_text") or chip.get("command") or "").strip()
            if not snippet:
                return
            cur_text = getattr(self, "user_text", "")
            pos = max(0, min(len(cur_text), getattr(self, "cursor_pos", len(cur_text))))
            before = cur_text[:pos]
            after = cur_text[pos:]
            prefix = " " if before and not before.endswith(" ") else ""
            suffix = " " if (not after or not after.startswith(" ")) else ""
            inserted = f"{prefix}{snippet}{suffix}"
            new_text = f"{before}{inserted}{after}"
            if len(new_text) < 1000:
                self.user_text = new_text
                self.cursor_pos = pos + len(inserted)
                self.cursor_blink = 0
            return

        cmd = str(chip.get("command", "")).strip()
        if not cmd:
            return
        if hasattr(self, "history"):
            self.history.append(cmd)
            self.history_index = len(self.history)
        self.scroll_offset = 0
        self.selection_start_idx = None
        self.selection_end_idx = None
        self.submit_command(cmd)

    def _layout_affordance_chips(
        self, snapshot: GameSnapshot, width: int
    ) -> tuple[list[tuple[pygame.Rect, AffordanceChip]], int]:
        """Berechnet relative Chip-Rechtecke (max. 2 Zeilen) und Gesamthöhe der Leiste."""
        if not getattr(self, "show_affordances", True):
            return [], 0
        aff = snapshot.get("affordances")
        if not isinstance(aff, dict) or not aff.get("enabled", True):
            return [], 0
        chips = aff.get("chips", [])
        if not chips:
            return [], 0

        chip_font = (
            getattr(self, "font_badge", None)
            or getattr(self, "font_sensor", None)
            or self.font_log
        )
        pad_x = theme.PADDING
        pad_y = 6
        chip_gap_x = 6
        chip_gap_y = 5
        chip_pad_x = 9
        chip_h = max(22, chip_font.get_linesize() + 6)
        max_rows = 2
        avail_w = max(80, width - 2 * pad_x)
        max_chip_w = min(220, avail_w)

        placed: list[tuple[pygame.Rect, AffordanceChip]] = []
        row_idx = 0
        cur_x = pad_x
        cur_y = pad_y
        right_limit = pad_x + avail_w

        for chip in chips:
            raw_label = str(chip.get("label", ""))
            if not raw_label:
                continue
            clipped = self._truncate_to_width(
                chip_font, raw_label, max(24, max_chip_w - 2 * chip_pad_x)
            )
            chip_w = min(max_chip_w, chip_font.size(clipped)[0] + 2 * chip_pad_x)

            if cur_x > pad_x and cur_x + chip_w > right_limit:
                row_idx += 1
                if row_idx >= max_rows:
                    break
                cur_x = pad_x
                cur_y += chip_h + chip_gap_y

            placed.append((pygame.Rect(cur_x, cur_y, chip_w, chip_h), chip))
            cur_x += chip_w + chip_gap_x

        if not placed:
            return [], 0
        rows_used = row_idx + 1
        total_h = pad_y * 2 + rows_used * chip_h + max(0, rows_used - 1) * chip_gap_y
        return placed, total_h

    def draw_affordances_area(self, rect: pygame.Rect, snap: GameSnapshot) -> None:
        """Zeichnet anklickbare Parser-Chips direkt oberhalb des Eingabefelds."""
        self._affordances_pane_rect = rect
        chip_rects: list[tuple[pygame.Rect, AffordanceChip]] = []
        placed, _ = self._layout_affordance_chips(snap, rect.width)

        pygame.draw.rect(self.screen, theme.COLOR_PANEL_BG, rect)
        pygame.draw.line(
            self.screen, theme.COLOR_UI_BORDER, (rect.left, rect.top), (rect.right, rect.top), 1
        )
        if not placed:
            self._affordance_chip_rects = []
            return

        chip_font = (
            getattr(self, "font_badge", None)
            or getattr(self, "font_sensor", None)
            or self.font_log
        )
        chip_pad_x = 9
        mouse_pos = pygame.mouse.get_pos()
        kind_borders: dict[str, theme.ColorTuple] = {
            "exit": theme.COLOR_ACCENT,
            "npc": theme.COLOR_DIALOGUE_BORDER,
            "dialogue": theme.COLOR_DIALOGUE_BORDER,
            "portal": (230, 190, 110),
            "object": theme.COLOR_UI_BORDER,
            "action": theme.COLOR_TEXT_DIM,
        }

        prev_clip = self.screen.get_clip()
        self.screen.set_clip(rect)
        try:
            for rel_rect, chip in placed:
                abs_rect = pygame.Rect(
                    rect.x + rel_rect.x,
                    rect.y + rel_rect.y,
                    rel_rect.width,
                    rel_rect.height,
                )
                hovered = abs_rect.collidepoint(mouse_pos)
                kind = str(chip.get("kind", "object"))
                base_border = kind_borders.get(kind, theme.COLOR_UI_BORDER)
                border_col = theme.COLOR_ACCENT if hovered else base_border
                fill_col = (36, 46, 62) if hovered else (22, 28, 38)
                text_col = (255, 255, 255) if hovered else (
                    theme.COLOR_ACCENT if kind == "exit" else theme.COLOR_TEXT
                )

                pygame.draw.rect(self.screen, fill_col, abs_rect, border_radius=5)
                pygame.draw.rect(self.screen, border_col, abs_rect, 1, border_radius=5)

                disp_lbl = self._truncate_to_width(
                    chip_font,
                    str(chip.get("label", "")),
                    max(16, abs_rect.width - 2 * chip_pad_x),
                )
                lbl_surf = chip_font.render(disp_lbl, True, text_col)
                text_y = abs_rect.y + max(0, (abs_rect.height - lbl_surf.get_height()) // 2)
                self.screen.blit(lbl_surf, (abs_rect.x + chip_pad_x, text_y))
                chip_rects.append((abs_rect, chip))
        finally:
            self.screen.set_clip(prev_clip)

        self._affordance_chip_rects = chip_rects

    def compute_layout_rects(
        self, w: int, h: int, snapshot: GameSnapshot, has_image: bool
    ) -> dict[str, pygame.Rect | None]:
        """Berechnet die Panel-Rechtecke für Classic- oder Cinematic-Modus."""
        ui_mode = self.get_active_ui_mode(snapshot)
        show_minimap = bool(snapshot.get("minimap_enabled", False))
        if ui_mode == "cinematic":
            split_x = w // 2
            header_h = max(140, int(h * 0.19))
            _, _, _, input_height, _ = self._compute_input_layout(split_x)
            _, aff_h = self._layout_affordance_chips(snapshot, split_x)
            max_aff = max(0, h - header_h - input_height - 100)
            aff_h = min(aff_h, max_aff) if max_aff >= 34 else 0
            log_height = max(100, h - header_h - input_height - aff_h)
            rect_aff = (
                pygame.Rect(0, h - input_height - aff_h, split_x, aff_h)
                if aff_h > 0
                else None
            )
            return {
                "scene": pygame.Rect(0, 0, split_x, header_h),
                "log": pygame.Rect(0, header_h, split_x, log_height),
                "affordances": rect_aff,
                "input": pygame.Rect(0, h - input_height, split_x, input_height),
                "media": pygame.Rect(split_x, 0, w - split_x, h),
            }

        if has_image or show_minimap:
            scene_height = max(170, int(h * theme.SCENE_HEIGHT_RATIO))
        else:
            scene_height = max(108, int(h * 0.15))

        _, _, _, input_height, _ = self._compute_input_layout(w)
        _, aff_h = self._layout_affordance_chips(snapshot, w)
        max_aff = max(0, h - scene_height - input_height - 100)
        aff_h = min(aff_h, max_aff) if max_aff >= 34 else 0
        log_height = max(100, h - scene_height - input_height - aff_h)
        rect_aff = (
            pygame.Rect(0, h - input_height - aff_h, w, aff_h)
            if aff_h > 0
            else None
        )
        return {
            "scene": pygame.Rect(0, 0, w, scene_height),
            "log": pygame.Rect(0, scene_height, w, log_height),
            "affordances": rect_aff,
            "input": pygame.Rect(0, h - input_height, w, input_height),
            "media": None,
        }

    def draw(self) -> None:
        self.screen.fill(theme.COLOR_BG)
        w, h = self.screen.get_size()

        if self.menu_state is not None:
            self.draw_start_menu(w, h)
            pygame.display.flip()
            return

        snapshot = self.game.get_snapshot()

        if snapshot["game_over"]:
            self.draw_game_over(w, h, snapshot)
            pygame.display.flip()
            return

        # Adaptives Layout: Wenn ein Bild vorhanden ist, etwas mehr Raum, sonst schlanker Header
        room_surf, _ = self._resolve_room_surface(snapshot)
        has_room_img = room_surf is not None
        has_dialogue_img = bool(
            snapshot.get("dialogue_active")
            and snapshot.get("dialogue_img")
            and snapshot["dialogue_img"] != "???"
            and self.assets.get_image(snapshot["dialogue_img"])
        )
        has_image = has_room_img or has_dialogue_img
        rects = self.compute_layout_rects(w, h, snapshot, has_image)
        rect_scene = rects["scene"]
        rect_log = rects["log"]
        rect_aff = rects.get("affordances")
        rect_input = rects["input"]
        rect_media = rects["media"]
        assert rect_scene is not None and rect_log is not None and rect_input is not None
        self._last_input_height = rect_input.height
        self._last_input_rect = rect_input

        border_col = (
            theme.COLOR_DIALOGUE_BORDER
            if snapshot["dialogue_active"]
            else theme.COLOR_UI_BORDER
        )

        if rect_media is not None:
            self.draw_scene_area(rect_scene, snapshot, False, render_media=False)
            self.draw_log_area(rect_log, snapshot)
            if rect_aff is not None:
                self.draw_affordances_area(rect_aff, snapshot)
            else:
                self._affordance_chip_rects = []
                self._affordances_pane_rect = pygame.Rect(0, 0, 0, 0)
            self.draw_input_area(rect_input, snapshot)
            self.draw_cinematic_media_area(rect_media, snapshot, has_image)
            split_x = rect_media.x
            pygame.draw.line(
                self.screen, border_col, (0, rect_scene.bottom), (split_x, rect_scene.bottom), 2
            )
            pygame.draw.line(
                self.screen, border_col, (0, rect_input.top), (split_x, rect_input.top), 2
            )
            pygame.draw.line(self.screen, border_col, (split_x, 0), (split_x, h), 2)
        else:
            self.draw_scene_area(rect_scene, snapshot, has_image)
            self.draw_log_area(rect_log, snapshot)
            if rect_aff is not None:
                self.draw_affordances_area(rect_aff, snapshot)
            else:
                self._affordance_chip_rects = []
                self._affordances_pane_rect = pygame.Rect(0, 0, 0, 0)
            self.draw_input_area(rect_input, snapshot)
            pygame.draw.line(
                self.screen, border_col, (0, rect_scene.bottom), (w, rect_scene.bottom), 2
            )
            pygame.draw.line(
                self.screen, border_col, (0, rect_input.top), (w, rect_input.top), 2
            )

        if self.is_processing:
            self.draw_loading_spinner(w, h, snapshot)

        # Toast-Overlay (Kopier-Bestätigung)
        if self.toast_msg and self.toast_timer > 0:
            self.draw_toast(w, h)

        pygame.display.flip()

    def draw_toast(self, w: int, h: int) -> None:
        if not self.toast_msg:
            return
        toast_surf = self.font_med.render(self.toast_msg, True, (255, 255, 255))
        tw, th = toast_surf.get_size()
        pad = 12
        input_h = getattr(self, "_last_input_height", theme.INPUT_HEIGHT)
        toast_rect = pygame.Rect(w - tw - pad * 2 - 20, h - input_h - th - pad * 2 - 15, tw + pad * 2, th + pad * 2)
        bg_surf = pygame.Surface((toast_rect.width, toast_rect.height), pygame.SRCALPHA)
        bg_surf.fill((20, 30, 45, 230))
        self.screen.blit(bg_surf, toast_rect.topleft)
        pygame.draw.rect(self.screen, theme.COLOR_ACCENT, toast_rect, 2, border_radius=6)
        self.screen.blit(toast_surf, (toast_rect.x + pad, toast_rect.y + pad))

    def draw_game_over(self, w: int, h: int, snap: GameSnapshot) -> None:
        pulse = abs(math.sin(self.cursor_blink * 0.05)) * 50
        base_r, base_g, base_b = theme.COLOR_GAME_OVER_BG
        bg_col = (min(255, base_r + int(pulse)), base_g, base_b)
        self.screen.fill(bg_col)

        text_go = self.font_big.render("GAME OVER", True, theme.COLOR_GAME_OVER_TEXT)
        go_rect = text_go.get_rect(center=(w // 2, h // 3))
        self.screen.blit(text_go, go_rect)

        last_logs = [entry["text"] for entry in snap["logs"] if entry["type"] == "alarm"]
        death_msg = last_logs[-1] if last_logs else "Signal verloren."

        text_death = self.font_med.render(death_msg, True, (255, 200, 200))
        death_rect = text_death.get_rect(center=(w // 2, h // 2))
        self.screen.blit(text_death, death_rect)

        if (self.cursor_blink // 20) % 2 == 0:
            text_restart = self.font_med.render(
                "Drücke [LEERTASTE] für Neustart", True, theme.COLOR_GAME_OVER_TEXT
            )
            res_rect = text_restart.get_rect(center=(w // 2, h // 2 + 100))
            self.screen.blit(text_restart, res_rect)

    def _blit_portrait_in_rect(
        self,
        portrait: pygame.Surface,
        bounds: pygame.Rect,
        *,
        height_ratio: float,
        center_x: int,
        max_w_limit: int | None = None,
    ) -> None:
        """Zeichnet ein transparentes Charakter-Portrait unten-bündig vor dem Hintergrund."""
        p_w, p_h = portrait.get_size()
        aspect = p_w / max(1, p_h)
        target_h = max(1, int(bounds.height * height_ratio))
        target_w = max(1, int(target_h * aspect))
        allowed_w = max_w_limit if max_w_limit is not None else max(1, bounds.width - 8)
        if target_w > allowed_w:
            target_w = allowed_w
            target_h = max(1, int(target_w / aspect))
        scaled = pygame.transform.scale(portrait, (target_w, target_h))
        draw_x = max(bounds.left, min(bounds.right - target_w, center_x - target_w // 2))
        draw_y = bounds.bottom - target_h
        self.screen.blit(scaled, (draw_x, draw_y))

    def step_minimap_level(
        self, delta: int, available_levels: list[int] | None = None
    ) -> int:
        """Schaltet die angezeigte Minimap-Ebene hoch (+) oder runter (-)."""
        levels = sorted(set(available_levels or getattr(self, "_last_minimap_levels", [0])))
        cur = getattr(self, "minimap_level", 0)
        if len(levels) > 1:
            if cur in levels:
                idx = levels.index(cur)
                next_idx = max(0, min(len(levels) - 1, idx + (1 if delta > 0 else -1)))
                self.minimap_level = levels[next_idx]
            else:
                self.minimap_level = min(levels, key=lambda lv: abs(lv - cur))
        else:
            self.minimap_level = max(-5, min(5, cur + (1 if delta > 0 else -1)))
        return self.minimap_level

    def _draw_minimap(self, rect: pygame.Rect, snap: GameSnapshot) -> None:
        """Zeichnet die aufgedeckte Mini-Map inkl. +/- Ebenen-Buttons."""
        pygame.draw.rect(self.screen, (14, 18, 26), rect, border_radius=4)
        pygame.draw.rect(self.screen, theme.COLOR_UI_BORDER, rect, 1, border_radius=4)

        layout = build_minimap_layout(snap.get("minimap_data", {}))
        levels: list[int] = layout.get("available_levels", [0])
        self._last_minimap_levels = levels
        player_key = (str(snap.get("location", "")), int(snap.get("elevation", 0)))
        if getattr(self, "_last_minimap_player_key", None) != player_key:
            self._last_minimap_player_key = player_key
            self.minimap_level = int(layout.get("player_level", 0))

        cur_level = getattr(self, "minimap_level", 0)
        header_h = 24
        btn_w, btn_h = 20, 18
        plus_rect = pygame.Rect(rect.right - btn_w - 5, rect.y + 3, btn_w, btn_h)
        minus_rect = pygame.Rect(plus_rect.left - btn_w - 4, rect.y + 3, btn_w, btn_h)
        self.minimap_minus_rect = minus_rect
        self.minimap_plus_rect = plus_rect

        lbl_surf = self.font_sensor.render(f"KARTE E{cur_level}", True, theme.COLOR_ACCENT)
        self.screen.blit(lbl_surf, (rect.x + 8, rect.y + 4))

        for btn_rect, symbol in ((minus_rect, "-"), (plus_rect, "+")):
            pygame.draw.rect(self.screen, (28, 36, 48), btn_rect, border_radius=3)
            pygame.draw.rect(self.screen, theme.COLOR_ACCENT_DIM, btn_rect, 1, border_radius=3)
            sym_surf = self.font_sensor.render(symbol, True, theme.COLOR_TEXT)
            self.screen.blit(
                sym_surf,
                (
                    btn_rect.centerx - sym_surf.get_width() // 2,
                    btn_rect.centery - sym_surf.get_height() // 2,
                ),
            )

        pygame.draw.line(
            self.screen,
            theme.COLOR_UI_BORDER,
            (rect.x + 1, rect.y + header_h),
            (rect.right - 2, rect.y + header_h),
            1,
        )

        map_rect = pygame.Rect(
            rect.x + 4, rect.y + header_h + 2, max(1, rect.width - 8), max(1, rect.height - header_h - 6)
        )
        self._minimap_node_rects = {}
        nodes: dict[str, dict[str, Any]] = layout.get("nodes", {})
        visible_nodes = {
            rid: nd
            for rid, nd in nodes.items()
            if nd["z"] == cur_level or (cur_level - nd["z"]) in nd.get("elevations", [])
        }

        prev_clip = self.screen.get_clip()
        self.screen.set_clip(map_rect)
        try:
            if not visible_nodes:
                empty_surf = self.font_sensor.render(
                    f"Leer (E{cur_level})", True, theme.COLOR_TEXT_DIM
                )
                self.screen.blit(
                    empty_surf,
                    (
                        map_rect.centerx - empty_surf.get_width() // 2,
                        map_rect.centery - empty_surf.get_height() // 2,
                    ),
                )
                return

            cur_loc = layout.get("current_location", "")
            if cur_loc in visible_nodes:
                cx_coord = float(visible_nodes[cur_loc]["x"])
                cy_coord = float(visible_nodes[cur_loc]["y"])
            else:
                cx_coord = sum(nd["x"] for nd in visible_nodes.values()) / len(visible_nodes)
                cy_coord = sum(nd["y"] for nd in visible_nodes.values()) / len(visible_nodes)

            xs = [nd["x"] for nd in visible_nodes.values()]
            ys = [nd["y"] for nd in visible_nodes.values()]
            span_x = max(1.0, max(abs(x - cx_coord) for x in xs) * 2 + 1.5)
            span_y = max(1.0, max(abs(y - cy_coord) for y in ys) * 2 + 1.5)
            step = max(16, min(32, int(min(map_rect.width / span_x, map_rect.height / span_y))))
            node_w = max(10, min(18, int(step * 0.56)))
            node_h = max(8, min(14, int(step * 0.44)))

            def _to_px(nx: int, ny: int) -> tuple[int, int]:
                px = map_rect.centerx + int((nx - cx_coord) * step)
                py = map_rect.centery + int((ny - cy_coord) * step)
                return px, py

            stub_deltas: dict[str, tuple[int, int]] = {
                "north": (0, -1),
                "south": (0, 1),
                "east": (1, 0),
                "west": (-1, 0),
                "northeast": (1, -1),
                "northwest": (-1, -1),
                "southeast": (1, 1),
                "southwest": (-1, 1),
            }

            def _draw_dashed_line(
                color: tuple[int, int, int],
                start: tuple[int, int],
                end: tuple[int, int],
                dash_len: int = 4,
                gap_len: int = 3,
            ) -> None:
                dx = end[0] - start[0]
                dy = end[1] - start[1]
                dist = (dx * dx + dy * dy) ** 0.5
                if dist < 1.0:
                    return
                step_d = dash_len + gap_len
                pos = 0.0
                while pos < dist:
                    seg_end = min(dist, pos + dash_len)
                    t0 = pos / dist
                    t1 = seg_end / dist
                    p0 = (int(start[0] + dx * t0), int(start[1] + dy * t0))
                    p1 = (int(start[0] + dx * t1), int(start[1] + dy * t1))
                    pygame.draw.line(self.screen, color, p0, p1, 1)
                    pos += step_d

            # Kanten & unentdeckte Ausgänge zeichnen
            drawn_sight_pairs: set[tuple[str, str]] = set()
            for rid, nd in visible_nodes.items():
                px, py = _to_px(nd["x"], nd["y"])
                for _, target_id in nd.get("visited_edges", []):
                    if target_id in visible_nodes:
                        tx, ty = _to_px(visible_nodes[target_id]["x"], visible_nodes[target_id]["y"])
                        pygame.draw.line(self.screen, (70, 90, 115), (px, py), (tx, ty), 2)
                for _, target_id in nd.get("visited_sight_edges", []):
                    if target_id in visible_nodes:
                        pair = (min(rid, target_id), max(rid, target_id))
                        if pair not in drawn_sight_pairs:
                            drawn_sight_pairs.add(pair)
                            tx, ty = _to_px(visible_nodes[target_id]["x"], visible_nodes[target_id]["y"])
                            _draw_dashed_line((80, 175, 210), (px, py), (tx, ty))
                for u_dir in nd.get("unvisited_dirs", []):
                    if u_dir in stub_deltas:
                        sdx, sdy = stub_deltas[u_dir]
                        sx = px + int(sdx * (node_w * 0.85))
                        sy = py + int(sdy * (node_h * 0.85))
                        pygame.draw.line(self.screen, (55, 65, 80), (px, py), (sx, sy), 1)

            # Raum-Kästchen zeichnen
            player_level = int(layout.get("player_level", 0))
            mouse_pos = pygame.mouse.get_pos()
            map_hovered = map_rect.collidepoint(mouse_pos)
            hovered_name: str | None = None
            hovered_is_current = False

            for rid, nd in visible_nodes.items():
                px, py = _to_px(nd["x"], nd["y"])
                n_rect = pygame.Rect(px - node_w // 2, py - node_h // 2, node_w, node_h)
                self._minimap_node_rects[rid] = n_rect
                is_current = rid == cur_loc and cur_level == player_level
                is_same_room_other_lvl = rid == cur_loc and cur_level != player_level
                is_hovered = map_hovered and n_rect.inflate(4, 4).collidepoint(mouse_pos)
                if is_hovered and (hovered_name is None or (is_current and not hovered_is_current)):
                    hovered_name = str(nd.get("name", rid))
                    hovered_is_current = is_current

                is_outdoor = bool(nd.get("outdoor", False))
                default_fill = (22, 68, 56) if is_outdoor else (66, 52, 42)
                other_lvl_fill = (34, 96, 80) if is_outdoor else (92, 74, 58)
                default_edge = (82, 188, 148) if is_outdoor else (168, 138, 108)
                other_lvl_edge = (115, 215, 178) if is_outdoor else (205, 175, 135)

                fill_col = (
                    theme.COLOR_ACCENT
                    if is_current
                    else (other_lvl_fill if is_same_room_other_lvl else default_fill)
                )
                edge_col = (
                    (220, 235, 255)
                    if is_hovered
                    else (
                        (255, 255, 255)
                        if is_current
                        else (other_lvl_edge if is_same_room_other_lvl else default_edge)
                    )
                )
                pygame.draw.rect(self.screen, fill_col, n_rect, border_radius=2)
                pygame.draw.rect(self.screen, edge_col, n_rect, 1, border_radius=2)

                if nd.get("has_npc"):
                    pygame.draw.circle(
                        self.screen, (110, 235, 155), (n_rect.right - 3, n_rect.top + 3), 2
                    )
                elif nd.get("has_noise"):
                    # Akustik-Symbol für hörbare Geräusche aus nicht einsehbaren Räumen
                    nx_c, ny_c = n_rect.right - 4, n_rect.top + 4
                    pygame.draw.circle(self.screen, (255, 185, 60), (nx_c, ny_c), 2)
                    pygame.draw.circle(self.screen, (255, 210, 110), (nx_c, ny_c), 4, 1)
                if nd.get("has_up") or nd.get("elevations"):
                    pygame.draw.polygon(
                        self.screen,
                        (240, 210, 90),
                        [(n_rect.left + 2, n_rect.top + 4), (n_rect.left + 5, n_rect.top + 4), (n_rect.left + 3, n_rect.top + 1)],
                    )
                if nd.get("has_down"):
                    pygame.draw.polygon(
                        self.screen,
                        (240, 210, 90),
                        [(n_rect.left + 2, n_rect.bottom - 4), (n_rect.left + 5, n_rect.bottom - 4), (n_rect.left + 3, n_rect.bottom - 1)],
                    )

            # Dezenter Nord-Indikator (N + Pfeil) oben rechts in der Karte
            n_surf = self.font_sensor.render("N", True, theme.COLOR_TEXT_DIM)
            n_x = map_rect.right - n_surf.get_width() - 4
            n_y = map_rect.top + 8
            pygame.draw.polygon(
                self.screen,
                theme.COLOR_TEXT_DIM,
                [(n_x + n_surf.get_width() // 2, map_rect.top + 2), (n_x + n_surf.get_width() // 2 - 3, map_rect.top + 7), (n_x + n_surf.get_width() // 2 + 3, map_rect.top + 7)],
            )
            self.screen.blit(n_surf, (n_x, n_y))

            # Hover-Tooltip mit Raumnamen am unteren Rand
            if hovered_name and map_rect.width > 20 and map_rect.height > 20:
                label = hovered_name
                max_lbl_w = map_rect.width - 12
                while len(label) > 3 and self.font_sensor.size(label)[0] > max_lbl_w:
                    label = label[:-2] + "…"
                tip_surf = self.font_sensor.render(label, True, theme.COLOR_TEXT)
                tip_h = tip_surf.get_height() + 4
                tip_w = min(map_rect.width - 4, tip_surf.get_width() + 10)
                tip_rect = pygame.Rect(
                    map_rect.centerx - tip_w // 2,
                    map_rect.bottom - tip_h - 2,
                    tip_w,
                    tip_h,
                )
                pygame.draw.rect(self.screen, (18, 26, 38), tip_rect, border_radius=3)
                pygame.draw.rect(self.screen, theme.COLOR_ACCENT_DIM, tip_rect, 1, border_radius=3)
                self.screen.blit(
                    tip_surf,
                    (
                        tip_rect.centerx - tip_surf.get_width() // 2,
                        tip_rect.centery - tip_surf.get_height() // 2,
                    ),
                )
        finally:
            self.screen.set_clip(prev_clip)

    @staticmethod
    def _truncate_to_width(font: pygame.font.Font, text: str, max_width: int) -> str:
        """Kürzt einen String pixelgenau mit '…', damit er in max_width passt."""
        if max_width <= 0 or not text:
            return ""
        if font.size(text)[0] <= max_width:
            return text
        ellipsis = "…"
        if font.size(ellipsis)[0] > max_width:
            return ""
        trimmed = text
        while trimmed and font.size(trimmed + ellipsis)[0] > max_width:
            trimmed = trimmed[:-1]
        return trimmed + ellipsis

    def _resolve_room_surface(
        self, snap: GameSnapshot
    ) -> tuple[pygame.Surface | None, bool]:
        """Liefert die geladene Raumgrafik sowie ob bereits ein eigenes dark_img aktiv ist."""
        raw_img = snap.get("room_img")
        if raw_img and raw_img != "???":
            surf = self.assets.get_image(raw_img)
            if surf is not None:
                return surf, bool(snap.get("room_has_dark_img", False))
        if snap.get("room_has_dark_img", False):
            fb_img = snap.get("room_img_fallback")
            if fb_img and fb_img != "???":
                fb_surf = self.assets.get_image(fb_img)
                if fb_surf is not None:
                    return fb_surf, False
        return None, False

    def _get_scaled_surface(
        self, surf: pygame.Surface, target_w: int, target_h: int
    ) -> pygame.Surface:
        cache = getattr(self, "_scaled_img_cache", None)
        if cache is None:
            cache = {}
            self._scaled_img_cache = cache
        key = (id(surf), target_w, target_h)
        cached = cache.get(key)
        if cached is not None:
            return cached
        if len(cache) > 64:
            cache.clear()
        scaled = pygame.transform.scale(surf, (target_w, target_h))
        cache[key] = scaled
        return scaled

    def _draw_dark_overlay(self, img_rect: pygame.Rect, *, show_label: bool = True) -> None:
        """Verdunkelt eine Raumgrafik bei fehlender Beleuchtung."""
        overlay = pygame.Surface((img_rect.width, img_rect.height), pygame.SRCALPHA)
        overlay.fill((4, 6, 12, 232))
        self.screen.blit(overlay, img_rect.topleft)
        if show_label:
            lbl = self._truncate_to_width(
                self.font_badge, "🌑 DUNKELHEIT", max(40, img_rect.width - 16)
            )
            lbl_surf = self.font_badge.render(lbl, True, theme.COLOR_TEXT_DIM)
            self.screen.blit(
                lbl_surf,
                (
                    img_rect.centerx - lbl_surf.get_width() // 2,
                    img_rect.centery - lbl_surf.get_height() // 2,
                ),
            )

    def draw_cinematic_media_area(
        self, rect: pygame.Rect, snap: GameSnapshot, has_image: bool
    ) -> None:
        """Zeichnet die rechte 50%-Medienspalte im Cinematic Mode (Grafik + optionale Minimap)."""
        pygame.draw.rect(self.screen, theme.COLOR_PANEL_BG, rect)
        pad = 14
        show_minimap = bool(snap.get("minimap_enabled", False))
        inner_w = max(40, rect.width - 2 * pad)
        if show_minimap:
            media_h = max(80, int((rect.height - 3 * pad) * 0.68))
            media_area = pygame.Rect(rect.x + pad, rect.y + pad, inner_w, media_h)
            mm_h = max(60, rect.height - media_h - 3 * pad)
            mm_rect = pygame.Rect(rect.x + pad, media_area.bottom + pad, inner_w, mm_h)
            self._draw_minimap(mm_rect, snap)
        else:
            media_area = pygame.Rect(rect.x + pad, rect.y + pad, inner_w, max(80, rect.height - 2 * pad))
            self.minimap_minus_rect = pygame.Rect(0, 0, 0, 0)
            self.minimap_plus_rect = pygame.Rect(0, 0, 0, 0)
            self._minimap_node_rects = {}

        room_img, used_custom_dark_img = (
            self._resolve_room_surface(snap) if has_image else (None, False)
        )
        dialogue_img = (
            self.assets.get_image(snap.get("dialogue_img"))
            if has_image and snap.get("dialogue_active") and snap.get("dialogue_img") != "???"
            else None
        )
        base_surf = room_img or dialogue_img
        if base_surf:
            o_w, o_h = base_surf.get_size()
            aspect = o_w / max(1, o_h)
            t_w = media_area.width
            t_h = max(1, int(t_w / aspect))
            if t_h > media_area.height:
                t_h = media_area.height
                t_w = max(1, int(t_h * aspect))
            img_rect = pygame.Rect(
                media_area.x + (media_area.width - t_w) // 2,
                media_area.y + (media_area.height - t_h) // 2,
                t_w,
                t_h,
            )
            if room_img:
                scaled_bg = self._get_scaled_surface(room_img, t_w, t_h)
                self.screen.blit(scaled_bg, img_rect.topleft)
            if snap.get("room_is_dark", False) and not used_custom_dark_img:
                self._draw_dark_overlay(img_rect, show_label=not bool(dialogue_img))
            if dialogue_img:
                if room_img:
                    scrim = pygame.Surface((t_w, t_h), pygame.SRCALPHA)
                    scrim.fill((0, 0, 0, 70))
                    self.screen.blit(scrim, img_rect.topleft)
                self._blit_portrait_in_rect(
                    dialogue_img, img_rect, height_ratio=0.90, center_x=img_rect.centerx
                )
            border_col = (
                theme.COLOR_DIALOGUE_BORDER
                if snap.get("dialogue_active")
                else theme.COLOR_UI_BORDER
            )
            pygame.draw.rect(self.screen, border_col, img_rect, 2, border_radius=4)
        else:
            pygame.draw.rect(self.screen, (14, 18, 26), media_area, border_radius=4)
            pygame.draw.rect(self.screen, theme.COLOR_UI_BORDER, media_area, 1, border_radius=4)
            lbl = self._truncate_to_width(
                self.font_header,
                str(snap.get("room_name", "Unbekannt")).upper(),
                max(40, media_area.width - 24),
            )
            lbl_surf = self.font_header.render(lbl, True, theme.COLOR_TEXT_DIM)
            self.screen.blit(
                lbl_surf,
                (
                    media_area.centerx - lbl_surf.get_width() // 2,
                    media_area.centery - lbl_surf.get_height() // 2,
                ),
            )

    def draw_scene_area(
        self,
        rect: pygame.Rect,
        snap: GameSnapshot,
        has_image: bool,
        *,
        render_media: bool = True,
    ) -> None:
        # 1. Panel-Hintergrund
        bg_color = theme.COLOR_PANEL_BG
        if snap["stability"] < 50 and (self.cursor_blink // 15) % 2 == 0:
            bg_color = (40, 20, 20)
        pygame.draw.rect(self.screen, bg_color, rect)

        # 2. Rechter Bereich: Bild/Portrait + optionale Mini-Map links daneben
        show_minimap = render_media and bool(snap.get("minimap_enabled", False))
        minimap_pos = str(snap.get("minimap_position", "left_of_graphic"))
        img_rect: pygame.Rect | None = None
        minimap_rect: pygame.Rect | None = None

        if render_media and has_image:
            max_img_h = rect.height - 24
            img_ratio = 0.30 if show_minimap else 0.35
            max_img_w = min(int(rect.width * img_ratio), int(max_img_h * 1.5))
            area_x = rect.width - max_img_w - 20

            room_img, used_custom_dark_img = self._resolve_room_surface(snap)
            dialogue_img = (
                self.assets.get_image(snap.get("dialogue_img"))
                if snap.get("dialogue_active") and snap.get("dialogue_img") != "???"
                else None
            )

            base_surf = room_img or dialogue_img
            if base_surf:
                o_w, o_h = base_surf.get_size()
                aspect = o_w / max(1, o_h)
                t_h = max_img_h
                t_w = int(t_h * aspect)
                if t_w > max_img_w:
                    t_w = max_img_w
                    t_h = max(1, int(t_w / aspect))
                draw_x = area_x + (max_img_w - t_w) // 2
                draw_y = rect.y + 12 + (max_img_h - t_h) // 2
                img_rect = pygame.Rect(draw_x, draw_y, t_w, t_h)

                if room_img:
                    scaled_bg = self._get_scaled_surface(room_img, t_w, t_h)
                    self.screen.blit(scaled_bg, img_rect.topleft)

                if snap.get("room_is_dark", False) and not used_custom_dark_img:
                    self._draw_dark_overlay(img_rect, show_label=not bool(dialogue_img))

                if dialogue_img:
                    if room_img:
                        scrim = pygame.Surface((t_w, t_h), pygame.SRCALPHA)
                        scrim.fill((0, 0, 0, 70))
                        self.screen.blit(scrim, img_rect.topleft)
                    self._blit_portrait_in_rect(
                        dialogue_img, img_rect, height_ratio=0.90, center_x=img_rect.centerx
                    )

                border_col = (
                    theme.COLOR_DIALOGUE_BORDER
                    if snap.get("dialogue_active")
                    else theme.COLOR_UI_BORDER
                )
                pygame.draw.rect(self.screen, border_col, img_rect, 2, border_radius=4)

        if show_minimap and minimap_pos == "left_of_graphic":
            mm_w = min(210, max(136, int(rect.width * 0.20)))
            mm_h = max(40, rect.height - 24)
            mm_x = (
                img_rect.left - mm_w - 14
                if img_rect is not None
                else rect.right - mm_w - 20
            )
            minimap_rect = pygame.Rect(mm_x, rect.y + 12, mm_w, mm_h)
            self._draw_minimap(minimap_rect, snap)
        elif render_media and not show_minimap:
            self.minimap_minus_rect = pygame.Rect(0, 0, 0, 0)
            self.minimap_plus_rect = pygame.Rect(0, 0, 0, 0)

        # 3. Linker/Zentraler Bereich: exakt bis links von Minimap/Bild begrenzen
        cur_x = rect.x + 20
        cur_y = rect.y + 14
        if minimap_rect is not None:
            text_right_limit = minimap_rect.left - 12
        elif img_rect is not None:
            text_right_limit = img_rect.left - 12
        else:
            text_right_limit = rect.right - 20
        available_text_width = max(120, text_right_limit - cur_x)

        btn_w, btn_h = 135, 26
        btn_x = max(cur_x, text_right_limit - btn_w)
        btn_y = rect.y + 12
        self.copy_btn_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)

        text_clip_rect = pygame.Rect(cur_x, rect.y + 4, available_text_width, max(20, rect.height - 8))
        prev_clip = self.screen.get_clip()
        self.screen.set_clip(text_clip_rect)
        try:
            # --- ZEILE 1: Raumtitel & Status-Badges ---
            raw_header = (
                snap.get("dialogue_header")
                if snap.get("dialogue_active")
                else snap.get("room_name", "Unbekannt").upper()
            ) or "Unbekannt"
            header_col = (
                theme.COLOR_DIALOGUE_BORDER
                if snap.get("dialogue_active")
                else theme.COLOR_ACCENT
            )
            max_title_w = max(80, btn_x - cur_x - 10)
            header_text = self._truncate_to_width(self.font_header, str(raw_header), max_title_w)
            text_room = self.font_header.render(header_text, True, header_col)
            self.screen.blit(text_room, (cur_x, cur_y))

            # Status-Pills rechts neben dem Raumnamen (oder bei Platzmangel sauber darunter)
            badge_x = cur_x + text_room.get_width() + 15
            badge_y = cur_y + 4
            elevation = snap.get("elevation", 0)
            stab_val = int(snap.get("stability", 100))
            show_stab = bool(snap.get("show_stability", True))
            weather = str(snap.get("weather") or "clear")
            weather_badges = {
                "windy": "💨 Wind",
                "rain": "🌧 Regen",
                "storm": "⛈ Sturm",
                "cyclone": "🌪 Zyklon",
            }
            weather_suffix = f" | {weather_badges[weather]}" if weather in weather_badges else ""
            dark_suffix = " | 🌑 Dunkel" if snap.get("room_is_dark", False) else ""
            time_label = snap.get("time_display") or f"T+{snap.get('time', 0)}m"
            if show_stab:
                stab_col = (255, 100, 100) if stab_val < 50 else (100, 220, 150)
                time_text = f"{time_label} | 🛡 {stab_val}%{weather_suffix}{dark_suffix}"
            elif stab_val < 100:
                stab_col = (255, 100, 100) if stab_val < 50 else (240, 190, 110)
                time_text = f"{time_label} | ♥ {stab_val}%{weather_suffix}{dark_suffix}"
            else:
                stab_col = theme.COLOR_TEXT
                time_text = f"{time_label}{weather_suffix}{dark_suffix}"
            time_surf = self.font_badge.render(time_text, True, stab_col)
            time_w = time_surf.get_width() + 10

            ele_surf = (
                self.font_badge.render(f"▲ EBENE {elevation}", True, (255, 230, 100))
                if elevation > 0
                else None
            )
            ele_w = (ele_surf.get_width() + 18) if ele_surf is not None else 0

            if badge_x + ele_w + time_w > btn_x - 8:
                badge_x = cur_x
                badge_y = cur_y + text_room.get_height() + 4
                cur_y = badge_y + 24
            else:
                cur_y += text_room.get_height() + 8

            if ele_surf is not None:
                ele_rect = pygame.Rect(badge_x, badge_y, ele_surf.get_width() + 10, 22)
                pygame.draw.rect(self.screen, (50, 45, 20), ele_rect, border_radius=4)
                pygame.draw.rect(self.screen, (160, 140, 50), ele_rect, 1, border_radius=4)
                self.screen.blit(ele_surf, (badge_x + 5, badge_y + 4))
                badge_x += ele_rect.width + 8

            max_time_text_w = max(24, text_right_limit - badge_x - 10)
            clipped_time_text = self._truncate_to_width(
                self.font_badge, time_text, max_time_text_w
            )
            time_surf = self.font_badge.render(clipped_time_text, True, stab_col)
            time_w = time_surf.get_width() + 10
            time_rect = pygame.Rect(badge_x, badge_y, time_w, 22)
            pygame.draw.rect(self.screen, (25, 30, 40), time_rect, border_radius=4)
            pygame.draw.rect(self.screen, theme.COLOR_UI_BORDER, time_rect, 1, border_radius=4)
            self.screen.blit(time_surf, (badge_x + 5, badge_y + 4))

            # --- ZEILE 2: Ausgänge & Orientierung ---
            exits = snap.get("exits", [])
            if exits:
                dir_short = {
                    "north": "N",
                    "east": "O",
                    "south": "S",
                    "west": "W",
                    "northeast": "NO",
                    "northwest": "NW",
                    "southeast": "SO",
                    "southwest": "SW",
                    "up": "OBEN",
                    "down": "UNTEN",
                }
                exit_lbl = self.font_sensor.render("WEGE: ", True, theme.COLOR_TEXT_DIM)
                self.screen.blit(exit_lbl, (cur_x, cur_y))
                e_x = cur_x + exit_lbl.get_width()
                for d in exits:
                    label = dir_short.get(d, d.upper())
                    p_surf = self.font_badge.render(f"[{label}]", True, theme.COLOR_ACCENT)
                    if e_x + p_surf.get_width() > text_right_limit:
                        cur_y += 18
                        e_x = cur_x + exit_lbl.get_width()
                    self.screen.blit(p_surf, (e_x, cur_y))
                    e_x += p_surf.get_width() + 6
                cur_y += 22

            # --- ZEILE 3: Akustik- & Umgebungssensor (Stimmungen / Geräusche) ---
            cur_time = int(snap.get("time", 0))
            sound_event: str | None = None
            for entry in reversed(snap.get("logs", [])):
                if abs(cur_time - int(entry.get("turn", 0))) > 5:
                    continue
                if entry.get("type") == "event":
                    t = entry.get("text", "")
                    if any(k in t.lower() for k in ("hörst", "geräusch", "wummern", "pulsieren", "schall", "lärm", "stimmen")):
                        sound_event = t
                        break

            if sound_event:
                sound_icon = self.font_sensor.render("🔊 AKUSTIK: ", True, (255, 205, 75))
                max_s_w = max(40, text_right_limit - (cur_x + sound_icon.get_width()))
                sound_txt = self.font_sensor.render(
                    self._truncate_to_width(self.font_sensor, sound_event, max_s_w),
                    True,
                    (240, 230, 180),
                )
                self.screen.blit(sound_icon, (cur_x, cur_y))
                self.screen.blit(sound_txt, (cur_x + sound_icon.get_width(), cur_y))
            else:
                weather_ambient = {
                    "cyclone": "Tosender Sturm draußen",
                    "storm": "Stürmisches Unwetter draußen",
                    "rain": "Prasselnder Regen",
                    "windy": "Auffrischender Wind",
                }
                default_ambient = (
                    "🌑 Stockdunkel – ohne Licht kaum Sicht"
                    if snap.get("room_is_dark", False)
                    else weather_ambient.get(str(snap.get("weather") or "clear"), "Ruhig")
                )
                ambient_icon = self.font_sensor.render("🤫 UMGEBUNG: ", True, theme.COLOR_TEXT_DIM)
                max_a_w = max(40, text_right_limit - (cur_x + ambient_icon.get_width()))
                ambient_txt = self.font_sensor.render(
                    self._truncate_to_width(
                        self.font_sensor, default_ambient, max_a_w
                    ),
                    True,
                    (130, 140, 150),
                )
                self.screen.blit(ambient_icon, (cur_x, cur_y))
                self.screen.blit(ambient_txt, (cur_x + ambient_icon.get_width(), cur_y))

            cur_y += 22

            # --- ZEILE 4: Anwesende Personen oder optionales Quest-HUD ---
            present_npcs = snap.get("present_npcs", [])
            if present_npcs:
                char_lbl = self.font_sensor.render("👤 ANWESEND: ", True, (120, 200, 255))
                max_c_w = max(40, text_right_limit - (cur_x + char_lbl.get_width()))
                char_names = self.font_sensor.render(
                    self._truncate_to_width(self.font_sensor, ", ".join(present_npcs), max_c_w),
                    True,
                    (180, 225, 255),
                )
                self.screen.blit(char_lbl, (cur_x, cur_y))
                self.screen.blit(char_names, (cur_x + char_lbl.get_width(), cur_y))
            elif getattr(self, "show_quest_hud", False) and snap.get("active_quest_info"):
                quest_lbl = self.font_sensor.render("🎯 ZIEL: ", True, (255, 180, 100))
                max_q_w = max(40, text_right_limit - (cur_x + quest_lbl.get_width()))
                quest_txt = self.font_sensor.render(
                    self._truncate_to_width(self.font_sensor, str(snap["active_quest_info"]), max_q_w),
                    True,
                    (240, 210, 170),
                )
                self.screen.blit(quest_lbl, (cur_x, cur_y))
                self.screen.blit(quest_txt, (cur_x + quest_lbl.get_width(), cur_y))
        finally:
            self.screen.set_clip(prev_clip)

        # 4. Kopieren-Button (links von Minimap/Bild im Header)
        mouse_pos = pygame.mouse.get_pos()
        is_hover = self.copy_btn_rect.collidepoint(mouse_pos)

        btn_bg = (35, 45, 60) if is_hover else (22, 28, 38)
        btn_border = theme.COLOR_ACCENT if is_hover else theme.COLOR_UI_BORDER
        pygame.draw.rect(self.screen, btn_bg, self.copy_btn_rect, border_radius=4)
        pygame.draw.rect(self.screen, btn_border, self.copy_btn_rect, 1, border_radius=4)

        btn_text = "📋 Kopieren [Ctrl+C]"
        btn_surf = self.font_badge.render(btn_text, True, theme.COLOR_TEXT if not is_hover else (255, 255, 255))
        self.screen.blit(btn_surf, (self.copy_btn_rect.x + 8, self.copy_btn_rect.y + 6))

    def _build_table_render_rows(
        self, table: InventoryTableData, max_text_width: int
    ) -> list[list[dict[str, Any]]]:
        """Formatiert eine strukturierte Inventartabelle pixelgenau für das Log-Panel."""
        columns = table.get("columns", [])
        rows = table.get("rows", [])
        if not columns or not rows:
            return []

        sensor_font = getattr(self, "font_sensor", None)
        table_font = sensor_font if (max_text_width < 680 and sensor_font is not None) else self.font_log
        col_gap = 12
        total_gaps = col_gap * max(0, len(columns) - 1)
        avail_w = max(80, max_text_width - total_gaps)

        natural_widths: list[int] = []
        for col in columns:
            c_key = col["key"]
            width = table_font.size(col["label"])[0]
            for row in rows:
                width = max(width, table_font.size(str(row.get(c_key, "")))[0])
            natural_widths.append(width)

        if sum(natural_widths) <= avail_w:
            col_widths = list(natural_widths)
        else:
            min_map = {"item": 90, "found_at": 70, "weight": 56, "combinable": 52, "used": 48}
            mins = [min(nw, min_map.get(col["key"], 50)) for col, nw in zip(columns, natural_widths)]
            compact_keys = {"weight", "combinable", "used"}
            compact_total = 0
            flex_indices: list[int] = []
            col_widths = [0] * len(columns)
            for idx, col in enumerate(columns):
                if col["key"] in compact_keys:
                    w = max(mins[idx], min(natural_widths[idx], table_font.size(col["label"])[0] + 8))
                    col_widths[idx] = w
                    compact_total += w
                else:
                    flex_indices.append(idx)

            remaining = max(0, avail_w - compact_total)
            if not flex_indices:
                scale = avail_w / max(1, sum(col_widths))
                col_widths = [max(24, int(w * scale)) for w in col_widths]
            elif len(flex_indices) == 1:
                col_widths[flex_indices[0]] = max(40, remaining)
            else:
                flex_nat = [max(1, natural_widths[i]) for i in flex_indices]
                nat_sum = sum(flex_nat)
                allocated = 0
                for pos, idx in enumerate(flex_indices):
                    if pos == len(flex_indices) - 1:
                        col_widths[idx] = max(30, remaining - allocated)
                    else:
                        ratio = 0.58 if columns[idx]["key"] == "item" else flex_nat[pos] / nat_sum
                        reserve = 30 * (len(flex_indices) - 1 - pos)
                        w = max(30, min(max(30, remaining - allocated - reserve), int(remaining * ratio)))
                        col_widths[idx] = w
                        allocated += w

            if sum(col_widths) > avail_w:
                scale = avail_w / max(1, sum(col_widths))
                col_widths = [max(20, int(w * scale)) for w in col_widths]

        col_offsets: list[int] = []
        cursor_x = 0
        for w in col_widths:
            col_offsets.append(cursor_x)
            cursor_x += w + col_gap

        title_str = f"{table.get('title', Texts.INV_TABLE_TITLE)}:"
        render_rows: list[list[dict[str, Any]]] = [
            [
                {
                    "text": title_str,
                    "raw": title_str,
                    "color": theme.COLOR_ACCENT,
                    "width": table_font.size(title_str)[0],
                    "x_offset": 0,
                    "font": table_font,
                }
            ]
        ]

        header_segs: list[dict[str, Any]] = []
        for idx, (col, col_w, col_x) in enumerate(zip(columns, col_widths, col_offsets)):
            lbl = self._truncate_to_width(table_font, col["label"], col_w)
            lbl_w = table_font.size(lbl)[0]
            x_off = col_x + (max(0, col_w - lbl_w) if col.get("align") == "right" else 0)
            header_segs.append(
                {
                    "text": lbl,
                    "raw": col["label"] if idx == 0 else f" | {col['label']}",
                    "color": theme.COLOR_ACCENT,
                    "width": lbl_w,
                    "x_offset": x_off,
                    "font": table_font,
                }
            )
        render_rows.append(header_segs)

        render_rows.append(
            [
                {
                    "text": "",
                    "raw": "-" * 40,
                    "divider": True,
                    "color": theme.COLOR_UI_BORDER,
                    "width": max_text_width,
                }
            ]
        )

        dim_values = {Texts.INV_WEIGHT_UNKNOWN, Texts.INV_FOUND_UNKNOWN, Texts.INV_BOOL_NO}
        for row in rows:
            row_segs: list[dict[str, Any]] = []
            for idx, (col, col_w, col_x) in enumerate(zip(columns, col_widths, col_offsets)):
                c_key = col["key"]
                cell_full = str(row.get(c_key, ""))
                cell_disp = self._truncate_to_width(table_font, cell_full, col_w)
                cell_w = table_font.size(cell_disp)[0]
                x_off = col_x + (max(0, col_w - cell_w) if col.get("align") == "right" else 0)
                if c_key == "item":
                    col_color = theme.COLOR_ACCENT if row.get("is_lit") else theme.COLOR_TEXT
                elif cell_full in dim_values:
                    col_color = theme.COLOR_TEXT_DIM
                elif cell_full == Texts.INV_BOOL_YES:
                    col_color = theme.COLOR_ACCENT if c_key == "combinable" else theme.COLOR_INFO
                else:
                    col_color = theme.COLOR_INFO
                row_segs.append(
                    {
                        "text": cell_disp,
                        "raw": cell_full if idx == 0 else f" | {cell_full}",
                        "color": col_color,
                        "width": cell_w,
                        "x_offset": x_off,
                        "font": table_font,
                    }
                )
            render_rows.append(row_segs)

        return render_rows

    def draw_log_area(self, rect: pygame.Rect, snap: GameSnapshot) -> None:
        self._log_pane_rect = rect
        padding_x = theme.PADDING
        padding_y = theme.PADDING
        max_text_width = max(40, rect.width - (padding_x * 2) - 15)  # Platz für Scrollbar

        logs = snap.get("logs", [])
        theme_name = str(theme.ACTIVE_THEME.get("name", ""))
        if (
            self._log_wrap_cache is not None
            and self._log_wrap_cache[0] == len(logs)
            and self._log_wrap_cache[1] == max_text_width
            and self._log_wrap_cache[2] == theme_name
        ):
            render_rows = self._log_wrap_cache[3]
        else:
            render_rows = []
            log_colors: dict[str, theme.ColorTuple] = {
                "user": theme.COLOR_USER_ECHO,
                "error": theme.COLOR_ALERT,
                "success": theme.COLOR_ACCENT,
                "event": (255, 205, 75),
                "alarm": theme.COLOR_ALERT,
                "location": theme.COLOR_ACCENT,
                "character": (110, 200, 255),
                "story": theme.COLOR_TEXT,
                "info": theme.COLOR_INFO,
            }
            for log in logs:
                table_payload = log.get("table")
                if isinstance(table_payload, dict) and not table_payload.get("empty"):
                    render_rows.extend(
                        self._build_table_render_rows(table_payload, max_text_width)  # type: ignore[arg-type]
                    )
                    continue
                base_color = log_colors.get(log.get("type", ""), theme.COLOR_TEXT)
                wrapped_lines = self.renderer.parse_and_wrap(
                    str(log.get("text", "")), max_text_width, base_color
                )
                render_rows.extend(wrapped_lines)
            self._log_wrap_cache = (len(logs), max_text_width, theme_name, render_rows)

        self.all_render_rows = render_rows
        total_content_height = len(render_rows) * self.line_height
        visible_height = rect.height - (2 * padding_y)
        max_scroll = max(0, total_content_height - visible_height)

        self.scroll_offset = min(max(0.0, self.scroll_offset), float(max_scroll))
        bottom_draw_y = rect.bottom - padding_y - self.line_height + int(self.scroll_offset)

        self.rendered_line_rects.clear()

        # Ermittle Auswahl-Bereich
        has_selection = (self.selection_start_idx is not None and self.selection_end_idx is not None)
        min_sel = min(self.selection_start_idx or 0, self.selection_end_idx or 0) if has_selection else -1
        max_sel = max(self.selection_start_idx or 0, self.selection_end_idx or 0) if has_selection else -1

        # Zeilen berechnen & zeichnen (mit Clipping)
        total_rows = len(render_rows)
        prev_clip = self.screen.get_clip()
        self.screen.set_clip(rect)
        try:
            for row_idx, row in enumerate(render_rows):
                row_y = bottom_draw_y - (total_rows - 1 - row_idx) * self.line_height

                if row_y + self.line_height >= rect.top and row_y <= rect.bottom:
                    line_rect = pygame.Rect(rect.x + padding_x, row_y, max_text_width, self.line_height)
                    row_raw = "".join(seg.get("raw", seg.get("text", "")) for seg in row)
                    self.rendered_line_rects.append((row_idx, line_rect, row_raw))

                    # 1. Auswahl-Hervorhebung zeichnen
                    if has_selection and min_sel <= row_idx <= max_sel:
                        sel_bg = pygame.Rect(rect.x + padding_x - 4, row_y, max_text_width + 8, self.line_height)
                        pygame.draw.rect(self.screen, theme.COLOR_SELECTION, sel_bg, border_radius=2)

                    # 2. Textsegmente zeichnen
                    cur_x = rect.x + padding_x
                    for segment in row:
                        if segment.get("divider"):
                            line_y = row_y + self.line_height // 2
                            pygame.draw.line(
                                self.screen,
                                segment.get("color", theme.COLOR_UI_BORDER),
                                (rect.x + padding_x, line_y),
                                (rect.x + padding_x + max_text_width, line_y),
                                1,
                            )
                            continue
                        seg_text = segment.get("text", "")
                        if seg_text:
                            seg_color = (
                                (255, 255, 255)
                                if (has_selection and min_sel <= row_idx <= max_sel)
                                else segment.get("color", theme.COLOR_TEXT)
                            )
                            seg_font = segment.get("font") or self.font_log
                            text_surf = seg_font.render(seg_text, True, seg_color)
                            draw_x = (
                                rect.x + padding_x + int(segment["x_offset"])
                                if "x_offset" in segment
                                else cur_x
                            )
                            draw_y = (
                                row_y + max(0, (self.line_height - seg_font.get_linesize()) // 2)
                                if seg_font is not self.font_log
                                else row_y
                            )
                            self.screen.blit(text_surf, (draw_x, draw_y))
                            cur_x = draw_x + segment.get("width", text_surf.get_width())
        finally:
            self.screen.set_clip(prev_clip)

        # Scrollbar zeichnen
        if max_scroll > 0:
            scroll_ratio = self.scroll_offset / max_scroll
            bar_height = max(
                20.0, (visible_height / total_content_height) * visible_height
            )
            bar_y = (
                rect.bottom
                - padding_y
                - bar_height
                - (scroll_ratio * (visible_height - bar_height))
            )
            pygame.draw.rect(
                self.screen,
                (40, 45, 60),
                (rect.right - 10, rect.top + padding_y, 4, visible_height),
                border_radius=2,
            )
            pygame.draw.rect(
                self.screen,
                theme.COLOR_ACCENT_DIM,
                (rect.right - 10, bar_y, 4, bar_height),
                border_radius=2,
            )

    def _wrap_input_lines(
        self, max_text_width: int
    ) -> tuple[list[tuple[int, int, str]], int, int]:
        """Bricht self.user_text in Zeilen um und liefert Cursor-Zeile + X-Offset."""
        text = getattr(self, "user_text", "")
        cursor_pos = max(0, min(len(text), getattr(self, "cursor_pos", len(text))))
        max_w = max(40, max_text_width)

        if not text:
            return [(0, 0, "")], 0, 0

        lines: list[tuple[int, int, str]] = []
        idx = 0
        n = len(text)
        while idx < n:
            if self.font_log.size(text[idx:])[0] <= max_w:
                lines.append((idx, n, text[idx:]))
                break

            lo, hi = idx + 1, n
            fit = idx + 1
            while lo <= hi:
                mid = (lo + hi) // 2
                if self.font_log.size(text[idx:mid])[0] <= max_w:
                    fit = mid
                    lo = mid + 1
                else:
                    hi = mid - 1

            break_at = text.rfind(" ", idx + 1, fit + 1)
            if break_at > idx:
                end = break_at + 1
            else:
                end = max(idx + 1, fit)

            lines.append((idx, end, text[idx:end]))
            idx = end

        cursor_line_idx = len(lines) - 1
        cursor_offset_x = self.font_log.size(lines[-1][2])[0]
        for l_idx, (start, end, line_str) in enumerate(lines):
            if start <= cursor_pos < end or (
                cursor_pos == end and l_idx == len(lines) - 1
            ):
                cursor_line_idx = l_idx
                cursor_offset_x = self.font_log.size(line_str[: cursor_pos - start])[0]
                break

        return lines, cursor_line_idx, cursor_offset_x

    def _compute_input_layout(
        self, width: int
    ) -> tuple[list[tuple[int, int, str]], int, int, int, int]:
        padding = theme.PADDING
        prompt_w = self.font_log.size("> ")[0]
        avail_w = max(80, width - 2 * padding - prompt_w - 36)
        lines, cursor_line_idx, cursor_offset_x = self._wrap_input_lines(avail_w)
        max_visible_lines = 4
        visible_lines = min(max_visible_lines, max(1, len(lines)))
        line_h = max(18, self.font_log.get_linesize())
        input_h = max(theme.INPUT_HEIGHT, visible_lines * line_h + 2 * padding)
        return lines, cursor_line_idx, cursor_offset_x, input_h, line_h

    def draw_input_area(self, rect: pygame.Rect, snap: GameSnapshot) -> None:
        pygame.draw.rect(self.screen, (10, 12, 16), rect)
        padding = theme.PADDING
        prompt = "> "

        col_prompt = (
            theme.COLOR_DIALOGUE_BORDER
            if snap.get("dialogue_active")
            else theme.COLOR_ACCENT
        )
        surf_prompt = self.font_log.render(prompt, True, col_prompt)
        prompt_w = surf_prompt.get_width()

        lines, cursor_line_idx, cursor_offset_x, _, line_h = self._compute_input_layout(
            rect.width
        )
        max_visible_lines = max(1, (rect.height - 2 * padding) // max(1, line_h))
        max_scroll = max(0, len(lines) - max_visible_lines)

        scroll_line = max(0, min(max_scroll, getattr(self, "input_scroll_line", 0)))
        if cursor_line_idx < scroll_line:
            scroll_line = cursor_line_idx
        elif cursor_line_idx >= scroll_line + max_visible_lines:
            scroll_line = cursor_line_idx - max_visible_lines + 1
        self.input_scroll_line = scroll_line

        if scroll_line == 0:
            self.screen.blit(surf_prompt, (rect.x + padding, rect.y + padding))
        else:
            cont_surf = self.font_log.render("… ", True, theme.COLOR_TEXT_DIM)
            self.screen.blit(cont_surf, (rect.x + padding, rect.y + padding))

        text_x = rect.x + padding + prompt_w
        clip_rect = pygame.Rect(
            text_x,
            rect.y + padding,
            max(1, rect.right - text_x - padding - 18),
            max(1, rect.height - 2 * padding),
        )
        prev_clip = self.screen.get_clip()
        self.screen.set_clip(clip_rect)
        try:
            visible_slice = lines[scroll_line : scroll_line + max_visible_lines]
            for offset, (_, _, line_str) in enumerate(visible_slice):
                line_y = rect.y + padding + offset * line_h
                if line_str:
                    surf_text = self.font_log.render(line_str, True, theme.COLOR_INPUT)
                    self.screen.blit(surf_text, (text_x, line_y))

            if (self.cursor_blink // theme.CURSOR_BLINK_SPEED) % 2 == 0:
                rel_line = cursor_line_idx - scroll_line
                if 0 <= rel_line < max_visible_lines:
                    cursor_x = text_x + cursor_offset_x
                    cursor_y = rect.y + padding + rel_line * line_h
                    pygame.draw.line(
                        self.screen,
                        theme.COLOR_INPUT,
                        (cursor_x, cursor_y),
                        (cursor_x, cursor_y + line_h - 2),
                        2,
                    )
        finally:
            self.screen.set_clip(prev_clip)

        if max_scroll > 0:
            track_x = rect.right - 10
            track_y = rect.y + padding
            track_h = max(12, rect.height - 2 * padding)
            bar_h = max(10, int((max_visible_lines / len(lines)) * track_h))
            bar_y = track_y + int((scroll_line / max_scroll) * (track_h - bar_h))
            pygame.draw.rect(self.screen, (40, 45, 60), (track_x, track_y, 4, track_h), border_radius=2)
            pygame.draw.rect(
                self.screen, theme.COLOR_ACCENT_DIM, (track_x, bar_y, 4, bar_h), border_radius=2
            )

    def draw_loading_spinner(self, w: int, h: int, snap: GameSnapshot) -> None:
        input_h = getattr(self, "_last_input_height", theme.INPUT_HEIGHT)
        last_input_rect = getattr(self, "_last_input_rect", None)
        if last_input_rect is not None:
            center_x, center_y = last_input_rect.right - 26, last_input_rect.centery
        else:
            center_x, center_y = w - 26, h - input_h // 2
        angle = (self.cursor_blink * theme.CURSOR_BLINK_SPEED) % 360
        radius = 10
        end_x = center_x + radius * math.cos(math.radians(angle))
        end_y = center_y + radius * math.sin(math.radians(angle))
        col = (
            theme.COLOR_DIALOGUE_BORDER
            if snap.get("dialogue_active")
            else theme.COLOR_LOADING
        )
        pygame.draw.circle(self.screen, col, (center_x, center_y), radius, 1)
        pygame.draw.line(self.screen, col, (center_x, center_y), (end_x, end_y), 2)

    def start_normal_mode(self) -> None:
        self.llm_enabled_override = False
        self.llm_model_override = None
        self.menu_error = None
        self.menu_state = None
        logger.info("Starte im normalen Modus (Kapitel: %s)", self.initial_chapter)
        self.load_game_chapter(self.initial_chapter)

    def start_ai_mode(self, model: str | None = None) -> None:
        chosen_model = model or (
            self.ollama_models[self.selected_model_idx]
            if self.ollama_models and 0 <= self.selected_model_idx < len(self.ollama_models)
            else str(SYS_CONFIG["system"].get("llm_model") or LLMBridge.DEFAULT_MODEL)
        )
        self.llm_enabled_override = True
        self.llm_model_override = chosen_model
        self.menu_error = None
        self.menu_state = None
        LLMBridge.reset_cooldowns()
        logger.info(
            "Starte im KI-Modus mit Modell '%s' (Kapitel: %s)",
            chosen_model,
            self.initial_chapter,
        )
        self.load_game_chapter(self.initial_chapter)

    def start_ollama_check(self) -> None:
        self.menu_error = None
        self.menu_state = "ai_checking"
        self.ollama_active = False
        self.ollama_models = []
        self.selected_model_idx = 0
        self._ollama_probe_id += 1
        probe_id = self._ollama_probe_id

        api_url = SYS_CONFIG["system"].get("llm_url")
        api_key = SYS_CONFIG["system"].get("llm_api_key")

        def worker() -> None:
            try:
                active, models = LLMBridge.list_available_models(
                    api_url=api_url,
                    api_key=api_key,
                    timeout=2.0,
                )
            except Exception as exc:
                logger.warning("Ollama-Modellprüfung fehlgeschlagen: %s", exc)
                active, models = False, []
            self.ollama_check_queue.put((probe_id, active, models))

        threading.Thread(target=worker, daemon=True).start()

    def _apply_ollama_check_result(self, active: bool, models: list[str]) -> None:
        self.ollama_active = active
        self.ollama_models = list(models)
        configured_model = str(SYS_CONFIG["system"].get("llm_model") or "")
        if configured_model and configured_model in self.ollama_models:
            self.selected_model_idx = self.ollama_models.index(configured_model)
        else:
            self.selected_model_idx = 0
        self.menu_state = "ai_setup"

    def open_load_menu(self) -> None:
        self.menu_error = None
        self.save_list = SystemHandler.list_saves()
        self.selected_save_idx = 0
        self.menu_state = "load_game"

    def load_selected_save(self, save_info: dict[str, Any]) -> None:
        filepath = str(save_info.get("filepath", ""))
        if not filepath or not Path(filepath).is_file():
            self.menu_error = Texts.LOAD_NOT_FOUND.format(
                filename=save_info.get("filename", "savegame.json")
            )
            return

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            self.menu_error = Texts.LOAD_CRITICAL_ERROR.format(error=exc)
            return

        if not isinstance(data, dict):
            self.menu_error = Texts.LOAD_PROCESS_ERROR
            return

        saved_chapter = (
            data.get("meta", {}).get("chapter")
            if isinstance(data.get("meta"), dict)
            else None
        )
        target_chapter = (
            StoryLoader.resolve_start_chapter(str(saved_chapter))
            if saved_chapter
            else self.initial_chapter
        )
        if not StoryLoader.load_chapter(target_chapter):
            target_chapter = self.initial_chapter

        self.load_game_chapter(target_chapter, run_initial_look=False)

        if self.game.deserialize_state(data):
            self.menu_error = None
            self.menu_state = None
            self.game.log("success", Texts.LOAD_SUCCESS)
            self.submit_command("look", echo=False)
        else:
            self.menu_error = Texts.LOAD_PROCESS_ERROR

    def _trigger_menu_action(self, action_id: str) -> None:
        if action_id == "mode_normal":
            self.start_normal_mode()
        elif action_id == "mode_ai":
            self.start_ollama_check()
        elif action_id == "mode_load":
            self.open_load_menu()
        elif action_id == "ai_retry":
            self.start_ollama_check()
        elif action_id == "ai_start":
            if self.ollama_active and self.ollama_models:
                self.start_ai_mode(self.ollama_models[self.selected_model_idx])
        elif action_id.startswith("model:"):
            idx = int(action_id.split(":", 1)[1])
            if 0 <= idx < len(self.ollama_models):
                self.selected_model_idx = idx
        elif action_id.startswith("save:"):
            idx = int(action_id.split(":", 1)[1])
            if 0 <= idx < len(self.save_list):
                self.selected_save_idx = idx
        elif action_id == "load_selected":
            if self.save_list and 0 <= self.selected_save_idx < len(self.save_list):
                self.load_selected_save(self.save_list[self.selected_save_idx])
        elif action_id == "back":
            self._ollama_probe_id += 1
            self.menu_error = None
            self.menu_state = "main"

    def handle_menu_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for action_id, rect in self.menu_item_rects:
                if rect.collidepoint(event.pos):
                    self._trigger_menu_action(action_id)
                    return
            return

        if event.type != pygame.KEYDOWN:
            return

        if self.menu_state == "main":
            if event.key == pygame.K_UP:
                self.menu_selected_idx = (self.menu_selected_idx - 1) % 3
            elif event.key == pygame.K_DOWN:
                self.menu_selected_idx = (self.menu_selected_idx + 1) % 3
            elif event.key in (pygame.K_1, pygame.K_KP1):
                self._trigger_menu_action("mode_normal")
            elif event.key in (pygame.K_2, pygame.K_KP2):
                self._trigger_menu_action("mode_ai")
            elif event.key in (pygame.K_3, pygame.K_KP3):
                self._trigger_menu_action("mode_load")
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                actions = ("mode_normal", "mode_ai", "mode_load")
                self._trigger_menu_action(actions[self.menu_selected_idx])

        elif self.menu_state == "ai_checking":
            if event.key == pygame.K_ESCAPE:
                self._trigger_menu_action("back")

        elif self.menu_state == "ai_setup":
            if event.key == pygame.K_ESCAPE:
                self._trigger_menu_action("back")
            elif self.ollama_active and self.ollama_models:
                if event.key == pygame.K_UP:
                    self.selected_model_idx = (self.selected_model_idx - 1) % len(
                        self.ollama_models
                    )
                elif event.key == pygame.K_DOWN:
                    self.selected_model_idx = (self.selected_model_idx + 1) % len(
                        self.ollama_models
                    )
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self._trigger_menu_action("ai_start")
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                self._trigger_menu_action("ai_retry")

        elif self.menu_state == "load_game":
            if event.key == pygame.K_ESCAPE:
                self._trigger_menu_action("back")
            elif self.save_list:
                if event.key == pygame.K_UP:
                    self.selected_save_idx = (self.selected_save_idx - 1) % len(
                        self.save_list
                    )
                elif event.key == pygame.K_DOWN:
                    self.selected_save_idx = (self.selected_save_idx + 1) % len(
                        self.save_list
                    )
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self._trigger_menu_action("load_selected")

    def _draw_menu_button(
        self,
        rect: pygame.Rect,
        title: str,
        subtitle: str | None,
        selected: bool,
        hovered: bool,
        accent: tuple[int, int, int] | None = None,
    ) -> None:
        accent_col = accent or theme.COLOR_ACCENT
        bg_col = (
            (
                min(255, theme.COLOR_PANEL_BG[0] + 18),
                min(255, theme.COLOR_PANEL_BG[1] + 22),
                min(255, theme.COLOR_PANEL_BG[2] + 30),
            )
            if (selected or hovered)
            else theme.COLOR_PANEL_BG
        )
        border_col = accent_col if selected else (theme.COLOR_ACCENT_DIM if hovered else theme.COLOR_UI_BORDER)
        pygame.draw.rect(self.screen, bg_col, rect, border_radius=6)
        pygame.draw.rect(self.screen, border_col, rect, 2 if selected else 1, border_radius=6)

        prefix = "> " if selected else "  "
        title_col = accent_col if selected else theme.COLOR_TEXT
        surf_title = self.font_med.render(f"{prefix}{title}", True, title_col)
        if subtitle:
            self.screen.blit(surf_title, (rect.x + 16, rect.y + 10))
            surf_sub = self.font_sensor.render(subtitle, True, theme.COLOR_TEXT_DIM)
            self.screen.blit(surf_sub, (rect.x + 34, rect.y + 40))
        else:
            title_y = rect.y + (rect.height - surf_title.get_height()) // 2
            self.screen.blit(surf_title, (rect.x + 16, title_y))

    def draw_start_menu(self, w: int, h: int) -> None:
        self.menu_item_rects = []
        mouse_pos = pygame.mouse.get_pos()

        panel_w = min(680, max(420, w - 80))
        panel_h = min(560, max(400, h - 80))
        panel_x = (w - panel_w) // 2
        panel_y = (h - panel_h) // 2
        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)

        pygame.draw.rect(self.screen, theme.COLOR_PANEL_BG, panel_rect, border_radius=10)
        pygame.draw.rect(self.screen, theme.COLOR_UI_BORDER, panel_rect, 2, border_radius=10)

        title_text = f"{SYS_CONFIG['game'].get('title', 'Narratrix').upper()}  v6.0"
        surf_title = self.font_header.render(title_text, True, theme.COLOR_ACCENT)
        self.screen.blit(
            surf_title,
            (panel_x + (panel_w - surf_title.get_width()) // 2, panel_y + 24),
        )

        surf_sub = self.font_sensor.render(
            "Modulare Textadventure-Engine", True, theme.COLOR_TEXT_DIM
        )
        self.screen.blit(
            surf_sub,
            (panel_x + (panel_w - surf_sub.get_width()) // 2, panel_y + 64),
        )

        pygame.draw.line(
            self.screen,
            theme.COLOR_UI_BORDER,
            (panel_x + 28, panel_y + 94),
            (panel_x + panel_w - 28, panel_y + 94),
            1,
        )

        inner_x = panel_x + 36
        inner_w = panel_w - 72
        cur_y = panel_y + 114

        if self.menu_state == "main":
            prompt = self.font_log.render("Wähle deinen Spielmodus:", True, theme.COLOR_TEXT)
            self.screen.blit(prompt, (inner_x, cur_y))
            cur_y += 38

            options = [
                (
                    "mode_normal",
                    "[1] Normaler Modus",
                    "Klassisches Textadventure mit deterministischen Dialogen",
                ),
                (
                    "mode_ai",
                    "[2] KI Modus (Ollama)",
                    "Dynamische NPC-Dialoge über lokalen Ollama-Server",
                ),
                (
                    "mode_load",
                    "[3] Spiel laden",
                    "Gespeicherten Spielstand aus saves/ fortsetzen",
                ),
            ]
            for idx, (action_id, label, desc) in enumerate(options):
                btn_rect = pygame.Rect(inner_x, cur_y, inner_w, 72)
                hovered = btn_rect.collidepoint(mouse_pos)
                self._draw_menu_button(
                    btn_rect,
                    label,
                    desc,
                    selected=(idx == self.menu_selected_idx),
                    hovered=hovered,
                )
                self.menu_item_rects.append((action_id, btn_rect))
                cur_y += 88

            hint = self.font_sensor.render(
                "Pfeiltasten / [1-3] / Maus zum Auswählen  •  Enter zum Starten",
                True,
                theme.COLOR_TEXT_DIM,
            )
            self.screen.blit(
                hint,
                (panel_x + (panel_w - hint.get_width()) // 2, panel_rect.bottom - 34),
            )

        elif self.menu_state == "ai_checking":
            url = LLMBridge.get_api_url(SYS_CONFIG["system"].get("llm_url"))
            status = self.font_med.render(
                "Prüfe Ollama-Server und verfügbare Modelle...",
                True,
                theme.COLOR_LOADING,
            )
            self.screen.blit(status, (inner_x, cur_y + 20))
            url_surf = self.font_sensor.render(f"Ziel: {url}", True, theme.COLOR_TEXT_DIM)
            self.screen.blit(url_surf, (inner_x, cur_y + 56))

            center_x = panel_x + panel_w // 2
            center_y = cur_y + 130
            angle = (self.cursor_blink * theme.CURSOR_BLINK_SPEED) % 360
            end_x = center_x + 18 * math.cos(math.radians(angle))
            end_y = center_y + 18 * math.sin(math.radians(angle))
            pygame.draw.circle(self.screen, theme.COLOR_LOADING, (center_x, center_y), 18, 2)
            pygame.draw.line(
                self.screen, theme.COLOR_LOADING, (center_x, center_y), (end_x, end_y), 2
            )

            back_rect = pygame.Rect(inner_x, panel_rect.bottom - 68, 160, 42)
            self._draw_menu_button(
                back_rect,
                "Abbrechen",
                None,
                selected=False,
                hovered=back_rect.collidepoint(mouse_pos),
            )
            self.menu_item_rects.append(("back", back_rect))

        elif self.menu_state == "ai_setup":
            url = LLMBridge.get_api_url(SYS_CONFIG["system"].get("llm_url"))
            status_col = theme.COLOR_ACCENT if self.ollama_active else theme.COLOR_ALERT
            status_label = (
                "● Ollama-Server aktiv"
                if self.ollama_active
                else "● Ollama-Server nicht erreichbar"
            )
            surf_status = self.font_med.render(status_label, True, status_col)
            self.screen.blit(surf_status, (inner_x, cur_y))
            cur_y += 30

            surf_url = self.font_sensor.render(f"Server: {url}", True, theme.COLOR_TEXT_DIM)
            self.screen.blit(surf_url, (inner_x, cur_y))
            cur_y += 28

            if self.ollama_active and self.ollama_models:
                configured = str(SYS_CONFIG["system"].get("llm_model") or "")
                lbl = self.font_log.render(
                    f"Verfügbare Modelle ({len(self.ollama_models)}):",
                    True,
                    theme.COLOR_TEXT,
                )
                self.screen.blit(lbl, (inner_x, cur_y))
                cur_y += 30

                max_visible = 5
                start_idx = max(
                    0,
                    min(
                        self.selected_model_idx - max_visible // 2,
                        len(self.ollama_models) - max_visible,
                    ),
                )
                visible_models = self.ollama_models[start_idx : start_idx + max_visible]
                for offset, model_name in enumerate(visible_models):
                    m_idx = start_idx + offset
                    suffix = "  (Standard)" if model_name == configured else ""
                    row_rect = pygame.Rect(inner_x, cur_y, inner_w, 42)
                    self._draw_menu_button(
                        row_rect,
                        f"{model_name}{suffix}",
                        None,
                        selected=(m_idx == self.selected_model_idx),
                        hovered=row_rect.collidepoint(mouse_pos),
                    )
                    self.menu_item_rects.append((f"model:{m_idx}", row_rect))
                    cur_y += 48

                btn_y = panel_rect.bottom - 68
                gap = 12
                start_w = max(140, int(inner_w * 0.40))
                retry_w = max(120, int(inner_w * 0.30))
                back_w = max(80, inner_w - start_w - retry_w - 2 * gap)
                start_rect = pygame.Rect(inner_x, btn_y, start_w, 44)
                retry_rect = pygame.Rect(start_rect.right + gap, btn_y, retry_w, 44)
                back_rect = pygame.Rect(retry_rect.right + gap, btn_y, back_w, 44)
                self._draw_menu_button(
                    start_rect,
                    "KI-Modus starten",
                    None,
                    selected=True,
                    hovered=start_rect.collidepoint(mouse_pos),
                )
                self._draw_menu_button(
                    retry_rect,
                    "Erneut prüfen",
                    None,
                    selected=False,
                    hovered=retry_rect.collidepoint(mouse_pos),
                )
                self._draw_menu_button(
                    back_rect,
                    "Zurück",
                    None,
                    selected=False,
                    hovered=back_rect.collidepoint(mouse_pos),
                )
                self.menu_item_rects.append(("ai_start", start_rect))
                self.menu_item_rects.append(("ai_retry", retry_rect))
                self.menu_item_rects.append(("back", back_rect))
            else:
                hint_msg = (
                    "Server aktiv, aber keine Modelle installiert (z. B. 'ollama pull gemma4:12b')."
                    if self.ollama_active
                    else "Bitte Ollama starten (z. B. 'ollama serve') oder im normalen Modus spielen."
                )
                surf_hint = self.font_log.render(hint_msg[:62], True, theme.COLOR_TEXT)
                self.screen.blit(surf_hint, (inner_x, cur_y + 12))
                if len(hint_msg) > 62:
                    surf_hint2 = self.font_log.render(hint_msg[62:], True, theme.COLOR_TEXT)
                    self.screen.blit(surf_hint2, (inner_x, cur_y + 36))

                btn_y = panel_rect.bottom - 68
                gap = 12
                retry_w = max(120, int(inner_w * 0.32))
                normal_w = max(140, int(inner_w * 0.38))
                back_w = max(80, inner_w - retry_w - normal_w - 2 * gap)
                retry_rect = pygame.Rect(inner_x, btn_y, retry_w, 44)
                normal_rect = pygame.Rect(retry_rect.right + gap, btn_y, normal_w, 44)
                back_rect = pygame.Rect(normal_rect.right + gap, btn_y, back_w, 44)
                self._draw_menu_button(
                    retry_rect,
                    "Erneut prüfen",
                    None,
                    selected=True,
                    hovered=retry_rect.collidepoint(mouse_pos),
                    accent=theme.COLOR_LOADING,
                )
                self._draw_menu_button(
                    normal_rect,
                    "Normaler Modus",
                    None,
                    selected=False,
                    hovered=normal_rect.collidepoint(mouse_pos),
                )
                self._draw_menu_button(
                    back_rect,
                    "Zurück",
                    None,
                    selected=False,
                    hovered=back_rect.collidepoint(mouse_pos),
                )
                self.menu_item_rects.append(("ai_retry", retry_rect))
                self.menu_item_rects.append(("mode_normal", normal_rect))
                self.menu_item_rects.append(("back", back_rect))

        elif self.menu_state == "load_game":
            lbl = self.font_log.render("Gespeicherte Spielstände:", True, theme.COLOR_TEXT)
            self.screen.blit(lbl, (inner_x, cur_y))
            cur_y += 34

            if self.save_list:
                max_visible = 4
                start_idx = max(
                    0,
                    min(
                        self.selected_save_idx - max_visible // 2,
                        len(self.save_list) - max_visible,
                    ),
                )
                visible_saves = self.save_list[start_idx : start_idx + max_visible]
                for offset, save_info in enumerate(visible_saves):
                    s_idx = start_idx + offset
                    ts = datetime.fromtimestamp(float(save_info.get("mtime", 0))).strftime(
                        "%Y-%m-%d %H:%M"
                    )
                    chap = save_info.get("chapter") or "?"
                    loc = save_info.get("location") or "?"
                    sub = f"Kapitel: {chap}  •  Ort: {loc}  •  {ts}"
                    row_rect = pygame.Rect(inner_x, cur_y, inner_w, 64)
                    self._draw_menu_button(
                        row_rect,
                        str(save_info.get("filename", "savegame.json")),
                        sub,
                        selected=(s_idx == self.selected_save_idx),
                        hovered=row_rect.collidepoint(mouse_pos),
                    )
                    self.menu_item_rects.append((f"save:{s_idx}", row_rect))
                    cur_y += 72

                if self.menu_error:
                    err_surf = self.font_sensor.render(
                        self.menu_error[:80], True, theme.COLOR_ALERT
                    )
                    self.screen.blit(err_surf, (inner_x, panel_rect.bottom - 94))

                btn_y = panel_rect.bottom - 68
                load_rect = pygame.Rect(inner_x, btn_y, 240, 44)
                back_rect = pygame.Rect(inner_x + 256, btn_y, 180, 44)
                self._draw_menu_button(
                    load_rect,
                    "Spielstand laden",
                    None,
                    selected=True,
                    hovered=load_rect.collidepoint(mouse_pos),
                )
                self._draw_menu_button(
                    back_rect,
                    "Zurück",
                    None,
                    selected=False,
                    hovered=back_rect.collidepoint(mouse_pos),
                )
                self.menu_item_rects.append(("load_selected", load_rect))
                self.menu_item_rects.append(("back", back_rect))
            else:
                empty_surf = self.font_log.render(
                    "Keine Spielstände im Ordner 'saves/' gefunden.",
                    True,
                    theme.COLOR_TEXT_DIM,
                )
                self.screen.blit(empty_surf, (inner_x, cur_y + 16))
                back_rect = pygame.Rect(inner_x, panel_rect.bottom - 68, 180, 44)
                self._draw_menu_button(
                    back_rect,
                    "Zurück",
                    None,
                    selected=True,
                    hovered=back_rect.collidepoint(mouse_pos),
                )
                self.menu_item_rects.append(("back", back_rect))


def parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Narratrix Engine 6.0")
    parser.add_argument(
        "--module",
        help="Spielmodul-ID aus data/modules/<id>/module.py (z. B. deep_zero oder test_lab)",
    )
    parser.add_argument(
        "--chapter",
        help="Direkter Kapitel-Importpfad oder JSON-Datei",
    )
    parser.add_argument(
        "--list-modules",
        action="store_true",
        help="Alle verfügbaren Spielmodule auflisten und beenden",
    )
    parser.add_argument(
        "--ui-mode",
        choices=["classic", "cinematic"],
        default=None,
        help="UI-Layout-Modus ('classic' oder 'cinematic')",
    )
    parser.add_argument(
        "--cinematic",
        action="store_true",
        help="Startet im Cinematic-UI-Modus (50%% Text links, 50%% Grafik rechts)",
    )
    parser.add_argument(
        "--no-venv",
        action="store_true",
        help="Überspringt die automatische .venv-Aktivierung/-Erstellung",
    )
    parser.add_argument(
        "--cli",
        "--debug-cli",
        dest="cli",
        action="store_true",
        help="Startet den headless Terminal-Debug-Modus (tools.cli_debug) ohne Pygame",
    )
    parser.add_argument(
        "--web",
        dest="web",
        action="store_true",
        help="Startet die Headless-JSON/WebSocket-Bridge inkl. Web-Frontend (tools.web_bridge)",
    )
    reserved_flags = {
        "--module",
        "--chapter",
        "--list-modules",
        "--ui-mode",
        "--cinematic",
        "--no-venv",
        "--cli",
        "--debug-cli",
        "--web",
        "--help",
        "-h",
    }
    for mod_id, cfg in StoryLoader.discover_modules().items():
        candidates = [
            f"--{mod_id}",
            f"--{mod_id.replace('_', '-')}",
            f"--{mod_id.replace('_', '')}",
        ]
        flags: list[str] = []
        for flag in candidates:
            if flag not in reserved_flags and flag not in flags:
                flags.append(flag)
                reserved_flags.add(flag)
        if flags:
            parser.add_argument(
                *flags,
                dest="module",
                action="store_const",
                const=mod_id,
                help=f"Modul '{cfg.get('title', mod_id)}' starten",
            )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(
        level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s"
    )
    args = parse_cli_args(argv)
    if args.list_modules:
        modules = StoryLoader.discover_modules()
        for mod_id, cfg in modules.items():
            logger.info("%s: %s (%s)", mod_id, cfg.get("title", mod_id), cfg.get("start_chapter"))
        return

    ui_mode = "cinematic" if args.cinematic else args.ui_mode
    gui = GameGUI(module_id=args.module, start_chapter=args.chapter, ui_mode=ui_mode)
    gui.run()


if __name__ == "__main__":
    main()

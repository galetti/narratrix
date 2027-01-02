from __future__ import annotations

import copy
import difflib
import json
import logging
import os
import re
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

import engine.theme as theme
from engine.action_dispatcher import ActionDispatcher
from engine.game_state import GameState
from engine.handlers.system import SystemHandler
from engine.llm_bridge import LLMBridge
from engine.parser.rule_based import RuleBasedParser
from engine.parser.spacy_parser import SpacyParser
from engine.schema import GameSnapshot
from engine.story_loader import StoryLoader
from engine.strings import Texts
from engine.ui.assets import AssetLoader
from engine.ui.config import PROJECT_ROOT, load_system_config
from engine.ui.minimap import build_minimap_layout

logger = logging.getLogger(__name__)

_SAFE_ASSET_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_ALLOWED_ASSET_EXTS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp"})
ListenerCallback = Callable[[dict[str, Any]], None]


class NarratrixSession:
    """Transport-agnostic headless session wrapping one Narratrix GameState."""

    def __init__(
        self,
        session_id: str,
        target: str,
        *,
        parser_mode: str = "AUTO",
        llm_enabled: bool | None = None,
        llm_model: str | None = None,
        ui_mode: str | None = None,
        show_affordances: bool | None = None,
        show_quest_hud: bool | None = None,
        sys_config: dict[str, dict[str, Any]] | None = None,
        autosave_enabled: bool = False,
        autosave_dir: str | None = None,
        autosave_interval: int = 10,
    ) -> None:
        self.session_id: str = session_id
        self.initial_target: str = target
        self.sys_config: dict[str, dict[str, Any]] = (
            copy.deepcopy(sys_config) if sys_config is not None else load_system_config()
        )
        self.requested_parser_mode: str = str(parser_mode or "AUTO").upper()
        self.llm_enabled_override: bool | None = llm_enabled
        self.llm_model_override: str | None = llm_model
        self._explicit_ui_mode: str | None = (
            "cinematic" if str(ui_mode).lower() == "cinematic" else (
                "classic" if ui_mode is not None else None
            )
        )
        self.ui_mode: str = self._explicit_ui_mode or str(
            self.sys_config.get("system", {}).get("ui_mode", "classic")
        ).lower()
        self.show_affordances: bool = (
            bool(show_affordances)
            if show_affordances is not None
            else bool(self.sys_config.get("system", {}).get("show_affordances", True))
        )
        self.show_quest_hud: bool = (
            bool(show_quest_hud)
            if show_quest_hud is not None
            else bool(self.sys_config.get("system", {}).get("show_quest_hud", False))
        )

        self.module_id: str | None = None
        self.chapter_source: str = StoryLoader.resolve_start_chapter(target)
        self.asset_loader: AssetLoader = AssetLoader(
            base_dir=None,
            fallback_dir=PROJECT_ROOT / "data" / "assets" / "images",
        )
        self.theme_palette: dict[str, Any] = theme.theme_to_web_palette("default")
        self.busy: bool = False
        self.version: int = 0
        self._last_command: str = ""
        self._cancelled_seq: int = 0
        self.autosave_enabled: bool = bool(autosave_enabled)
        self.autosave_dir: str | None = autosave_dir
        self.autosave_interval: int = max(0, int(autosave_interval))
        self._turns_since_autosave: int = 0
        self.created_at: float = time.monotonic()
        self.last_activity: float = self.created_at
        self._cmd_lock: threading.Lock = threading.Lock()
        self._listeners_lock: threading.Lock = threading.Lock()
        self._listeners: dict[str, ListenerCallback] = {}

        self.game: GameState
        self.parser: RuleBasedParser | SpacyParser
        self._load_chapter_unlocked(self.chapter_source, run_initial_look=True)

    def _build_parser(self, game: GameState) -> RuleBasedParser | SpacyParser:
        mode = self.requested_parser_mode
        if mode == "AUTO":
            mode = str(self.sys_config.get("system", {}).get("parser_mode", "SPACY")).upper()
        if mode == "SPACY":
            spacy_parser = SpacyParser(game)
            if spacy_parser.available:
                return spacy_parser
        return RuleBasedParser(game)

    def _load_chapter_unlocked(
        self,
        chapter_source: str,
        transfer_state: dict[str, Any] | None = None,
        *,
        run_initial_look: bool = True,
    ) -> dict[str, Any]:
        new_config = StoryLoader.load_chapter(chapter_source, raise_on_error=True)
        if not new_config:
            raise ValueError(
                Texts.ERR_BRIDGE_CHAPTER_LOAD_FAILED.format(chapter=chapter_source)
            )

        sys_sec = self.sys_config.get("system", {})
        game_sec = self.sys_config.get("game", {})

        use_llm = (
            self.llm_enabled_override
            if self.llm_enabled_override is not None
            else bool(sys_sec.get("llm_enabled", False))
        )
        new_config["use_llm_dialogue"] = use_llm
        new_config["language"] = str(game_sec.get("language", new_config.get("language", "de")))
        new_config["show_knowledge_notifications"] = bool(
            sys_sec.get(
                "show_knowledge_notifications",
                game_sec.get("show_knowledge_notifications", False),
            )
        )
        default_ui = str(sys_sec.get("ui_mode", "classic")).lower()
        if not new_config.get("ui_mode"):
            new_config["ui_mode"] = default_ui
        new_config["llm_url"] = sys_sec.get("llm_url")
        new_config["llm_model"] = (
            self.llm_model_override if self.llm_model_override else sys_sec.get("llm_model")
        )
        new_config["llm_api_key"] = sys_sec.get("llm_api_key")
        new_config["llm_fallback_url"] = sys_sec.get("llm_fallback_url")
        new_config["llm_fallback_model"] = sys_sec.get("llm_fallback_model")
        new_config["llm_fallback_api_key"] = sys_sec.get("llm_fallback_api_key")
        new_config["llm_providers"] = sys_sec.get("llm_providers")

        self.game = GameState(new_config, transfer_state=transfer_state)
        self.chapter_source = chapter_source
        self.module_id = (
            str(new_config["module_id"]) if new_config.get("module_id") else None
        )
        if self._explicit_ui_mode is not None:
            self.ui_mode = self._explicit_ui_mode
        else:
            raw_mode = str(new_config.get("ui_mode") or default_ui).lower()
            self.ui_mode = "cinematic" if raw_mode == "cinematic" else "classic"

        self.asset_loader.set_base_dir(new_config.get("asset_dir"))
        self.theme_palette = theme.theme_to_web_palette(new_config.get("theme") or "default")
        self.parser = self._build_parser(self.game)

        if run_initial_look:
            ActionDispatcher.dispatch(self.game, "look", [])

        self.last_activity = time.monotonic()
        self.version += 1
        return self.get_payload()

    def load_chapter(
        self,
        chapter_source: str,
        transfer_state: dict[str, Any] | None = None,
        *,
        run_initial_look: bool = True,
    ) -> dict[str, Any]:
        """Load a chapter into this session and broadcast the updated snapshot."""
        with self._cmd_lock:
            payload = self._load_chapter_unlocked(
                chapter_source,
                transfer_state=transfer_state,
                run_initial_look=run_initial_look,
            )
        self._broadcast({"type": "snapshot", "session_id": self.session_id, "data": payload})
        return payload

    def execute_command(self, text: str, *, echo: bool = True) -> dict[str, Any]:
        """Execute one player input line thread-safely and return the new payload."""
        cleaned = str(text or "").strip()
        if not cleaned:
            return self.get_payload()

        self._broadcast(
            {
                "type": "busy",
                "session_id": self.session_id,
                "busy": True,
                "command": cleaned,
            }
        )
        with self._cmd_lock:
            self.busy = True
            self._last_command = cleaned
            try:
                was_game_over = False
                pre_turn_state: dict[str, Any] | None = None
                if self.autosave_enabled:
                    with self.game.lock:
                        was_game_over = bool(self.game.game_over)
                        pre_turn_state = self.game.serialize_state()

                if echo:
                    self.game.log("user", f"> {cleaned}")

                with self.game.lock:
                    in_dialogue = self.game.dialogue_active
                    in_disambiguation = bool(self.game.disambiguation)

                if in_dialogue:
                    ActionDispatcher.dialogue_step(self.game, cleaned)
                elif in_disambiguation:
                    ActionDispatcher.dispatch(self.game, "disambiguate", [cleaned])
                else:
                    self.parser.parse(cleaned)

                with self.game.lock:
                    pending = self.game.pending_chapter_load

                if pending:
                    transfer_state = self.game.export_transfer_state()
                    self._load_chapter_unlocked(
                        pending,
                        transfer_state=transfer_state,
                        run_initial_look=True,
                    )
                    if self.autosave_enabled:
                        self._turns_since_autosave = 0
                        SystemHandler.autosave(
                            self.game,
                            slot="autosave",
                            save_dir=self.autosave_dir,
                            announce=True,
                        )
                elif self.autosave_enabled:
                    if not was_game_over and self.game.game_over and pre_turn_state is not None:
                        SystemHandler.autosave(
                            self.game,
                            slot="autosave",
                            save_dir=self.autosave_dir,
                            state_data=pre_turn_state,
                            announce=False,
                        )
                    elif not self.game.game_over:
                        self._turns_since_autosave += 1
                        if (
                            self.autosave_interval > 0
                            and self._turns_since_autosave >= self.autosave_interval
                        ):
                            self._turns_since_autosave = 0
                            SystemHandler.autosave(
                                self.game,
                                slot="autosave",
                                save_dir=self.autosave_dir,
                                announce=False,
                            )
            finally:
                self.busy = False
                self.last_activity = time.monotonic()
                self.version += 1
                payload = self.get_payload()

        self._broadcast({"type": "snapshot", "session_id": self.session_id, "data": payload})
        return payload

    def update_settings(
        self,
        *,
        ui_mode: str | None = None,
        show_affordances: bool | None = None,
        show_quest_hud: bool | None = None,
        llm_enabled: bool | None = None,
        llm_model: str | None = None,
    ) -> dict[str, Any]:
        """Update session presentation preferences and broadcast the new snapshot."""
        with self._cmd_lock:
            if ui_mode is not None:
                normalized = "cinematic" if str(ui_mode).lower() == "cinematic" else "classic"
                self._explicit_ui_mode = normalized
                self.ui_mode = normalized
            if show_affordances is not None:
                self.show_affordances = bool(show_affordances)
            if show_quest_hud is not None:
                self.show_quest_hud = bool(show_quest_hud)
            if llm_enabled is not None:
                enabled_bool = bool(llm_enabled)
                self.llm_enabled_override = enabled_bool
                with self.game.lock:
                    self.game.config["use_llm_dialogue"] = enabled_bool
            if isinstance(llm_model, str) and llm_model.strip():
                cleaned_model = llm_model.strip()
                self.llm_model_override = cleaned_model
                with self.game.lock:
                    self.game.config["llm_model"] = cleaned_model
            self.last_activity = time.monotonic()
            self.version += 1
            payload = self.get_payload()

        self._broadcast({"type": "snapshot", "session_id": self.session_id, "data": payload})
        return payload

    def save_game(self, slot: str = "savegame") -> dict[str, Any]:
        """Save the current session state into the named slot."""
        with self._cmd_lock:
            with self.game.lock:
                SystemHandler.save(self.game, [slot] if slot else [])
            self.last_activity = time.monotonic()
            self.version += 1
            payload = self.get_payload()

        self._broadcast({"type": "snapshot", "session_id": self.session_id, "data": payload})
        return payload

    def load_game(self, slot: str = "savegame") -> dict[str, Any]:
        """Load a savegame slot, switching chapters automatically if required."""
        with self._cmd_lock:
            try:
                filename = SystemHandler._save_filename([slot] if slot else [])
            except ValueError:
                filename = ""

            if filename:
                filepath = os.path.join(SystemHandler.get_save_dir(), filename)
                if os.path.isfile(filepath):
                    try:
                        with open(filepath, encoding="utf-8") as handle:
                            raw_data = json.load(handle)
                        if isinstance(raw_data, dict):
                            meta = raw_data.get("meta")
                            saved_chapter = (
                                meta.get("chapter") if isinstance(meta, dict) else None
                            )
                            if (
                                isinstance(saved_chapter, str)
                                and saved_chapter
                                and saved_chapter != self.chapter_source
                            ):
                                self._load_chapter_unlocked(
                                    saved_chapter, run_initial_look=False
                                )
                    except (OSError, json.JSONDecodeError, ValueError, TypeError):
                        pass

            with self.game.lock:
                SystemHandler.load(self.game, [slot] if slot else [])

            self.last_activity = time.monotonic()
            self.version += 1
            payload = self.get_payload()

        self._broadcast({"type": "snapshot", "session_id": self.session_id, "data": payload})
        return payload

    def restart(self) -> dict[str, Any]:
        """Restart the session cleanly from its initial module/chapter target."""
        start_chapter = StoryLoader.resolve_start_chapter(self.initial_target)
        return self.load_chapter(start_chapter, transfer_state=None, run_initial_look=True)

    def resolve_asset_file(self, img_id: str) -> Path | None:
        """Resolve a validated image asset path strictly inside configured asset roots."""
        if not img_id or not isinstance(img_id, str):
            return None
        cleaned = img_id.strip()
        if (
            not _SAFE_ASSET_RE.fullmatch(cleaned)
            or ".." in cleaned
            or cleaned.startswith(".")
        ):
            return None

        candidate = self.asset_loader._find_image_path(cleaned)
        if candidate is None:
            return None
        try:
            resolved = candidate.resolve()
        except OSError:
            return None
        if not resolved.is_file() or resolved.suffix.lower() not in _ALLOWED_ASSET_EXTS:
            return None

        allowed_roots = [self.asset_loader.base_path]
        if self.asset_loader.fallback_path is not None:
            allowed_roots.append(self.asset_loader.fallback_path)
        for root in allowed_roots:
            try:
                if resolved.is_relative_to(root.resolve()):
                    return resolved
            except OSError:
                continue
        return None

    def _asset_url_if_available(self, img_id: Any) -> str | None:
        if not isinstance(img_id, str) or not img_id or img_id == "???":
            return None
        if self.resolve_asset_file(img_id) is None:
            return None
        return f"/api/sessions/{quote(self.session_id, safe='')}/assets/{quote(img_id, safe='')}"

    def cancel_pending(self) -> dict[str, Any]:
        """Invalidate any in-flight LLM dialogue reply and clear busy state."""
        with self.game.lock:
            self.game.dialogue_system._session_seq += 1
        self._cancelled_seq += 1
        self.busy = False
        self._broadcast(
            {
                "type": "busy",
                "session_id": self.session_id,
                "busy": False,
                "cancelled": True,
            }
        )
        return {
            "cancelled": True,
            "busy": False,
            "session_id": self.session_id,
        }

    def _build_recovery_hints(
        self, snap_dict: dict[str, Any]
    ) -> list[dict[str, str]]:
        if snap_dict.get("game_over"):
            return []
        logs = snap_dict.get("logs", []) or []
        last_user_idx = -1
        for idx, entry in enumerate(logs):
            if isinstance(entry, dict) and entry.get("type") == "user":
                last_user_idx = idx
        turn_logs = logs[last_user_idx + 1 :] if last_user_idx >= 0 else logs
        has_error = any(
            isinstance(entry, dict) and entry.get("type") == "error"
            for entry in turn_logs
        )
        if not has_error:
            return []

        hints: list[dict[str, str]] = []
        seen_cmds: set[str] = set()

        def _add_hint(label: str, command: str) -> None:
            cleaned_cmd = command.strip()
            if not cleaned_cmd:
                return
            key = cleaned_cmd.lower()
            if key in seen_cmds or len(hints) >= 4:
                return
            seen_cmds.add(key)
            hints.append({"label": label, "command": cleaned_cmd})

        parts = self._last_command.strip().split()
        if parts:
            first_word = parts[0].lower()
            rest = " ".join(parts[1:])
            matches = difflib.get_close_matches(
                first_word,
                list(Texts.AUTOCOMPLETE_CORE_VERBS),
                n=2,
                cutoff=0.6,
            )
            for match in matches:
                if match.lower() != first_word:
                    rebuilt = f"{match} {rest}".strip()
                    _add_hint(Texts.RECOVERY_PREFIX_TRY.format(cmd=rebuilt), rebuilt)

        if snap_dict.get("dialogue_active"):
            _add_hint(Texts.AFFORDANCE_LABEL_NOTES, Texts.AFFORDANCE_CMD_NOTES)
            _add_hint(
                Texts.AFFORDANCE_LABEL_END_DIALOGUE,
                Texts.AFFORDANCE_CMD_END_DIALOGUE,
            )
        else:
            _add_hint(Texts.AFFORDANCE_LABEL_LOOK, Texts.AFFORDANCE_CMD_LOOK)
            _add_hint(Texts.RECOVERY_LABEL_HELP, Texts.RECOVERY_CMD_HELP)

        return hints

    def _build_notebook_payload(self) -> dict[str, Any]:
        with self.game.lock:
            notes_map = self.game.config.get("knowledge_notes", {})
            notes: list[dict[str, str]] = []
            if isinstance(notes_map, dict):
                for fact_id, text in notes_map.items():
                    if (
                        fact_id in self.game.knowledge
                        and isinstance(text, str)
                        and text.strip()
                    ):
                        notes.append(
                            {
                                "id": str(fact_id),
                                "text": self.game.render_text(text.strip()),
                            }
                        )
            quests = {
                "active": copy.deepcopy(self.game.quests.get_active_quests()),
                "completed": list(self.game.quests.get_completed_quests()),
                "failed": list(self.game.quests.get_failed_quests()),
            }
        return {"notes": notes, "quests": quests}

    def _build_autocomplete_payload(
        self, snap_dict: dict[str, Any]
    ) -> dict[str, list[str]]:
        verbs_set: set[str] = set(Texts.AUTOCOMPLETE_CORE_VERBS)
        vocab = self.game.config.get("vocabulary", {})
        if isinstance(vocab, dict):
            verb_map = vocab.get("verbs", {})
            if isinstance(verb_map, dict):
                for synonyms in verb_map.values():
                    if isinstance(synonyms, list):
                        for syn in synonyms:
                            if isinstance(syn, str) and syn.strip():
                                verbs_set.add(syn.strip().lower())

        entities: list[str] = []
        seen: set[str] = set()

        def _add_entity(raw: Any) -> None:
            if not isinstance(raw, str):
                return
            cleaned = raw.strip()
            if not cleaned:
                return
            key = cleaned.lower()
            if key not in seen:
                seen.add(key)
                entities.append(cleaned)

        for exit_dir in snap_dict.get("exits", []) or []:
            if isinstance(exit_dir, str):
                _add_entity(Texts.AUTOCOMPLETE_DIR_MAP.get(exit_dir.strip().lower(), exit_dir))
        for npc_name in snap_dict.get("present_npcs", []) or []:
            _add_entity(npc_name)
        inv_table = snap_dict.get("inventory_table")
        if isinstance(inv_table, dict):
            for row in inv_table.get("rows", []) or []:
                if isinstance(row, dict):
                    _add_entity(row.get("raw_name") or row.get("name"))
        aff = snap_dict.get("affordances")
        if isinstance(aff, dict):
            for chip in aff.get("chips", []) or []:
                if (
                    isinstance(chip, dict)
                    and chip.get("kind") in {"object", "npc", "portal"}
                ):
                    _add_entity(chip.get("insert_text"))

        return {"verbs": sorted(verbs_set), "entities": entities}

    def get_payload(self, *, since_log_index: int | None = None) -> dict[str, Any]:
        """Build a complete JSON-serializable state payload for HTTP/WebSocket clients."""
        snap: GameSnapshot = self.game.get_snapshot()
        snap_dict: dict[str, Any] = copy.deepcopy(dict(snap))

        if not self.show_affordances:
            snap_dict["affordances"] = {"enabled": False, "mode": "explore", "chips": []}

        all_logs = snap_dict.get("logs", [])
        log_total = len(all_logs)
        log_offset = 0
        if since_log_index is not None:
            clamped = max(0, min(log_total, int(since_log_index)))
            snap_dict["logs"] = all_logs[clamped:]
            log_offset = clamped

        minimap_layout: dict[str, Any] | None = None
        if snap_dict.get("minimap_enabled"):
            minimap_layout = build_minimap_layout(snap_dict.get("minimap_data", {}))

        room_img_url = self._asset_url_if_available(snap_dict.get("room_img"))
        room_img_fallback_url = self._asset_url_if_available(
            snap_dict.get("room_img_fallback")
        )
        dialogue_img_url = self._asset_url_if_available(snap_dict.get("dialogue_img"))
        npc_urls: list[str] = []
        for npc_img in snap_dict.get("present_npc_imgs", []) or []:
            resolved_url = self._asset_url_if_available(npc_img)
            if resolved_url is not None:
                npc_urls.append(resolved_url)

        meta = self.game.config.get("meta", {})
        chapter_title = str(meta.get("title") or self.module_id or self.chapter_source)
        return {
            "session_id": self.session_id,
            "version": self.version,
            "busy": self.busy,
            "can_undo": self.game.can_undo(),
            "module_id": self.module_id,
            "chapter": self.chapter_source,
            "chapter_title": chapter_title,
            "ui_mode": self.ui_mode,
            "show_affordances": self.show_affordances,
            "show_quest_hud": self.show_quest_hud,
            "theme": copy.deepcopy(self.theme_palette),
            "snapshot": snap_dict,
            "minimap_layout": minimap_layout,
            "media": {
                "room_img_url": room_img_url,
                "room_img_fallback_url": room_img_fallback_url,
                "dialogue_img_url": dialogue_img_url,
                "present_npc_img_urls": npc_urls,
            },
            "capabilities": {
                "llm_enabled": bool(self.game.config.get("use_llm_dialogue", False)),
                "llm_model": str(self.game.config.get("llm_model") or ""),
                "parser": type(self.parser).__name__,
                "language": str(self.game.config.get("language", "de")),
            },
            "log_total": log_total,
            "log_offset": log_offset,
            "notebook": self._build_notebook_payload(),
            "autocomplete": self._build_autocomplete_payload(snap_dict),
            "recovery_hints": self._build_recovery_hints(snap_dict),
        }

    def subscribe(self, listener_id: str, callback: ListenerCallback) -> None:
        with self._listeners_lock:
            self._listeners[listener_id] = callback

    def unsubscribe(self, listener_id: str) -> None:
        with self._listeners_lock:
            self._listeners.pop(listener_id, None)

    def close(self) -> None:
        """Notify subscribers and release listener references on session teardown."""
        self._broadcast({"type": "closed", "session_id": self.session_id})
        with self._listeners_lock:
            self._listeners.clear()

    def _broadcast(self, event: dict[str, Any]) -> None:
        with self._listeners_lock:
            callbacks = list(self._listeners.values())
        for callback in callbacks:
            try:
                callback(event)
            except Exception as exc:  # noqa: BLE001 - isolate failing subscriber
                logger.debug("Bridge subscriber error: %s", exc)


class SessionManager:
    """Thread-safe registry for active headless NarratrixSession instances."""

    def __init__(
        self,
        *,
        max_sessions: int = 32,
        sys_config: dict[str, dict[str, Any]] | None = None,
        autosave_enabled: bool = False,
        autosave_dir: str | None = None,
        autosave_interval: int = 10,
    ) -> None:
        self.max_sessions: int = max(1, int(max_sessions))
        self.sys_config: dict[str, dict[str, Any]] = (
            copy.deepcopy(sys_config) if sys_config is not None else load_system_config()
        )
        self.autosave_enabled: bool = bool(autosave_enabled)
        self.autosave_dir: str | None = autosave_dir
        self.autosave_interval: int = max(0, int(autosave_interval))
        self._lock: threading.Lock = threading.Lock()
        self._sessions: dict[str, NarratrixSession] = {}
        self._pending_creations: int = 0

    def list_modules(self) -> dict[str, Any]:
        """Return discovered Narratrix modules plus the configured default module."""
        modules = StoryLoader.discover_modules()
        items: list[dict[str, Any]] = []
        for mod_id, cfg in modules.items():
            items.append(
                {
                    "id": mod_id,
                    "title": str(cfg.get("title") or mod_id),
                    "description": str(cfg.get("description") or ""),
                    "start_chapter": str(cfg.get("start_chapter") or ""),
                    "ui_mode": str(cfg.get("ui_mode") or "classic"),
                }
            )
        default_module = StoryLoader.get_default_module_id(
            self.sys_config.get("game", {}).get("default_module")
        )
        return {"default_module": default_module, "modules": items}

    def list_saves(self) -> list[dict[str, Any]]:
        """List available JSON savegames from disk."""
        return SystemHandler.list_saves()

    def list_llm_models(self) -> dict[str, Any]:
        """Query the configured LLM server for available models."""
        sys_sec = self.sys_config.get("system", {})
        llm_url = sys_sec.get("llm_url")
        llm_api_key = sys_sec.get("llm_api_key")
        default_model = str(sys_sec.get("llm_model") or "")
        active, models = LLMBridge.list_available_models(
            llm_url,
            api_key=llm_api_key,
            timeout=2.0,
        )
        return {
            "active": active,
            "models": models,
            "default_model": default_model,
        }

    def create_session(
        self,
        target: str | None = None,
        *,
        parser_mode: str = "AUTO",
        llm_enabled: bool | None = None,
        llm_model: str | None = None,
        ui_mode: str | None = None,
        show_affordances: bool | None = None,
        show_quest_hud: bool | None = None,
    ) -> NarratrixSession:
        """Create and register a new session, evicting the oldest idle session if full."""
        chosen_target = target or str(
            self.sys_config.get("game", {}).get("start_chapter")
            or StoryLoader.get_default_module_id(
                self.sys_config.get("game", {}).get("default_module")
            )
        )
        session_id = uuid.uuid4().hex[:12]
        evicted_sessions: list[NarratrixSession] = []
        with self._lock:
            while (
                len(self._sessions) + self._pending_creations >= self.max_sessions
                and self._sessions
            ):
                idle_ids = [sid for sid, sess in self._sessions.items() if not sess.busy]
                pool = idle_ids if idle_ids else list(self._sessions)
                oldest_id = min(pool, key=lambda sid: self._sessions[sid].last_activity)
                popped = self._sessions.pop(oldest_id, None)
                if popped is not None:
                    evicted_sessions.append(popped)
            self._pending_creations += 1

        for old_sess in evicted_sessions:
            old_sess.close()

        try:
            session = NarratrixSession(
                session_id=session_id,
                target=chosen_target,
                parser_mode=parser_mode,
                llm_enabled=llm_enabled,
                llm_model=llm_model,
                ui_mode=ui_mode,
                show_affordances=show_affordances,
                show_quest_hud=show_quest_hud,
                sys_config=self.sys_config,
                autosave_enabled=self.autosave_enabled,
                autosave_dir=self.autosave_dir,
                autosave_interval=self.autosave_interval,
            )
            with self._lock:
                self._sessions[session_id] = session
        finally:
            with self._lock:
                self._pending_creations = max(0, self._pending_creations - 1)
        return session

    def get_session(self, session_id: str) -> NarratrixSession | None:
        with self._lock:
            return self._sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            popped = self._sessions.pop(session_id, None)
        if popped is None:
            return False
        popped.close()
        return True

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "session_id": sid,
                    "module_id": sess.module_id,
                    "chapter": sess.chapter_source,
                    "version": sess.version,
                    "busy": sess.busy,
                }
                for sid, sess in self._sessions.items()
            ]

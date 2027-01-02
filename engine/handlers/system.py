from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from typing import TYPE_CHECKING, Any

from engine.constants import ATTR_NAME, STATE_SABOTAGED
from engine.strings import Texts

if TYPE_CHECKING:
    from engine.game_state import GameState

logger = logging.getLogger(__name__)


class SystemHandler:
    @staticmethod
    def get_save_dir() -> str:
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "saves"
        )

    @staticmethod
    def list_saves(save_dir: str | None = None) -> list[dict[str, Any]]:
        """List available JSON savegames sorted by modification time (newest first)."""
        target_dir = save_dir or SystemHandler.get_save_dir()
        if not os.path.isdir(target_dir):
            return []

        entries: list[tuple[float, dict[str, Any]]] = []
        for fname in os.listdir(target_dir):
            if not fname.lower().endswith(".json"):
                continue
            filepath = os.path.join(target_dir, fname)
            if not os.path.isfile(filepath):
                continue
            try:
                mtime = os.path.getmtime(filepath)
                with open(filepath, encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    continue
                raw_meta = data.get("meta")
                meta = raw_meta if isinstance(raw_meta, dict) else {}
                entries.append(
                    (
                        mtime,
                        {
                            "filename": fname,
                            "stem": fname[:-5],
                            "filepath": filepath,
                            "chapter": meta.get("chapter"),
                            "location": data.get("location", ""),
                            "time": int(data.get("time", 0)),
                            "mtime": mtime,
                        },
                    )
                )
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                continue

        entries.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in entries]

    _WINDOWS_RESERVED_STEMS: frozenset[str] = frozenset(
        {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }
    )

    @staticmethod
    def _save_filename(args: list[str]) -> str:
        stem = args[0] if args else "savegame"
        stem = stem[:-5] if stem.lower().endswith(".json") else stem
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", stem)
            or stem.upper() in SystemHandler._WINDOWS_RESERVED_STEMS
        ):
            raise ValueError(Texts.SAVE_INVALID_NAME)
        return f"{stem}.json"
    
    @staticmethod
    def save_state_data(
        data: dict[str, Any],
        slot: str = "savegame",
        *,
        save_dir: str | None = None,
    ) -> str:
        """Atomically write serialized game state JSON into the target save directory."""
        filename = SystemHandler._save_filename([slot] if slot else [])
        target_dir = save_dir or SystemHandler.get_save_dir()
        filepath = os.path.join(target_dir, filename)
        tmp_path: str | None = None
        try:
            os.makedirs(target_dir, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode='w',
                encoding='utf-8',
                dir=target_dir,
                prefix='.tmp_',
                suffix='.json',
                delete=False,
            ) as tmp_file:
                tmp_path = tmp_file.name
                json.dump(data, tmp_file, indent=4)
            os.replace(tmp_path, filepath)
            tmp_path = None
            return filename
        except Exception:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            raise

    @staticmethod
    def autosave(
        game: GameState,
        *,
        slot: str = "autosave",
        save_dir: str | None = None,
        state_data: dict[str, Any] | None = None,
        announce: bool = False,
    ) -> bool:
        """Persist a rolling checkpoint without interrupting gameplay on I/O errors."""
        try:
            payload = state_data if state_data is not None else game.serialize_state()
            SystemHandler.save_state_data(payload, slot=slot, save_dir=save_dir)
            if announce:
                game.log('info', Texts.AUTOSAVE_CHECKPOINT)
            return True
        except (OSError, TypeError, ValueError) as exc:
            logger.warning("Autosave fehlgeschlagen (%s): %s", slot, exc)
            return False

    @staticmethod
    def save(game: GameState, args: list[str]) -> None:
        """Speichert den aktuellen Spielstand."""
        slot = args[0] if args else "savegame"
        try:
            filename = SystemHandler.save_state_data(game.serialize_state(), slot=slot)
            game.log('success', Texts.SAVE_SUCCESS.format(filename=filename))
        except ValueError as exc:
            game.log('error', str(exc))
        except (OSError, TypeError) as e:
            logger.error(Texts.LOG_SAVE_FILE_ERROR, slot, e)
            game.log('error', Texts.SAVE_ERROR.format(error=e))

    @staticmethod
    def undo(game: GameState, args: list[str]) -> None:
        """Stellt den Zustand vor dem letzten Zug wieder her."""
        if game.pop_undo():
            game.log('info', Texts.UNDO_SUCCESS)
        else:
            game.log('info', Texts.UNDO_EMPTY)

    @staticmethod
    def again(game: GameState, args: list[str]) -> None:
        """Wiederholt den letzten Spielerbefehl (Fallback bei direktem Dispatch)."""
        if game._in_again_execution or not game.last_command:
            game.log('info', Texts.AGAIN_EMPTY)
            return
        from engine.parser.rule_based import RuleBasedParser

        prev_cmd = game.last_command
        game._in_again_execution = True
        try:
            RuleBasedParser(game).parse(prev_cmd)
        finally:
            game._in_again_execution = False

    @staticmethod
    def load(game: GameState, args: list[str]) -> None:
        """Lädt einen Spielstand."""
        try:
            filename = SystemHandler._save_filename(args)
        except ValueError as exc:
            return game.log('error', str(exc))
        
        save_dir = SystemHandler.get_save_dir()
        filepath = os.path.join(save_dir, filename)
        
        if not os.path.exists(filepath):
            return game.log('error', Texts.LOAD_NOT_FOUND.format(filename=filename))
            
        try:
            with open(filepath, encoding='utf-8') as f:
                data = json.load(f)
            
            if not isinstance(data, dict):
                game.log('error', Texts.LOAD_PROCESS_ERROR)
                return

            success = game.deserialize_state(data)
            if success:
                game.log('success', Texts.LOAD_SUCCESS)
                from engine.handlers.exploration import ExplorationHandler
                ExplorationHandler.look(game, [])
            else:
                game.log('error', Texts.LOAD_PROCESS_ERROR)
                
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as e:
            logger.error(Texts.LOG_LOAD_CRITICAL_ERROR, filename, e)
            game.log('error', Texts.LOAD_CRITICAL_ERROR.format(error=e))

    @staticmethod
    def help(game: GameState, args: list[str]) -> None:
        """Zeigt verfügbare Befehle."""
        game.log('info', Texts.HELP_TEXT)

    @staticmethod
    def oracle(game: GameState, args: list[str]) -> None:
        """Debug / Story Helper Tool: Zeigt interne Zustände an."""
        if game.config.get("settings", {}).get("allow_oracle", True) is False:
            game.log('info', Texts.ORACLE_DISABLED)
            return
        game.log('info', Texts.ORACLE_HEADER)
        game.log('info', Texts.ORACLE_TIME_STABILITY.format(time=game.time, stability=game.stability))
        
        # Quest Status
        active_quests = game.quests.get_active_quests()
        if active_quests:
            game.log('info', Texts.ORACLE_ACTIVE_QUESTS.format(count=len(active_quests)))
        else:
            game.log('info', Texts.ORACLE_NO_ACTIVE_QUESTS)

        pending_count = 0
        if hasattr(game, 'events'):
            for e in game.events.events:
                if not e.get('triggered', False) and e.get('trigger') == 'time' and e.get('trigger_time', 0) > game.time:
                    pending_count += 1
        
        game.log('info', Texts.ORACLE_PENDING_EVENTS.format(count=pending_count))
        
        npc_info: list[str] = []
        for npc in game.npcs:
            state = npc.get('state', 'default')
            loc = npc.get('location', 'unknown')
            room_name = loc
            if loc in game.rooms:
                room_name = game.rooms[loc].get('name', loc)
            npc_info.append(f"{npc[ATTR_NAME]} ({state}) @ {room_name}")
        
        if npc_info:
            game.log('info', "NPCs:\n  " + "\n  ".join(npc_info))

        warnings: list[str] = []
        if game.stability < 50:
            warnings.append(Texts.ORACLE_CRITICAL_STABILITY)
        sabotaged_rooms = [r.get('name', r_id) for r_id, r in game.rooms.items() if r.get('state') == STATE_SABOTAGED]
        if sabotaged_rooms:
            warnings.append(Texts.ORACLE_SABOTAGE_IN.format(rooms=', '.join(sabotaged_rooms)))
            
        if warnings:
            game.log('alarm', "\n".join(warnings))
        else:
            game.log('success', Texts.ORACLE_NOMINAL)

    @staticmethod
    def map(game: GameState, args: list[str]) -> None:
        """Zeigt eine dynamisch generierte Karte der besuchten Räume."""
        header = game.config.get("settings", {}).get("map_header") or Texts.MAP_HEADER
        game.log('info', str(header))
        visited_ids = [r_id for r_id, r in game.rooms.items() if r.get('visited')]
        
        if not visited_ids:
            game.log('info', Texts.MAP_NO_DATA)
            return

        for r_id in visited_ids:
            room = game.rooms[r_id]
            name = room.get(ATTR_NAME, Texts.MAP_UNKNOWN_ROOM)
            marker = Texts.MAP_HERE_MARKER if r_id == game.location else ""
            
            exits = room.get('exits', {})
            exit_strs: list[str] = []
            short_dirs = {
                "north": "N",
                "south": "S",
                "east": "E",
                "west": "W",
                "up": "U",
                "down": "D",
                "northeast": "NE",
                "northwest": "NW",
                "southeast": "SE",
                "southwest": "SW",
                "out": "OUT",
            }
            for direction, target_id in exits.items():
                target_name = "???"
                if target_id in visited_ids:
                    target_room = game.rooms[target_id]
                    target_name = target_room.get(ATTR_NAME, Texts.MAP_UNKNOWN_ROOM)

                short_dir = short_dirs.get(
                    direction.lower(),
                    direction[0].upper() if len(direction) > 2 else direction.upper(),
                )
                exit_strs.append(f"{short_dir} -> {target_name}")

            for conn in game.connections.get_connections_from(r_id):
                if (
                    conn.kind == "portal"
                    and conn.direction
                    and conn.direction not in exits
                    and (conn.passable or conn.passable_if_unlocked)
                ):
                    target_id = conn.target_room
                    target_name = "???"
                    if target_id in visited_ids:
                        target_room = game.rooms[target_id]
                        target_name = target_room.get(ATTR_NAME, Texts.MAP_UNKNOWN_ROOM)
                    short_dir = short_dirs.get(
                        conn.direction.lower(),
                        conn.direction[0].upper() if len(conn.direction) > 2 else conn.direction.upper(),
                    )
                    exit_strs.append(f"{short_dir} -> {target_name}")
            
            exits_display = ", ".join(exit_strs) if exit_strs else Texts.MAP_DEAD_END
            log_type = 'location' if r_id == game.location else 'info'
            game.log(
                log_type,
                Texts.MAP_CONNECTIONS.format(
                    name=name, marker=marker, exits=exits_display
                ),
            )

    @staticmethod
    def journal(game: GameState, args: list[str]) -> None:
        """Zeigt aktive und erledigte Quests an."""
        game.log('event', Texts.JOURNAL_HEADER)
        
        # Aktive Quests
        active = game.quests.get_active_quests()
        if active:
            game.log('info', Texts.JOURNAL_ACTIVE_TITLE)
            for q in active:
                # Titel hervorheben
                game.log('success', f"[*] {q['title']}")
                # Beschreibung einrücken
                stage_desc = q.get('stage_desc', "")
                if stage_desc:
                    game.log('story', f"    > {stage_desc}")
        else:
            game.log('info', Texts.JOURNAL_NO_ACTIVE)
            
        # Erledigte Quests (Optional: Nur wenn Argument 'all' oder so, aber hier immer gut)
        completed = game.quests.get_completed_quests()
        if completed:
            game.log('info', "")
            game.log('info', Texts.JOURNAL_DONE_TITLE)
            for title in completed:
                # Erledigt in Grau/Story-Farbe
                game.log('story', f"[x] {title}")

        failed = game.quests.get_failed_quests()
        if failed:
            game.log('info', "")
            game.log('info', Texts.JOURNAL_FAILED_TITLE)
            for title in failed:
                game.log('error', f"[!] {title}")

    @staticmethod
    def notes(game: GameState, args: list[str]) -> None:
        """Zeigt gesammelte Ermittlungsnotizen, aktive Ziele und Beweisstücke."""
        game.log('event', Texts.NOTES_HEADER)
        has_content = False

        active = game.quests.get_active_quests()
        if active:
            has_content = True
            game.log('info', Texts.JOURNAL_ACTIVE_TITLE)
            for q in active:
                game.log('success', f"[*] {q['title']}")
                stage_desc = q.get('stage_desc', "")
                if stage_desc:
                    game.log('story', f"    > {stage_desc}")

        notes_map = game.config.get("knowledge_notes", {})
        learned_leads: list[str] = []
        if isinstance(notes_map, dict):
            for fact_id, text in notes_map.items():
                if fact_id in game.knowledge and isinstance(text, str) and text.strip():
                    learned_leads.append(text.strip())
        if learned_leads:
            has_content = True
            game.log('info', Texts.NOTES_LEADS_TITLE)
            for lead in learned_leads:
                game.log('story', f"- {lead}")

        evidence = [
            str(obj.get(ATTR_NAME, obj.get("id", "?")))
            for obj in game.objects.values()
            if obj.get("location") == "inventory" and not obj.get("is_resource")
        ]
        if evidence:
            has_content = True
            game.log('info', Texts.NOTES_EVIDENCE_TITLE)
            for item_name in evidence:
                game.log('story', f"- {item_name}")

        if not has_content:
            game.log('info', Texts.NOTES_EMPTY)

        if game.dialogue_active:
            game.log('info', Texts.NOTES_DIALOGUE_HINT)

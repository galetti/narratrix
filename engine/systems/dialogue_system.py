# narratrix_engine/engine/systems/dialogue_system.py
from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

from engine.constants import ATTR_NAME
from engine.llm_bridge import LLMBridge
from engine.resolver import Resolver
from engine.schema import SUPPORTED_EFFECTS, ConditionSpec, DialogueEntry, NPCData
from engine.strings import Texts
from engine.systems.llm_grounding import (
    MAX_PLAYER_INPUT_CHARS,
    MAX_REPLY_CHARS,
    build_prompts,
    build_topic_router_prompts,
    build_world_context,
    entry_text,
    preserves_core_facts,
    sanitize_reply,
)

_CONTROL_TOKEN_RE = re.compile(r"<(?:start|end)_of_turn>|<\|[^|]*\|>", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_STATE_MUTATING_EFFECTS: frozenset[str] = frozenset(SUPPORTED_EFFECTS - {"learn", "message"})

if TYPE_CHECKING:
    from engine.game_state import GameState


class DialogueSystem:
    """
    Verwaltet die Logik von Dialogen, unabhängig vom Input-Handler.
    """
    MAX_HISTORY_MESSAGES: int = 8

    def __init__(self, game: GameState) -> None:
        self.game: GameState = game
        self._conversation_history: list[dict[str, str]] = []
        self.last_route_info: dict[str, Any] | None = None
        self._session_seq: int = 0

    def record_route(
        self, path: str, *, topic: str | None = None, npc_id: str | None = None
    ) -> None:
        """Store lightweight routing telemetry for headless playtest/eval runners."""
        with self.game.lock:
            self.last_route_info = {
                "path": path,
                "topic": topic,
                "npc_id": npc_id,
                "llm_used": False,
                "llm_fallback_used": False,
            }

    def start_dialogue(self, npc: NPCData) -> None:
        """Startet einen Dialog mit einem NPC."""
        with self.game.lock:
            self._session_seq += 1
            self.game.dialogue_active = True
            self.game.dialogue_partner = npc
            self._conversation_history.clear()
            self.last_route_info = None

            # Begrüßung
            current_state = npc.get('state', 'default')
            dialogue_db = self._get_dialogue_db(npc, current_state)
            greeting = self._select_greeting(dialogue_db)

            self.game.log('event', Texts.DIALOGUE_HEADER.format(npc=npc[ATTR_NAME].upper()))
            expected_seq = self._session_seq

        self.print_dialogue(npc, greeting)
        with self.game.lock:
            if (
                not self.game.dialogue_active
                or self.game.dialogue_partner is not npc
                or self._session_seq != expected_seq
            ):
                return
            self.show_topics(npc)

    def end_dialogue(self, reason: str | None = None) -> None:
        """Beendet den aktuellen Dialog."""
        with self.game.lock:
            self._session_seq += 1
            suffix = f" ({reason})" if reason else ""
            self.game.log('event', Texts.DIALOGUE_ENDED.format(suffix=suffix))
            self.game.dialogue_active = False
            self.game.dialogue_partner = None
            self.game.disambiguation = None
            self._conversation_history.clear()
            self.game.events.update()
            self.game.trees.update()

    def refresh_topics(self) -> None:
        """Zeigt die Themen für den aktuellen NPC erneut an."""
        npc = self.game.dialogue_partner
        if not npc:
            return
        
        self.show_topics(npc)

    def handle_selection(self, entry: DialogueEntry, topic_key: str | None = None) -> None:
        """Verarbeitet eine gewählte Dialog-Option."""
        selected_label: str | None = None
        transaction_failed = False
        transaction_succeeded = False
        with self.game.lock:
            npc = self.game.dialogue_partner
            if not npc:
                return

            if topic_key:  # Wenn es ein Key war, loggen wir den Label als User-Input
                label = topic_key
                if isinstance(entry, dict) and 'label' in entry:
                    label = entry['label']
                selected_label = label
                self.game.log('user', f"> {label}")

            if isinstance(entry, dict) and entry.get("transaction"):
                result = self.game.crafting.perform_recipe(
                    str(entry["transaction"]), context_npc=npc
                )
                if not result.success:
                    self.game.log('character', result.message)
                    transaction_failed = True
                else:
                    transaction_succeeded = True

        if transaction_failed:
            with self.game.lock:
                self.refresh_topics()
            return

        self.print_dialogue(npc, entry, prompt_context=selected_label)

        with self.game.lock:
            if self.game.dialogue_partner is not npc:
                return
            # Effekte auslösen (Delegation an EffectProcessor)
            effects_processed = False
            if isinstance(entry, dict):
                effects = entry.get("effects", entry.get("effect"))
                if effects:
                    self.game.effects.process(effects, context_npc=npc)
                    effects_processed = True
            if effects_processed or transaction_succeeded:
                self.game.events.update()
                self.game.trees.update()

            # Nach der Interaktion Topics neu laden (Status könnte sich geändert haben)
            self.refresh_topics()

    def handle_fallback(self, user_text: str) -> None:
        """Wenn keine passende Option gefunden wurde."""
        with self.game.lock:
            npc = self.game.dialogue_partner
            if not npc:
                return

            current_state = npc.get('state', 'default')
            dialogue_db = self._get_dialogue_db(npc, current_state)
            use_llm = self.game.config.get('use_llm_dialogue', False)
            default_reply = dialogue_db.get('default')

        if use_llm:
            self.print_dialogue(npc, "LLM_AUTO_REPLY", prompt_context=user_text)
        elif default_reply:
            self.print_dialogue(npc, default_reply)
        else:
            with self.game.lock:
                self.game.log('character', Texts.DIALOGUE_CONFUSED.format(npc=npc[ATTR_NAME]))

        with self.game.lock:
            if self.game.dialogue_partner is not npc:
                return
            self.show_topics(npc)

    # --- INTERNE HELPER ---

    def _get_dialogue_db(self, npc: NPCData, state: str) -> dict[str, DialogueEntry]:
        if 'states' in npc:
            return npc['states'].get(state, {}).get('dialogue', {})
        return npc.get('dialogue', {}).get(state, {})

    def _dialogue_mode(self) -> str:
        settings = self.game.config.get("settings", {})
        if not isinstance(settings, dict):
            return "menu"
        mode = str(settings.get("dialogue_mode") or "menu").strip().lower()
        return mode if mode in {"menu", "hybrid", "freeform"} else "menu"

    def _select_greeting(self, dialogue_db: dict[str, Any]) -> DialogueEntry:
        """Wählt eine zustandsabhängige Begrüßung oder fällt auf ``greeting`` zurück."""
        raw_greetings = dialogue_db.get("greetings")
        if isinstance(raw_greetings, list) and raw_greetings:
            candidates = sorted(
                (entry for entry in raw_greetings if isinstance(entry, dict) and entry.get("text")),
                key=lambda entry: float(entry.get("priority", 0)),
                reverse=True,
            )
            for entry in candidates:
                if self._check_condition_wrapper(entry):  # type: ignore[arg-type]
                    return entry  # type: ignore[return-value]
        return dialogue_db.get("greeting", "...")  # type: ignore[return-value]

    def get_all_unlocked_topics(
        self, npc: NPCData
    ) -> list[tuple[str, DialogueEntry]]:
        """Gibt alle aktuell per Bedingung freigeschalteten Topics (ohne Spezialkeys) zurück."""
        current_state = npc.get("state", "default")
        dialogue_db = self._get_dialogue_db(npc, current_state)
        unlocked: list[tuple[str, DialogueEntry]] = []
        for topic, entry in dialogue_db.items():
            if topic in ("greeting", "greetings", "default", "caught_stealing", "caught_snooping"):
                continue
            if not self._check_condition_wrapper(entry):
                continue
            unlocked.append((topic, entry))
        return unlocked

    def get_special_reaction(
        self, npc: NPCData, reaction_key: str
    ) -> DialogueEntry | None:
        """Gibt eine bedingte Spezialreaktion des NPCs (z. B. caught_stealing) zurück."""
        current_state = npc.get("state", "default")
        dialogue_db = self._get_dialogue_db(npc, current_state)
        entry = dialogue_db.get(reaction_key)
        if not entry:
            return None
        if not self._check_condition_wrapper(entry):
            return None
        return entry

    def get_visible_topics(
        self, npc: NPCData
    ) -> tuple[list[tuple[str, DialogueEntry]], dict[str, DialogueEntry]]:
        current_state = npc.get('state', 'default')
        dialogue_db = self._get_dialogue_db(npc, current_state)
        freeform = self._dialogue_mode() == "freeform"

        visible: list[tuple[str, DialogueEntry]] = []
        for topic, entry in self.get_all_unlocked_topics(npc):
            if freeform:
                if isinstance(entry, dict) and entry.get("always_visible", False) is True:
                    visible.append((topic, entry))
            else:
                if not (isinstance(entry, dict) and entry.get("hidden", False)):
                    visible.append((topic, entry))
        return visible, dialogue_db

    def get_hidden_topics(
        self, npc: NPCData
    ) -> list[tuple[str, DialogueEntry]]:
        """Gibt alle aktuell freigeschalteten, nicht im Menü sichtbaren Dialog-Optionen zurück."""
        visible_keys = {k for k, _ in self.get_visible_topics(npc)[0]}
        return [
            (topic, entry)
            for topic, entry in self.get_all_unlocked_topics(npc)
            if topic not in visible_keys
        ]

    @staticmethod
    def match_score(
        topic: str,
        entry: DialogueEntry,
        text: str,
        *,
        include_topic_and_label: bool = True,
    ) -> int:
        """Gibt die Länge des längsten Treffers (0 = kein Treffer) zurück."""
        norm_text = Resolver.normalize_term(text)
        best = 0
        if include_topic_and_label:
            norm_topic = Resolver.normalize_term(topic)
            if norm_topic and norm_topic in norm_text:
                best = max(best, len(norm_topic))
        if isinstance(entry, dict):
            if include_topic_and_label:
                norm_label = Resolver.normalize_term(str(entry.get("label", "")))
                if norm_label and norm_label in norm_text:
                    best = max(best, len(norm_label))
            keywords = entry.get("keywords", [])
            if isinstance(keywords, list):
                for kw in keywords:
                    if isinstance(kw, str) and kw.strip():
                        norm_kw = Resolver.normalize_term(kw)
                        if norm_kw and norm_kw in norm_text:
                            best = max(best, len(norm_kw))
        return best

    def show_topics(self, npc: NPCData) -> None:
        visible, _ = self.get_visible_topics(npc)
        
        if not visible:
            if self._dialogue_mode() == "freeform":
                self.game.log('info', Texts.DIALOGUE_FREEFORM_PROMPT)
            else:
                self.game.log('info', Texts.DIALOGUE_NO_TOPICS)
            return

        options: list[str] = []
        for i, (topic, entry) in enumerate(visible):
            label = topic.capitalize()
            if isinstance(entry, dict) and 'label' in entry:
                label = entry['label']
            options.append(f"[{i+1}] {label}")
        
        self.game.log('info', Texts.DIALOGUE_OPTIONS.format(", ".join(options)))

    def _check_condition_wrapper(self, entry: DialogueEntry) -> bool:
        if isinstance(entry, dict) and 'condition' in entry: 
            return self._check_condition(entry['condition'])
        return True

    def _check_condition(self, condition: ConditionSpec | None) -> bool:
        if not condition:
            return True
        return self.game.events.evaluate_condition(condition)

    def _entry_has_untriggered_effects(self, entry: DialogueEntry) -> bool:
        if not isinstance(entry, dict):
            return False
        if entry.get("transaction"):
            return True
        raw_effects = entry.get("effects", entry.get("effect"))
        if not raw_effects:
            return False
        effects_list = raw_effects if isinstance(raw_effects, list) else [raw_effects]
        for eff in effects_list:
            if not isinstance(eff, dict):
                continue
            eff_type = eff.get("type")
            if eff_type == "learn":
                fact = eff.get("fact") or eff.get("value")
                if isinstance(fact, str) and fact and fact not in self.game.knowledge:
                    return True
            elif eff_type in _STATE_MUTATING_EFFECTS:
                return True
        return False

    def _known_facts_for_npc(self, npc: NPCData) -> list[str]:
        current_state = npc.get('state', 'default')
        dialogue_db = self._get_dialogue_db(npc, current_state)
        facts: list[str] = []
        for _, entry in self.get_all_unlocked_topics(npc):
            if isinstance(entry, dict) and (
                entry.get("transaction")
                or entry.get("llm_secret")
                or self._entry_has_untriggered_effects(entry)
            ):
                continue
            txt = self.game.render_text(entry_text(entry), context_npc=npc)
            if txt and txt not in facts:
                facts.append(txt)
        default_fact = self.game.render_text(
            entry_text(dialogue_db.get("default")), context_npc=npc
        )
        if default_fact:
            facts.append(default_fact)
        return facts

    @staticmethod
    def _parse_routed_topic(raw: str | None, valid_ids: set[str]) -> str | None:
        if not raw:
            return None
        cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.IGNORECASE | re.DOTALL)
        cleaned = re.sub(r"<think>.*$", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
        cleaned = _CONTROL_TOKEN_RE.sub("", cleaned).strip().strip("`").strip()
        if cleaned.startswith("{") and cleaned.endswith("}"):
            try:
                parsed = json.loads(cleaned)
                if isinstance(parsed, dict):
                    topic_val = parsed.get("topic")
                    cleaned = str(topic_val).strip() if topic_val else ""
            except ValueError:
                pass
        cleaned = cleaned.strip().strip('"').strip("'").rstrip(".,:;!?")
        if cleaned in valid_ids:
            return cleaned
        lowered_map = {tid.lower(): tid for tid in valid_ids}
        return lowered_map.get(cleaned.lower())

    def route_topic_via_llm(
        self, npc: NPCData, user_text: str
    ) -> tuple[str, DialogueEntry] | None:
        """Ordnet freie Spielereingaben per LLM strikt einem freigeschalteten Topic zu."""
        with self.game.lock:
            if not self.game.config.get("use_llm_dialogue", False):
                return None
            if self._dialogue_mode() not in {"freeform", "hybrid"}:
                return None
            if npc.get("state") == "disabled":
                return None

            visible_list, _ = self.get_visible_topics(npc)
            has_structured_quiz = bool(visible_list)
            candidate_entries: dict[str, DialogueEntry] = {}
            candidates: list[tuple[str, str]] = []
            for topic_id, entry in self.get_all_unlocked_topics(npc):
                if isinstance(entry, dict) and entry.get("transaction"):
                    continue
                if (
                    has_structured_quiz
                    and isinstance(entry, dict)
                    and entry.get("always_visible", False)
                ):
                    continue
                desc = topic_id
                if isinstance(entry, dict):
                    base_desc = str(entry.get("intent") or entry.get("label") or topic_id).strip()
                    kws = entry.get("keywords")
                    if isinstance(kws, list) and kws:
                        kw_str = ", ".join(str(k) for k in kws[:6] if isinstance(k, str) and k.strip())
                        desc = f"{base_desc} (keywords: {kw_str})" if kw_str else base_desc
                    else:
                        desc = base_desc
                candidate_entries[topic_id] = entry
                candidates.append((topic_id, desc))

            if not candidates:
                return None

            llm_url = self.game.config.get("llm_url")
            llm_model = self.game.config.get("llm_model")
            llm_kwargs: dict[str, Any] = {}
            for cfg_key, arg_name in (
                ("llm_api_key", "api_key"),
                ("llm_fallback_url", "fallback_url"),
                ("llm_fallback_model", "fallback_model"),
                ("llm_fallback_api_key", "fallback_api_key"),
                ("llm_providers", "providers"),
            ):
                value = self.game.config.get(cfg_key)
                if value:
                    llm_kwargs[arg_name] = value
            sys_prompt, user_msg = build_topic_router_prompts(
                self.game, npc, user_text, candidates
            )
            valid_router_ids = set(candidate_entries) | {"NONE"}
            resolved_providers = LLMBridge.resolve_providers(
                api_url=llm_url,
                model=llm_model,
                **llm_kwargs,
            )
            if len(resolved_providers) > 1:
                llm_kwargs["response_filter"] = (
                    lambda raw_choice: raw_choice
                    if DialogueSystem._parse_routed_topic(raw_choice, valid_router_ids)
                    is not None
                    else None
                )

        try:
            raw = LLMBridge.call(
                sys_prompt,
                user_msg,
                api_url=llm_url,
                model=llm_model,
                temperature=0.0,
                max_tokens=32,
                **llm_kwargs,
            )
        except TypeError:
            fallback_kwargs = {
                k: v for k, v in llm_kwargs.items() if k != "response_filter"
            }
            raw = LLMBridge.call(
                sys_prompt,
                user_msg,
                api_url=llm_url,
                model=llm_model,
                **fallback_kwargs,
            )

        matched_id = self._parse_routed_topic(raw, set(candidate_entries))
        if not matched_id:
            return None

        with self.game.lock:
            if self.game.dialogue_partner is not npc:
                return None
            for topic_id, entry in self.get_all_unlocked_topics(npc):
                if topic_id == matched_id and not (
                    isinstance(entry, dict) and entry.get("transaction")
                ):
                    return topic_id, entry
        return None

    @staticmethod
    def _clean_history_text(text: str, limit: int) -> str:
        stripped = _CONTROL_TOKEN_RE.sub("", text)
        collapsed = _WS_RE.sub(" ", stripped).strip()
        if len(collapsed) <= limit:
            return collapsed
        return collapsed[: limit - 1].rstrip() + "…"

    def _record_history_turn(
        self, npc: NPCData, user_text: str | None, assistant_text: str
    ) -> None:
        if self.game.dialogue_partner is not npc or not user_text or not assistant_text:
            return
        clean_user = self._clean_history_text(user_text, MAX_PLAYER_INPUT_CHARS)
        clean_assistant = self._clean_history_text(assistant_text, MAX_REPLY_CHARS)
        if not clean_user or not clean_assistant:
            return
        self._conversation_history.append({"role": "user", "content": clean_user})
        self._conversation_history.append(
            {"role": "assistant", "content": clean_assistant}
        )
        if len(self._conversation_history) > self.MAX_HISTORY_MESSAGES:
            self._conversation_history = self._conversation_history[
                -self.MAX_HISTORY_MESSAGES :
            ]

    @staticmethod
    def _validate_llm_reply(
        raw: str | None,
        *,
        npc_name: str,
        core_text: str,
        is_auto_reply: bool,
        allowed_context: str = "",
    ) -> str | None:
        cleaned = sanitize_reply(raw, npc_name=npc_name)
        if not cleaned:
            return None
        if is_auto_reply:
            return (
                cleaned
                if (not allowed_context or preserves_core_facts("", cleaned, allowed_context=allowed_context))
                else None
            )
        if preserves_core_facts(core_text, cleaned, allowed_context=allowed_context):
            return cleaned
        return None

    def print_dialogue(
        self,
        npc: NPCData,
        response_entry: DialogueEntry,
        prompt_context: str | None = None,
    ) -> None:
        with self.game.lock:
            expected_seq = self._session_seq
            was_active_with_npc = (
                self.game.dialogue_active and self.game.dialogue_partner is npc
            )
            is_auto_reply = response_entry == "LLM_AUTO_REPLY"
            raw_core: Any = "" if is_auto_reply else entry_text(response_entry)
            core_text: Any = (
                ""
                if is_auto_reply
                else self.game.render_text(str(raw_core), context_npc=npc)
            )
            final_text = str(core_text)
            npc_name = str(npc.get(ATTR_NAME, ""))
            use_llm = (
                bool(self.game.config.get('use_llm_dialogue', False))
                and npc.get("state") != "disabled"
            )
            llm_url = self.game.config.get('llm_url')
            llm_model = self.game.config.get('llm_model')
            llm_kwargs: dict[str, Any] = {}
            for cfg_key, arg_name in (
                ('llm_api_key', 'api_key'),
                ('llm_fallback_url', 'fallback_url'),
                ('llm_fallback_model', 'fallback_model'),
                ('llm_fallback_api_key', 'fallback_api_key'),
                ('llm_providers', 'providers'),
            ):
                value = self.game.config.get(cfg_key)
                if value:
                    llm_kwargs[arg_name] = value
            sys_prompt = ""
            user_msg = ""
            history_snapshot: list[dict[str, str]] = (
                list(self._conversation_history)
                if self.game.dialogue_partner is npc
                else []
            )
            has_response_filter = False
            grounding_context = ""
            if use_llm:
                known_facts = self._known_facts_for_npc(npc)
                grounding_context = build_world_context(
                    self.game, npc, known_facts=known_facts
                )
                resolved_providers = LLMBridge.resolve_providers(
                    api_url=llm_url,
                    model=llm_model,
                    **llm_kwargs,
                )
                if len(resolved_providers) > 1:
                    core_snapshot = final_text
                    ctx_snapshot = grounding_context
                    has_response_filter = True
                    llm_kwargs["response_filter"] = (
                        lambda raw_reply: self._validate_llm_reply(
                            raw_reply,
                            npc_name=npc_name,
                            core_text=core_snapshot,
                            is_auto_reply=is_auto_reply,
                            allowed_context=ctx_snapshot,
                        )
                    )
                sys_prompt, user_msg = build_prompts(
                    self.game,
                    npc,
                    core_text=None if is_auto_reply else final_text,
                    player_text=prompt_context,
                    known_facts=known_facts,
                )
                self.game.log('info', Texts.DIALOGUE_THINKING.format(npc=npc[ATTR_NAME]))

        llm_accepted = False
        if use_llm:
            raw = LLMBridge.call(
                sys_prompt,
                user_msg,
                api_url=llm_url,
                model=llm_model,
                history=history_snapshot or None,
                **llm_kwargs,
            )
            if has_response_filter:
                if raw:
                    final_text = raw
                    llm_accepted = True
            else:
                validated = self._validate_llm_reply(
                    raw,
                    npc_name=npc_name,
                    core_text=final_text,
                    is_auto_reply=is_auto_reply,
                    allowed_context=grounding_context,
                )
                if validated:
                    final_text = validated
                    llm_accepted = True

        with self.game.lock:
            if self._session_seq != expected_seq or self.game.game_over:
                return
            if was_active_with_npc and (
                not self.game.dialogue_active or self.game.dialogue_partner is not npc
            ):
                return
            if use_llm:
                if self.last_route_info is None:
                    self.last_route_info = {
                        "path": "greeting",
                        "topic": None,
                        "npc_id": str(npc.get("id", "")),
                        "llm_used": True,
                        "llm_fallback_used": not llm_accepted,
                    }
                else:
                    self.last_route_info["llm_used"] = True
                    self.last_route_info["llm_fallback_used"] = not llm_accepted
            if is_auto_reply and not final_text:
                current_state = npc.get('state', 'default')
                dialogue_db = self._get_dialogue_db(npc, current_state)
                default_reply = dialogue_db.get('default')
                if default_reply:
                    final_text = self.game.render_text(
                        entry_text(default_reply), context_npc=npc
                    )
                else:
                    self.game.log('character', Texts.DIALOGUE_CONFUSED.format(npc=npc[ATTR_NAME]))
                    return

            self._record_history_turn(npc, prompt_context, final_text)
            self.game.log('character', Texts.DIALOGUE_LINE.format(npc=npc[ATTR_NAME], text=final_text))

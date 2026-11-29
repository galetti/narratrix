from __future__ import annotations

import re
from typing import TYPE_CHECKING, TypedDict

import engine.theme as theme
from engine.theme import ColorTuple

if TYPE_CHECKING:
    import pygame


class TextSegment(TypedDict):
    text: str
    color: ColorTuple
    width: int
    raw: str


class RichTextRenderer:
    def __init__(self, font: pygame.font.Font, default_color: ColorTuple) -> None:
        self.font: pygame.font.Font = font
        self.default_color: ColorTuple = default_color
        self.color_map: dict[str, ColorTuple] = {
            "alert": theme.COLOR_ALERT,
            "alarm": theme.COLOR_ALERT,
            "success": theme.COLOR_ACCENT,
            "accent": theme.COLOR_ACCENT,
            "info": theme.COLOR_INFO,
            "cmd": (255, 255, 255),
            "user": theme.COLOR_USER_ECHO,
            "char": (100, 200, 255),
            "story": (220, 220, 220),
            "yellow": (255, 200, 50),
            "red": (255, 80, 80),
            "blue": (100, 200, 255),
            "header": (255, 255, 100),
        }
        self.tag_pattern: re.Pattern[str] = re.compile(r"(<[/a-zA-Z0-9_]+>)")

    def _split_long_word(self, word: str, color: ColorTuple, max_width: int) -> list[TextSegment]:
        if max_width <= 0 or self.font.size(word)[0] <= max_width:
            return [{"text": word, "color": color, "width": self.font.size(word)[0], "raw": word}]
        chunks: list[TextSegment] = []
        buf = ""
        for ch in word:
            candidate = buf + ch
            if buf and self.font.size(candidate)[0] > max_width:
                chunks.append({"text": buf, "color": color, "width": self.font.size(buf)[0], "raw": buf})
                buf = ch
            else:
                buf = candidate
        if buf:
            chunks.append({"text": buf, "color": color, "width": self.font.size(buf)[0], "raw": buf})
        return chunks

    def parse_and_wrap(
        self, text: str, max_width: int, base_color: ColorTuple | None = None
    ) -> list[list[TextSegment]]:
        if base_color is None:
            base_color = self.default_color

        raw_lines = text.split("\n")
        all_wrapped_lines: list[list[TextSegment]] = []

        for raw_line in raw_lines:
            if not raw_line:
                all_wrapped_lines.append(
                    [{"text": " ", "color": base_color, "width": 0, "raw": ""}]
                )
                continue

            parts = self.tag_pattern.split(raw_line)
            segments: list[TextSegment] = []
            color_stack: list[ColorTuple] = [base_color]

            for part in parts:
                if not part:
                    continue

                if part.startswith("<") and part.endswith(">"):
                    tag_content = part[1:-1]
                    if tag_content.startswith("/") and tag_content[1:] in self.color_map:
                        if len(color_stack) > 1:
                            color_stack.pop()
                        continue
                    if tag_content in self.color_map:
                        color_stack.append(self.color_map[tag_content])
                        continue
                    # Unknown <...> token: render literally

                current_col = color_stack[-1]
                for token in re.findall(r"\S+|\s+", part):
                    if token.isspace():
                        sp_w = self.font.size(token)[0]
                        segments.append(
                            {"text": token, "color": current_col, "width": sp_w, "raw": token}
                        )
                    else:
                        segments.extend(self._split_long_word(token, current_col, max_width))

            current_line: list[TextSegment] = []
            current_width = 0

            for seg in segments:
                seg_w = seg["width"]
                if seg["text"].isspace():
                    if not current_line:
                        # Preserve leading indentation
                        current_line.append(seg)
                        current_width += seg_w
                    elif current_width + seg_w <= max_width:
                        current_line.append(seg)
                        current_width += seg_w
                    else:
                        all_wrapped_lines.append(current_line)
                        current_line = []
                        current_width = 0
                    continue

                if current_width + seg_w <= max_width or not current_line:
                    current_line.append(seg)
                    current_width += seg_w
                else:
                    # Trim trailing whitespace on wrapped line
                    while current_line and current_line[-1]["text"].isspace():
                        current_line.pop()
                    if current_line:
                        all_wrapped_lines.append(current_line)
                    current_line = [seg]
                    current_width = seg_w

            if current_line:
                all_wrapped_lines.append(current_line)

        return all_wrapped_lines

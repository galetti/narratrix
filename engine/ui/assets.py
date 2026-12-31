from __future__ import annotations

import logging
from pathlib import Path

try:
    import pygame
except ImportError:  # Allow headless imports without pygame installed.
    pygame = None  # type: ignore[assignment]

from engine.strings import Texts
from engine.ui.config import PROJECT_ROOT

logger = logging.getLogger(__name__)


def _resolve_asset_dir(base_dir: Path | str | None) -> Path:
    if base_dir is None:
        return PROJECT_ROOT / "data" / "assets" / "images"
    candidate = Path(base_dir)
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    return candidate


class AssetLoader:
    def __init__(
        self,
        base_dir: Path | str | None = None,
        fallback_dir: Path | str | None = None,
    ) -> None:
        self.cache: dict[str, pygame.Surface | None] = {}
        self.base_path: Path = _resolve_asset_dir(base_dir)
        self.fallback_path: Path | None = (
            _resolve_asset_dir(fallback_dir) if fallback_dir is not None else None
        )

    def set_base_dir(self, base_dir: Path | str | None) -> None:
        """Switch the active module/chapter image directory and clear the image cache."""

        resolved = _resolve_asset_dir(base_dir)
        if resolved != self.base_path:
            self.base_path = resolved
            self.cache.clear()

    def _find_image_path(self, img_id: str) -> Path | None:
        search_dirs = [self.base_path]
        if self.fallback_path is not None and self.fallback_path != self.base_path:
            search_dirs.append(self.fallback_path)

        has_ext = Path(img_id).suffix.lower() in (".png", ".jpg", ".jpeg")
        for directory in search_dirs:
            if not directory.exists():
                continue
            if has_ext:
                candidate = directory / img_id
                if candidate.exists():
                    return candidate
            for ext in (".png", ".jpg", ".jpeg"):
                candidate = directory / f"{img_id}{ext}"
                if candidate.exists():
                    return candidate
        return None

    def get_image(self, img_id: str | None) -> pygame.Surface | None:
        if not img_id or pygame is None:
            return None
        if img_id in self.cache:
            return self.cache[img_id]

        found_path = self._find_image_path(img_id)
        if found_path:
            try:
                img = pygame.image.load(str(found_path))
                if pygame.display.get_surface() is not None:
                    img = img.convert_alpha()
                self.cache[img_id] = img
                return img
            except (pygame.error, OSError) as exc:
                logger.error(Texts.LOG_ASSET_LOAD_ERROR, img_id, exc)

        self.cache[img_id] = None
        return None

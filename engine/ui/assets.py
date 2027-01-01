from __future__ import annotations

from pathlib import Path

from engine.ui.config import PROJECT_ROOT

_SUPPORTED_IMAGE_EXTS: tuple[str, ...] = (".png", ".jpg", ".jpeg", ".webp")


def _resolve_asset_dir(base_dir: Path | str | None) -> Path:
    if base_dir is None:
        return PROJECT_ROOT / "data" / "assets" / "images"
    candidate = Path(base_dir)
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    return candidate


class AssetLoader:
    """Read-only resolver for module and chapter image asset paths."""

    def __init__(
        self,
        base_dir: Path | str | None = None,
        fallback_dir: Path | str | None = None,
    ) -> None:
        self.base_path: Path = _resolve_asset_dir(base_dir)
        self.fallback_path: Path | None = (
            _resolve_asset_dir(fallback_dir) if fallback_dir is not None else None
        )

    def set_base_dir(self, base_dir: Path | str | None) -> None:
        """Switch the active module/chapter image directory."""
        resolved = _resolve_asset_dir(base_dir)
        if resolved != self.base_path:
            self.base_path = resolved

    def _find_image_path(self, img_id: str) -> Path | None:
        search_dirs = [self.base_path]
        if self.fallback_path is not None and self.fallback_path != self.base_path:
            search_dirs.append(self.fallback_path)

        has_ext = Path(img_id).suffix.lower() in _SUPPORTED_IMAGE_EXTS
        for directory in search_dirs:
            if not directory.exists():
                continue
            if has_ext:
                candidate = directory / img_id
                if candidate.exists():
                    return candidate
            for ext in _SUPPORTED_IMAGE_EXTS:
                candidate = directory / f"{img_id}{ext}"
                if candidate.exists():
                    return candidate
        return None

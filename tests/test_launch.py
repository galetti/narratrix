from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import launch


class TestLaunchBootstrap(unittest.TestCase):
    def test_get_venv_python_platform_paths(self) -> None:
        base = Path("project") / ".venv"
        with patch.object(launch.os, "name", "nt"):
            self.assertEqual(
                launch.get_venv_python(base),
                base / "Scripts" / "python.exe",
            )
        with patch.object(launch.os, "name", "posix"):
            self.assertEqual(
                launch.get_venv_python(base),
                base / "bin" / "python",
            )

    def test_should_skip_venv_flag_and_env(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(launch.should_skip_venv([]))
            self.assertTrue(launch.should_skip_venv(["--no-venv"]))
            self.assertTrue(launch.should_skip_venv(["--maupiti", "--no-venv"]))
        for value in ("1", "true", "YES", "on"):
            with patch.dict(os.environ, {launch.ENV_OPT_OUT: value}, clear=True):
                self.assertTrue(launch.should_skip_venv([]))

    def test_ensure_venv_ready_creates_and_uses_sha256_stamp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            venv_dir = Path(tmp) / ".venv"
            reqs = Path(tmp) / "requirements.txt"
            reqs.write_text("requests==2.32.5\n", encoding="utf-8")

            fake_python = launch.get_venv_python(venv_dir)

            def fake_create(target: Path) -> None:
                fake_python.parent.mkdir(parents=True, exist_ok=True)
                fake_python.write_text("", encoding="utf-8")

            mock_builder = MagicMock()
            mock_builder.create.side_effect = fake_create

            with (
                patch.object(launch.venv, "EnvBuilder", return_value=mock_builder),
                patch.object(launch, "_probe_python_310_plus", return_value=fake_python),
                patch.object(
                    launch.subprocess,
                    "run",
                    return_value=MagicMock(returncode=0),
                ) as mock_run,
            ):
                result1 = launch.ensure_venv_ready(venv_dir=venv_dir, requirements_file=reqs)
                self.assertEqual(result1, fake_python)
                mock_builder.create.assert_called_once_with(venv_dir)
                self.assertEqual(mock_run.call_count, 1)

                # Second call with unchanged requirements skips pip install.
                result2 = launch.ensure_venv_ready(venv_dir=venv_dir, requirements_file=reqs)
                self.assertEqual(result2, fake_python)
                self.assertEqual(mock_builder.create.call_count, 1)
                self.assertEqual(mock_run.call_count, 1)

                # Updating requirements triggers a sync install.
                reqs.write_text("requests==2.32.5\nspacy==3.8.11\n", encoding="utf-8")
                launch.ensure_venv_ready(venv_dir=venv_dir, requirements_file=reqs)
                self.assertEqual(mock_run.call_count, 2)

    def test_find_base_python_falls_back_when_current_is_39(self) -> None:
        discovered = Path(r"C:\Python310\python.exe")
        with (
            patch.object(launch.sys, "version_info", (3, 9, 13, "final", 0)),
            patch.object(launch.os, "name", "nt"),
            patch.object(
                launch.shutil,
                "which",
                side_effect=lambda name: r"C:\Windows\py.exe" if name == "py" else None,
            ),
            patch.object(launch, "_probe_python_310_plus", return_value=discovered) as mock_probe,
        ):
            self.assertEqual(launch.find_base_python(), discovered)
            mock_probe.assert_called_once_with([r"C:\Windows\py.exe", "-3.10"])

    def test_ensure_venv_and_reexec_skips_when_guarded(self) -> None:
        with patch.dict(os.environ, {launch.ENV_ACTIVE_GUARD: "1"}, clear=True):
            with patch.object(launch, "ensure_venv_ready") as mock_ready:
                launch.ensure_venv_and_reexec(["--maupiti"])
                mock_ready.assert_not_called()

    def test_ensure_venv_and_reexec_invokes_venv_python_with_guard(self) -> None:
        fake_venv_py = Path("/fake/.venv/bin/python")
        fake_script = Path(__file__).resolve()
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(launch, "_is_in_venv", return_value=False),
            patch.object(launch, "ensure_venv_ready", return_value=fake_venv_py),
            patch.object(
                launch.subprocess,
                "run",
                return_value=MagicMock(returncode=0),
            ) as mock_run,
        ):
            with self.assertRaises(SystemExit) as ctx:
                launch.ensure_venv_and_reexec(
                    ["--maupiti", "--cinematic"],
                    script_path=fake_script,
                )
            self.assertEqual(ctx.exception.code, 0)
            args, kwargs = mock_run.call_args
            self.assertEqual(
                args[0],
                [str(fake_venv_py), str(fake_script), "--maupiti", "--cinematic"],
            )
            self.assertEqual(kwargs["env"][launch.ENV_ACTIVE_GUARD], "1")


if __name__ == "__main__":
    unittest.main()

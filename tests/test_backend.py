import os
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import call, patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from emeet_pixy_control import backend
from emeet_pixy_control.backend import build_hid_report, clamp, execute
from emeet_pixy_control.gui import PixyGUI, normalize_choice
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication


class BackendHelpersTest(unittest.TestCase):
    def test_clamp(self):
        self.assertEqual(clamp(5, 0, 10), 5)
        self.assertEqual(clamp(-5, 0, 10), 0)
        self.assertEqual(clamp(50, 0, 10), 10)

    def test_hid_report_is_32_bytes(self):
        report = build_hid_report([0x09, 0x01, 0x01])
        self.assertEqual(len(report), 32)
        self.assertEqual(report[:3], b"\x09\x01\x01")
        self.assertEqual(report[3:], bytes(29))

    def test_hid_report_rejects_oversize(self):
        with self.assertRaises(Exception):
            build_hid_report(range(33))

    def test_privacy_command_uses_hid_tracking_mode(self):
        with (
            patch(
                "emeet_pixy_control.backend.find_hidraw_device",
                return_value="/dev/hidraw0",
            ),
            patch(
                "emeet_pixy_control.backend.set_tracking"
            ) as set_tracking,
        ):
            self.assertEqual(execute("privacy"), "Privacy mode ON")

        set_tracking.assert_called_once_with("/dev/hidraw0", 0x02)

    def test_execute_rejects_non_string_arguments(self):
        with self.assertRaises(TypeError):
            execute(123)
        with self.assertRaises(TypeError):
            execute("status", 123)

    def test_parse_status_reads_status_text(self):
        with patch.object(backend, "get_control", side_effect=[-7200, 10800, 120]):
            text = backend.status_text("/dev/video0")

        self.assertEqual(
            backend.parse_status(text),
            {"pan": -2, "tilt": 3, "zoom": 120},
        )


class GuiSettingsDefaultsTest(unittest.TestCase):
    def test_normalize_choice_keeps_valid_values(self):
        self.assertEqual(
            normalize_choice("track", ("idle", "track", "privacy"), "idle"),
            "track",
        )

    def test_normalize_choice_falls_back_to_default(self):
        self.assertEqual(
            normalize_choice("unknown", ("idle", "track", "privacy"), "idle"),
            "idle",
        )


class SharedPrivacyStateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.start_patch(patch.dict(os.environ, {"XDG_STATE_HOME": tmp.name}))
        self.start_patch(
            patch.object(backend, "find_hidraw_device", return_value="/dev/hidraw0")
        )
        self.start_patch(
            patch.object(backend, "find_video_device", return_value="/dev/video0")
        )
        self.read_position = self.start_patch(
            patch.object(
                backend,
                "read_position",
                return_value={"pan": 12, "tilt": -8, "zoom": 120},
            )
        )
        self.set_tracking = self.start_patch(patch.object(backend, "set_tracking"))
        self.set_control = self.start_patch(patch.object(backend, "set_control"))

    def start_patch(self, patcher):
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock

    def test_privacy_toggle_restores_position_and_tracking_preference(self):
        execute("privacy-toggle")
        self.assertTrue(backend.privacy_enabled())
        self.set_tracking.assert_called_once_with("/dev/hidraw0", 0x02)

        self.set_tracking.reset_mock()
        execute("tracking-on")
        self.set_tracking.assert_not_called()
        self.assertTrue(backend.tracking_enabled())

        execute("privacy-toggle")
        self.assertFalse(backend.privacy_enabled())
        self.set_tracking.assert_called_once_with("/dev/hidraw0", 0x01)
        self.set_control.assert_has_calls([
            call("/dev/video0", "pan_absolute", 12 * backend.DEGREE_UNIT),
            call("/dev/video0", "tilt_absolute", -8 * backend.DEGREE_UNIT),
            call("/dev/video0", "zoom_absolute", 120),
        ])

    def test_repeated_privacy_on_keeps_original_position(self):
        execute("privacy-on")
        self.read_position.return_value = {"pan": -150, "tilt": -90, "zoom": 100}
        execute("privacy-on")

        self.assertEqual(
            backend.load_privacy_position(),
            {"pan": 12, "tilt": -8, "zoom": 120},
        )

    def test_gui_migrates_legacy_settings(self):
        class FakeSettings(dict):
            def value(self, key, default=None):
                return self.get(key, default)

            def remove(self, key):
                self.pop(key, None)

        settings = FakeSettings({
            "camera/tracking": "track",
            "camera/privacy_enabled": "true",
            "camera/privacy_pan": "20",
            "camera/privacy_tilt": "-5",
            "camera/privacy_zoom": "110",
            "camera/zoom": "100",
        })

        PixyGUI.migrate_legacy_settings(SimpleNamespace(settings=settings))

        self.assertTrue(backend.tracking_enabled())
        self.assertEqual(
            backend.load_privacy_position(),
            {"pan": 20, "tilt": -5, "zoom": 110},
        )
        self.assertEqual(settings, {"camera/zoom": "100"})


class PrivacyToggleScriptTest(unittest.TestCase):
    def test_actions_map_to_cli_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            command_log = bin_dir / "commands.log"
            cli = bin_dir / "emeet-pixy-cli"
            cli.write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\\n' \"$*\" >> \"$EMEET_TEST_LOG\"\n"
            )
            cli.chmod(0o755)

            env = os.environ.copy()
            env["EMEET_PIXY_VENV_BIN"] = str(bin_dir)
            env["EMEET_TEST_LOG"] = str(command_log)
            script = ROOT / "deploy" / "emeet-pixy-privacy-toggle"

            actions = {
                "on": "privacy-on",
                "privacy": "privacy-on",
                "off": "privacy-off",
                "idle": "privacy-off",
                "toggle": "privacy-toggle",
                "track": "tracking-on",
                "tracking-toggle": "tracking-toggle",
            }
            for action in actions:
                subprocess.run(["bash", str(script), action], env=env, check=True)

            self.assertEqual(
                command_log.read_text().splitlines(),
                list(actions.values()),
            )

            invalid = subprocess.run(
                ["bash", str(script), "bogus"],
                env=env,
                capture_output=True,
                check=False,
            )
            self.assertEqual(invalid.returncode, 2)


class GuiStartupModeTest(unittest.TestCase):
    def test_background_and_foreground_flags_are_parsed(self):
        from emeet_pixy_control.gui import build_parser

        background = build_parser().parse_args(["--background"])
        foreground = build_parser().parse_args(["--foreground"])

        self.assertTrue(background.background)
        self.assertFalse(background.foreground)
        self.assertFalse(foreground.background)
        self.assertTrue(foreground.foreground)

    def test_direct_camera_startup_and_preview(self):
        app = QApplication.instance() or QApplication([])
        with (
            tempfile.TemporaryDirectory() as config_dir,
            patch(
                "emeet_pixy_control.gui.QSettings",
                return_value=QSettings(
                    str(Path(config_dir) / "settings.ini"), QSettings.IniFormat
                ),
            ),
            patch.object(PixyGUI, "setup_tray"),
            patch.object(PixyGUI, "find_pixy_camera", return_value=None),
            patch.object(PixyGUI, "backend", return_value="OK"),
            patch.object(PixyGUI, "start_camera") as start_camera,
            patch.object(PixyGUI, "stop_camera") as stop_camera,
            patch("emeet_pixy_control.gui.QTimer.singleShot"),
            patch.object(backend, "write_flag"),
            patch.object(backend, "tracking_enabled", return_value=False),
            patch.object(backend, "load_privacy_position", return_value={}),
            patch.object(PixyGUI, "migrate_legacy_settings"),
        ):
            for background in (False, True):
                with self.subTest(background=background):
                    gui = PixyGUI(start_minimized=background)
                    self.assertTrue(gui.preview_released)
                    self.assertEqual(gui.device_label.text(), "Camera unavailable")
                    self.assertEqual(gui.privacy_button.text(), "Privacy: On")
                    self.assertFalse(gui.preview_restore_button.isEnabled())
                    start_camera.assert_not_called()

                    gui.apply_privacy_state(False)
                    start_camera.assert_not_called()
                    self.assertEqual(gui.privacy_button.text(), "Privacy: Off")
                    self.assertTrue(gui.preview_restore_button.isEnabled())

                    gui.toggle_preview()
                    self.assertFalse(gui.preview_released)
                    start_camera.assert_called_once()

                    gui.apply_privacy_state(True)
                    self.assertTrue(gui.preview_released)
                    self.assertFalse(gui.preview_restore_button.isEnabled())
                    self.assertGreaterEqual(stop_camera.call_count, 1)

                    gui.shared_state_timer.stop()
                    gui.deleteLater()
                    start_camera.reset_mock()
            app.processEvents()

    def test_detected_camera_is_displayed_without_starting_preview(self):
        app = QApplication.instance() or QApplication([])
        device = SimpleNamespace(
            description=lambda: "EMEET PIXY: EMEET PIXY",
            videoFormats=lambda: [],
        )
        with (
            tempfile.TemporaryDirectory() as config_dir,
            patch(
                "emeet_pixy_control.gui.QSettings",
                return_value=QSettings(
                    str(Path(config_dir) / "settings.ini"), QSettings.IniFormat
                ),
            ),
            patch.object(PixyGUI, "setup_tray"),
            patch.object(PixyGUI, "find_pixy_camera", return_value=device),
            patch.object(PixyGUI, "backend", return_value="OK"),
            patch.object(PixyGUI, "start_camera") as start_camera,
            patch("emeet_pixy_control.gui.QTimer.singleShot"),
            patch.object(backend, "write_flag"),
            patch.object(backend, "tracking_enabled", return_value=False),
            patch.object(PixyGUI, "migrate_legacy_settings"),
        ):
            gui = PixyGUI()
            self.assertEqual(gui.device_label.text(), "EMEET PIXY: EMEET PIXY")
            start_camera.assert_not_called()
            gui.shared_state_timer.stop()
            gui.deleteLater()
            app.processEvents()

    def test_camera_discovery_ignores_legacy_virtual_device(self):
        virtual = SimpleNamespace(description=lambda: "EMEET PIXY Virtual Camera")
        physical = SimpleNamespace(description=lambda: "EMEET PIXY: EMEET PIXY")
        with patch(
            "emeet_pixy_control.gui.QMediaDevices.videoInputs",
            return_value=[virtual, physical],
        ):
            self.assertIs(PixyGUI.find_pixy_camera(None), physical)


if __name__ == "__main__":
    unittest.main()

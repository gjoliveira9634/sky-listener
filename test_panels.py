import unittest
from unittest.mock import Mock, patch
import listener as app


class PanelTests(unittest.TestCase):
    def setUp(self):
        patches = patch.multiple(
            app,
            icon=Mock(),
            paused=False,
            generation=0,
            report=Mock(),
            reload_phrases=Mock(),
            status=Mock(),
            create=True,
        )
        patches.start()
        self.addCleanup(patches.stop)

    def test_phrases_do_not_touch_capture(self):
        def shown(*args, **kwargs):
            self.assertFalse(app.paused)
            self.assertTrue(app.editing_phrases.is_set())
            self.assertEqual(kwargs["stdin"], app.subprocess.DEVNULL)

        with (
            patch.object(app.subprocess, "run", side_effect=shown),
            patch.object(app, "listening", side_effect=AssertionError),
        ):
            app.enrollment("frases.py")
        app.reload_phrases.assert_called_once()
        app.status.assert_not_called()
        self.assertFalse(app.paused)
        self.assertFalse(app.studio_lock.locked())

    def test_pause_during_edit_is_respected(self):
        with (
            patch.object(
                app.subprocess,
                "run",
                side_effect=lambda *a, **kw: app.toggle(app.icon, None),
            ),
            patch.object(app, "restart_audio"),
        ):
            app.enrollment("frases.py")
        self.assertTrue(app.paused)

    def test_transient_oserror_retries(self):
        with patch.object(
            app.subprocess, "run", side_effect=[OSError(6, "handle"), None]
        ) as run:
            app.enrollment("frases.py")
        self.assertEqual(run.call_count, 2)
        app.icon.notify.assert_not_called()
        self.assertFalse(app.studio_lock.locked())

    def test_failed_launch_allows_next_open(self):
        with patch.object(
            app.subprocess,
            "run",
            side_effect=[OSError(6, "handle"), OSError(6, "handle"), None],
        ):
            app.enrollment("frases.py")
            self.assertFalse(app.paused)
            self.assertFalse(app.studio_lock.locked())
            self.assertIn("código 6", app.report.call_args.args[1])
            app.enrollment("frases.py")
        app.reload_phrases.assert_called_once()
        self.assertFalse(app.editing_phrases.is_set())

    def test_training_handoff_uses_selected_key(self):
        key = "pop_acordacriancapapaichegou"
        steps = []

        def launch(panel, chosen=None):
            steps.append((panel, chosen, app.paused))
            if panel == "frases.py":
                return key

        with (
            patch.object(app, "book", Mock(active={key})),
            patch.object(app, "run_panel", side_effect=launch),
            patch.object(app, "listening", return_value=False),
            patch.object(app, "restart_audio"),
        ):
            app.enrollment("frases.py")
        self.assertEqual(
            steps, [("frases.py", None, False), ("calibrar.py", key, True)]
        )
        self.assertEqual(app.reload_phrases.call_count, 2)
        self.assertFalse(app.paused)
        self.assertFalse(app.studio_lock.locked())

    def test_invalid_or_skipped_training_never_records(self):
        for key in (None, "invalid"):
            with (
                patch.object(app, "run_panel", return_value=key) as panel,
                patch.object(app, "listening") as listening,
            ):
                app.enrollment("frases.py")
                panel.assert_called_once_with("frases.py")
                listening.assert_not_called()
                self.assertFalse(app.paused)

    def test_training_error_retains_prior_pause(self):
        key = "dailybye_tchausky"
        app.paused = True
        with (
            patch.object(app, "run_panel", side_effect=[key, OSError()]),
            patch.object(app, "listening", return_value=False),
            patch.object(app, "restart_audio"),
        ):
            app.enrollment("frases.py")
        self.assertTrue(app.paused)
        self.assertFalse(app.studio_lock.locked())
        self.assertFalse(app.editing_phrases.is_set())

    def test_voice_session_blocks_training_only(self):
        with (
            patch.object(app, "run_panel", return_value="dailybye_tchausky") as panel,
            patch.object(app, "listening", return_value=True),
        ):
            app.enrollment("frases.py")
        panel.assert_called_once_with("frases.py")
        app.reload_phrases.assert_called_once()
        self.assertFalse(app.paused)
        app.icon.notify.assert_called_once()

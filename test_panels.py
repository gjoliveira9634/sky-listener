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

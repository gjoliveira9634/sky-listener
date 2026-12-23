"""Exercise tray actions with disposable settings and no real microphone."""

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import listener as app
import commands


class TrayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.icon = Mock()
        self.user = Mock()
        flags = patch.multiple(
            app,
            folder=root / "profiles",
            references_path=root / "referencias.npz",
            pop_flag=root / "pop-desativado",
            generation=12,
            last=99,
            paused=False,
            profiles={},
            refs=(),
            book=commands.PhraseBook(app.catalog, root / "frases.json"),
            report=Mock(),
            status=Mock(),
            restart_audio=threading.Event(),
            user=self.user,
        )
        flags.start()
        self.addCleanup(flags.stop)
        app.folder.mkdir()
        self.saved = app.folder / "dailybye_tchausky.npz"
        self.keep = app.folder / "unrelated.npz"
        for f in (app.pop_flag, app.references_path, self.saved, self.keep):
            f.touch()
        dialog = patch.object(app.subprocess, "run")
        self.dialog = dialog.start()
        self.addCleanup(dialog.stop)
        app.book.change("daily_skyapareca", "enabled")
        self.menu = app.tray_menu()
        self.items = list(self.menu)

    def test_menu_and_click(self):
        self.assertEqual(
            [x.text for x in self.items],
            ["Configurações", "Resetar", "Restaurar configurações de fábrica…"],
        )
        self.assertIn("Sair", [x.text for x in self.items[0].submenu])
        self.menu(self.icon)
        self.assertTrue(app.paused)
        self.menu(self.icon)
        self.assertFalse(app.paused)
        with app.studio_lock:
            self.menu(self.icon)
            self.assertFalse(app.paused)

    def test_reset_preserves_training(self):
        app.paused = True
        self.items[1](self.icon)
        self.assertTrue(app.paused)
        self.assertTrue(app.restart_audio.is_set())
        self.assertEqual(app.last, 0)
        self.assertTrue(
            all(f.exists() for f in (app.references_path, self.saved, app.pop_flag))
        )
        self.assertIn("daily_skyapareca", app.book.active)
        self.dialog.assert_not_called()

    def test_no_is_default(self):
        self.dialog.return_value.returncode = 0
        self.items[2](self.icon).join(3)
        self.dialog.assert_called_once()
        self.assertTrue(
            self.saved.exists()
            and app.pop_flag.exists()
            and app.references_path.exists()
        )
        self.assertFalse(app.restart_audio.is_set())

    def test_confirm_only_app_files(self):
        self.dialog.return_value.returncode = 42
        self.items[2](self.icon).join(3)
        self.assertTrue(self.keep.exists())
        self.assertFalse(
            any(f.exists() for f in (app.references_path, self.saved, app.pop_flag))
        )
        self.assertEqual(app.book.active, commands.DEFAULTS)
        self.assertFalse(app.book.path.exists())
        self.assertTrue(app.restart_audio.is_set())

    def test_dialog_failure_cancels(self):
        self.dialog.return_value.returncode = 1
        self.items[2](self.icon).join(3)
        self.assertTrue(self.saved.exists())
        self.assertFalse(app.studio_lock.locked())

    def test_no_duplicate_or_blocked_menu(self):
        shown = threading.Event()
        done = threading.Event()

        def wait_for_response(*args, **kwargs):
            shown.set()
            done.wait(2)
            return Mock(returncode=0)

        self.dialog.side_effect = wait_for_response
        thread = self.items[2](self.icon)
        self.assertTrue(shown.wait(1))
        self.assertIsNone(self.items[2](self.icon))
        done.set()
        thread.join(3)
        self.dialog.assert_called_once()
        self.assertFalse(app.studio_lock.locked())
        self.assertTrue(self.saved.exists())

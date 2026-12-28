import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import commands
import listener as app


class Commands(unittest.TestCase):
    def test_catalog_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = commands.PhraseBook(app.catalog, Path(tmp) / "frases.json")
            for key, (group, action, phrase) in app.catalog.items():
                with self.subTest(phrase=phrase):
                    expected = "despedida" if action == "Despedir" else "chamada"
                    if key not in commands.DEFAULTS:
                        self.assertEqual(book.classify(phrase), "desativada")
                        book.change(key, "enabled")
                    self.assertEqual(book.classify(phrase), expected)
                    if key not in commands.DEFAULTS:
                        book.change(key, "deleted")
                        self.assertEqual(book.classify(phrase), "desativada")

    def test_names_and_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = commands.PhraseBook(app.catalog, Path(tmp) / "frases.json")
            for name in ["Sky", "Skydive"]:
                for action, phrases in [
                    ("chamada", commands.GREETINGS),
                    ("despedida", commands.GOODBYES),
                ]:
                    for phrase in phrases:
                        self.assertEqual(book.classify(f"{phrase}, {name}!"), action)
                        self.assertNotEqual(book.classify(f"{name}, {phrase}"), action)
                        self.assertIsNone(book.classify(phrase))
                        self.assertIsNone(book.classify(f"Eu disse {phrase}, {name}"))

    def test_sleep_without_window(self):
        with (
            patch.object(app, "composer", return_value=None),
            patch.object(app, "listening", return_value=False),
            patch.object(app, "activate") as activate,
        ):
            self.assertEqual(app.dismiss(), "Caixa já recolhida")
            activate.assert_not_called()

    def test_do_not_hide_if_still_listening(self):
        with (
            patch.object(app, "composer", return_value=42),
            patch.object(app, "listening", return_value=True),
            patch.object(app, "sky_front", return_value=42),
            patch.object(app, "can_send", return_value=True),
            patch.object(app, "chord", return_value=True) as keys,
            patch.object(app.time, "sleep"),
            patch.object(app, "window_change") as hide,
        ):
            self.assertIn("ainda ativo", app.dismiss())
            keys.assert_called_once_with(42)
            hide.assert_not_called()

    def test_text_only_no_keypress(self):
        with (
            patch.object(app, "composer", side_effect=[42, 42, None]),
            patch.object(app, "listening", return_value=False),
            patch.object(app, "overlays", return_value=[]),
            patch.object(app, "chord") as keys,
            patch.object(app, "window_change", return_value=True) as hide,
        ):
            self.assertEqual(app.dismiss(), "Caixa recolhida")
            keys.assert_not_called()
            hide.assert_called_once_with(42, True)

    def test_private_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            key = "dailybye_tchausky"
            a = np.zeros((25, 785), dtype="f")
            with self.assertRaises(ValueError):
                commands.save_profile(p, "../bad", [a, a], app.catalog)
            commands.save_profile(p, key, [a, a], app.catalog)
            loaded = commands.load_profiles(p, app.catalog)
            self.assertEqual(set(loaded), {key})
            self.assertEqual(
                commands.closest(a, loaded, app.catalog, lambda a, b: 0.21), "Despedir"
            )
            self.assertIsNone(
                commands.closest(a, loaded, app.catalog, lambda a, b: 0.72)
            )
            loaded["daily_skyapareca"] = (a, a)
            self.assertIsNone(
                commands.closest(a, loaded, app.catalog, lambda a, b: 0.25)
            )
            self.assertFalse(list(p.glob("*.wav")))

    def test_voice_pill_releases_mic_before_hiding(self):
        with (
            patch.object(app, "composer", side_effect=[42, 42, None]),
            patch.object(app, "listening", side_effect=[True, False, False, False]),
            patch.object(app, "sky_front", return_value=None),
            patch.object(app, "overlays", return_value=[]),
            patch.object(app.voice_key, "voice_control", return_value=True) as mute,
            patch.object(app, "activate") as activate,
            patch.object(app, "report"),
            patch.object(app, "chord") as keys,
            patch.object(app.time, "sleep"),
            patch.object(app, "window_change", return_value=True) as hide,
        ):
            self.assertEqual(app.dismiss(), "Caixa recolhida")
            mute.assert_called_once()
            hide.assert_called_once_with(42, True)
            keys.assert_not_called()
            activate.assert_not_called()

    def test_orphan_overlay_is_not_success(self):
        with (
            patch.object(app, "composer", side_effect=[42, 42] + [None] * 9),
            patch.object(app, "listening", return_value=False),
            patch.object(app, "overlays", return_value=[23]),
            patch.object(app, "activate") as restore,
            patch.object(app.time, "sleep"),
            patch.object(app, "window_change", return_value=True),
        ):
            self.assertIn("restaurada", app.dismiss())
            restore.assert_called_once()

    def test_studio_pause_and_recovery(self):
        with (
            patch.object(app, "icon", create=True),
            patch.object(app, "listening", return_value=False),
            patch.object(app, "report_profiles"),
            patch.object(app, "status"),
            patch.object(app, "paused", False),
            patch.object(app, "generation", 0),
            patch.object(app, "refs", ()),
            patch.object(app, "profiles", {}),
            patch.object(app, "reload_phrases"),
            patch.object(
                app.subprocess,
                "run",
                side_effect=lambda *a, **kw: self.assertTrue(app.paused),
            ) as run,
        ):
            app.enrollment()
            run.assert_called_once()
            self.assertFalse(app.paused)
            self.assertFalse(app.studio_lock.locked())

    def test_short_goodbye_after_pause(self):
        from types import SimpleNamespace

        model = SimpleNamespace()
        memory = []

        def part(text, stamp):
            model.transcribe = lambda *a, **kw: (
                [SimpleNamespace(text=text, avg_logprob=-0.1, no_speech_prob=0.1)],
                None,
            )
            return app.detect(model, b"\x00\x02" * 11000, memory, 0, stamp)

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(
                app, "book", commands.PhraseBook(app.catalog, Path(tmp) / "prefs")
            ),
            patch.object(app, "profiles", {}),
            patch.object(app, "refs", ()),
        ):
            self.assertNotEqual(part("Tchau!", 1), "despedida")
            self.assertEqual(part("Sky!", 2), "despedida")
            part("Até logo", 3)
            self.assertNotEqual(part("Skydive!", 9), "despedida")

    def test_goodbye_during_startup(self):
        with patch.object(app, "last_open_start", 10), patch.object(app, "last", 13):
            self.assertTrue(app.timely_goodbye(12, 13.5))
            self.assertFalse(app.timely_goodbye(9, 13.5))
            self.assertFalse(app.timely_goodbye(12, 19))

    def test_already_hidden_even_if_helper_did_not_acknowledge(self):
        with (
            patch.object(app, "composer", side_effect=[42, 42, None]),
            patch.object(app, "listening", return_value=False),
            patch.object(app, "window_change", return_value=False),
            patch.object(app, "overlays", return_value=[]),
            patch.object(app.time, "sleep"),
        ):
            self.assertEqual(app.dismiss(), "Caixa recolhida")

    def test_late_window_animation(self):
        with (
            patch.object(app, "composer", side_effect=[42, 42, 42, None]),
            patch.object(app, "listening", return_value=False),
            patch.object(app, "overlays", return_value=[]),
            patch.object(app.time, "sleep"),
            patch.object(app, "window_change", return_value=False) as hide,
        ):
            self.assertEqual(app.dismiss(), "Caixa recolhida")
            hide.assert_called_once()

    def test_com_failure_does_not_lock_commands(self):
        with (
            patch.object(app.comtypes, "CoInitialize", side_effect=OSError()),
            patch.object(app, "report"),
            patch.object(app, "warn_action"),
            patch.object(app, "last", 0),
        ):
            app.farewell()
            self.assertFalse(app.busy.locked())
            app.launch()
            self.assertFalse(app.busy.locked())
            self.assertFalse(app.opening.is_set())

    def test_after_failed_exit_recognizer_can_reopen(self):
        import threading, queue, time

        with (
            patch.object(app, "actions", queue.Queue(2)),
            patch.object(app, "stop", threading.Event()),
            patch.object(app, "status") as status,
            patch.object(app, "icon", create=True) as tray,
            patch.object(app, "dismiss", side_effect=RuntimeError()),
            patch.object(
                app, "open_voice", return_value="Microfone do Skydive ativo"
            ) as open_voice,
            patch.object(app, "report"),
            patch.object(app, "last", 0),
            patch.object(app, "last_open_start", 0),
            patch.object(app, "REPEAT_DELAY", 0),
        ):
            worker = threading.Thread(target=app.action_loop, daemon=True)
            worker.start()
            for action in ["despedida", "chamada"]:
                t = time.monotonic()
                app.actions.put((app.generation, action, t, t, t))
                app.actions.join()
            app.stop.set()
            worker.join(2)
            tray.notify.assert_called_once()
            status.assert_not_called()
            open_voice.assert_called_once()
            self.assertFalse(app.busy.locked())

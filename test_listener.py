"""Offline tests. Do not open the microphone or send any input."""

import unittest
import tempfile
from pathlib import Path
import commands
from unittest.mock import patch

import numpy as np

import listener as app


class WakeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "frases.json"
        book = patch.object(app, "book", commands.PhraseBook(app.catalog, self.path))
        book.start()
        self.addCleanup(book.stop)

    def test_only_eight_defaults(self):
        self.assertEqual(len(app.book.active), 8)
        self.assertEqual(
            [
                p
                for k, (_, action, p) in app.book.selected().items()
                if action == "Abrir"
            ],
            [p + ", Sky" for p in commands.GREETINGS],
        )
        self.assertEqual(
            [
                p
                for k, (_, action, p) in app.book.selected().items()
                if action == "Despedir"
            ],
            [p + ", Sky" for p in commands.GOODBYES],
        )
        for p in (
            "Sky, apareça",
            "Sky, meu filho, apareça",
            "Sky, missão cumprida",
            "Sky, eu lhe invoco",
            "Tchauzinho, Sky",
            "Até amanhã, Skydive",
            "Boa noite, pessoal",
            "Sky, boa noite",
        ):
            self.assertNotIn(app.book.classify(p), ("chamada", "despedida"))
        for ref, p in app.POP:
            self.assertFalse(app.matches(p))

    def test_persistence_and_independence(self):
        key = "daily_skyapareca"
        app.book.change(key, "enabled")
        self.assertTrue(app.matches("Skydive, apareça"))
        self.assertFalse(app.matches("Sky, apareça meu filho"))
        app.book.change(key, "deleted")
        new = commands.PhraseBook(app.catalog, self.path)
        self.assertIn(key, new.deleted)
        self.assertFalse(key in new.active)
        new.change(key, "optional")
        self.assertFalse(key in new.deleted or key in new.active)
        with self.assertRaises(ValueError):
            new.change("greeting_bomdiasky", "deleted")

    def test_corrupt_preferences_fall_back_to_defaults(self):
        self.path.write_text("{broken")
        app.book.reload()
        self.assertEqual(app.book.active, commands.DEFAULTS)

    def test_disabled_profile_cannot_reactivate(self):
        self.assertFalse("pop_acordacriancapapaichegou" in app.book.selected())
        with patch.object(app, "distance", return_value=0.1):
            self.assertFalse(app.reference_hit(None, [None] * 4, app.book.active))
            app.book.change(app.legacy_keys[0], "enabled")
            self.assertTrue(app.reference_hit(None, [None] * 4, app.book.active))

    def test_silence(self):
        detector = app.Detector()
        self.assertTrue(all(detector.push(bytes(960)) is None for _ in range(60)))
        self.assertEqual(app.detect(None, bytes(32000)), "fraco")

    def test_reference_comparison(self):
        rng = np.random.default_rng(7)

        def sample():
            x = rng.normal(size=(45, 785)).astype("f")
            return x / np.linalg.norm(x, axis=1, keepdims=True)

        a, b = sample(), sample()
        self.assertTrue(app.reference_hit(a, [a, a, b, b]))
        self.assertFalse(app.reference_hit(sample(), [a, a, b, b]))


if __name__ == "__main__":
    unittest.main()

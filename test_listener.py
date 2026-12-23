"""Offline tests. Do not open the microphone or send any input."""

import unittest
from unittest.mock import patch

import numpy as np

import listener as app


class WakeTests(unittest.TestCase):
    def setUp(self):
        pop = patch.object(app, "pop_enabled", True)
        pop.start()
        self.addCleanup(pop.stop)

    def test_classics(self):
        self.assertEqual(len(app.phrases), 20)
        for name in ("Sky", "Skydive"):
            for phrase in app.phrases:
                self.assertTrue(app.matches(name + phrase), phrase)
                self.assertFalse(app.matches(name + " não " + phrase), phrase)

    def test_pop_can_be_disabled(self):
        self.assertEqual(len(app.POP), 20)
        for _, phrase in app.POP:
            self.assertTrue(app.matches(phrase), phrase)
            with patch.object(app, "pop_enabled", False):
                self.assertFalse(app.matches(phrase), phrase)
                self.assertTrue(app.matches("Sky, apareça!"))

    def test_address(self):
        for phrase in (
            "Sky, apareça, meu filho!",
            "Sky, meu filho, apareça!",
            "Skydive, venha cá, meu amigo!",
            "Sky, por favor, apareça!",
        ):
            self.assertTrue(app.matches(phrase), phrase)

    def test_unrelated_speech(self):
        for phrase in (
            "Sky",
            "Papai chegou",
            "Acorda, criança",
            "E agora?",
            "Sky, não apareça",
            "Sky, meu filho",
            "Sky, meu filho, não apareça",
            "Eu não tenho a força",
            "É mais de 9 mil",
            "Sky, eu te informo",
        ):
            self.assertFalse(app.matches(phrase), phrase)

    def test_pause_and_expiry(self):
        pending = (3, 1, "inicio_stark")
        self.assertTrue(app.join_call("fim_stark", pending, 3, 3))
        self.assertFalse(app.join_call("fim_chap", pending, 3, 3))
        self.assertFalse(app.join_call("fim_stark", pending, 4, 3))
        self.assertFalse(app.join_call("fim_stark", pending, 3, 7))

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

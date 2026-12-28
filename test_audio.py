"""Simulate Windows input changes without opening a real microphone."""

import unittest
import threading
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch, Mock
import listener as app


class InputTests(unittest.TestCase):
    def test_disconnected_on_start(self):
        stop = threading.Event()
        retry = threading.Event()
        calls = []

        def feed():
            calls.append("open")
            yield ("test", "WASAPI", bytes(960), False)
            stop.set()

        def status(msg, *args):
            calls.append(msg)

        def refresh():
            calls.append("refresh")
            if len(calls) == 1:
                raise app.sd.PortAudioError("no default input", -1)

        with (
            patch.multiple(
                app,
                stop=stop,
                restart_audio=retry,
                model=Mock(),
                decode=Mock(),
                refresh_inputs=refresh,
                microphone=feed,
                report=Mock(),
                status=status,
            ),
            patch.object(retry, "wait", return_value=True),
            patch.object(app.A, "GetMicrophone"),
        ):
            app.capture_loop()
        self.assertEqual(
            calls,
            [
                "refresh",
                "Reconectando microfone…",
                "refresh",
                "open",
                "Escutando • Clique para pausar",
            ],
        )
        self.assertTrue(app.mic_free.is_set())

    def test_failed_wasapi_uses_default(self):
        @contextmanager
        def stream(**kwargs):
            if "device" in kwargs:
                raise app.sd.PortAudioError("bad format")
            kwargs["callback"](
                bytes(960), 480, object(), SimpleNamespace(input_overflow=False)
            )
            yield SimpleNamespace(device=1)

        with (
            patch.object(app, "input_options", return_value=[{"device": 9}, {}]),
            patch.object(app.sd, "RawInputStream", stream),
            patch.object(app.sd, "query_devices", return_value={"name": "test"}),
        ):
            with app.closing(app.microphone()) as source:
                self.assertEqual(next(source), ("test", "padrão", bytes(960), False))

    def test_stalled_input_times_out(self):
        with (
            patch.object(app, "input_options", return_value=[{}]),
            patch.object(app.sd, "RawInputStream"),
            patch.object(app.sd, "query_devices"),
            patch.object(app.queue, "Queue") as make,
        ):
            make.return_value.get.side_effect = app.queue.Empty
            with self.assertRaises(TimeoutError):
                next(app.microphone())
            make.return_value.get.assert_called_once_with(timeout=2.5)

    def test_refresh_restarts_portaudio(self):
        with (
            patch.object(app.sd, "_initialized", 1),
            patch.object(app.sd, "_initialize") as init,
            patch.object(app.sd, "_terminate") as end,
        ):
            app.refresh_inputs()
            end.assert_called_once()
            init.assert_called_once()

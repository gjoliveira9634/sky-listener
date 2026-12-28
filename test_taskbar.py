import unittest
from unittest.mock import Mock, patch
import listener as app


class TaskbarTests(unittest.TestCase):
    def setUp(self):
        context = patch.multiple(
            app,
            hidden_button=None,
            taskbar_handle=Mock(return_value=17),
            set_button=Mock(),
            report=Mock(),
            listening=Mock(return_value=False),
            composer=Mock(return_value=None),
            last=0,
            warn_action=Mock(),
        )
        context.start()
        self.addCleanup(context.stop)

    def test_goodbye_and_reopen(self):
        with patch.object(app, "dismiss", return_value="Caixa recolhida"):
            app.farewell()
        app.set_button.assert_called_once_with(17, False)
        with patch.object(app, "activate") as activate:
            app.show_composer()
            activate.assert_called_once()
        app.set_button.assert_called_with(17, True)
        self.assertIsNone(app.hidden_button)

    def test_no_hide_on_voice_or_visible_editor(self):
        app.listening.return_value = True
        app.taskbar_visible(False)
        app.listening.return_value = False
        app.composer.return_value = 42
        app.taskbar_visible(False)
        app.set_button.assert_not_called()

    def test_no_hide_if_dismiss_failed(self):
        with patch.object(app, "dismiss", return_value="A caixa continua aberta"):
            app.farewell()
        app.set_button.assert_not_called()

    def test_missing_or_replaced_handle(self):
        app.taskbar_handle.return_value = None
        app.taskbar_visible(False)
        app.hidden_button = 17
        app.taskbar_handle.return_value = 123
        app.taskbar_visible(True)
        app.set_button.assert_not_called()

    def test_shell_error_does_not_interrupt_listener(self):
        app.set_button.side_effect = OSError()
        with patch.object(app, "dismiss", return_value="Caixa já recolhida"):
            app.farewell()
        self.assertFalse(app.busy.locked())
        app.warn_action.assert_not_called()

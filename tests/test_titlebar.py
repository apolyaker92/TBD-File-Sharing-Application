import ctypes
import unittest
from unittest.mock import MagicMock, patch

from punchdrop.titlebar import (
    DARK_BACKGROUND,
    DARK_FOREGROUND,
    DWMWA_CAPTION_COLOR,
    DWMWA_TEXT_COLOR,
    LIGHT_BACKGROUND,
    LIGHT_FOREGROUND,
    set_windows_titlebar_theme,
)


class TestWindowsTitlebarTheme(unittest.TestCase):
    def test_sets_caption_and_text_colors_for_both_themes(self):
        dwmapi = MagicMock()
        dwmapi.DwmSetWindowAttribute.return_value = 0
        with patch("ctypes.WinDLL", return_value=dwmapi, create=True):
            set_windows_titlebar_theme(42, dark=False)
            set_windows_titlebar_theme(42, dark=True)

        calls = dwmapi.DwmSetWindowAttribute.call_args_list
        colors = [
            (
                call.args[1],
                ctypes.cast(
                    call.args[2], ctypes.POINTER(ctypes.c_uint32)
                ).contents.value,
            )
            for call in calls
        ]
        self.assertEqual(
            colors,
            [
                (DWMWA_CAPTION_COLOR, LIGHT_BACKGROUND),
                (DWMWA_TEXT_COLOR, LIGHT_FOREGROUND),
                (DWMWA_CAPTION_COLOR, DARK_BACKGROUND),
                (DWMWA_TEXT_COLOR, DARK_FOREGROUND),
            ],
        )

    def test_surfaces_windows_api_errors(self):
        dwmapi = MagicMock()
        dwmapi.DwmSetWindowAttribute.return_value = -1
        with patch("ctypes.WinDLL", return_value=dwmapi, create=True):
            with self.assertRaisesRegex(OSError, "DwmSetWindowAttribute failed"):
                set_windows_titlebar_theme(42, dark=False)


if __name__ == "__main__":
    unittest.main()

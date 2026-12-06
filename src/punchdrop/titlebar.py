# windows hide title bar and set color of title bar text and background
import ctypes
from collections.abc import Callable
from ctypes import wintypes

ColorSetter = Callable[..., int]

DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

LIGHT_BACKGROUND = 0x00FAFAFA
LIGHT_FOREGROUND = 0x000A0A0A
DARK_BACKGROUND = 0x000A0A0A
DARK_FOREGROUND = 0x00FAFAFA


def set_windows_titlebar_theme(hwnd: int, dark: bool) -> None:
    dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
    set_attribute = dwmapi.DwmSetWindowAttribute
    set_attribute.argtypes = (
        wintypes.HWND,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
    )
    set_attribute.restype = ctypes.c_long

    background = DARK_BACKGROUND if dark else LIGHT_BACKGROUND
    foreground = DARK_FOREGROUND if dark else LIGHT_FOREGROUND
    _set_color(set_attribute, hwnd, DWMWA_CAPTION_COLOR, background)
    _set_color(set_attribute, hwnd, DWMWA_TEXT_COLOR, foreground)


def _set_color(
    set_attribute: ColorSetter,
    hwnd: int,
    attribute: int,
    color: int,
) -> None:
    value = ctypes.c_uint32(color)
    result = set_attribute(
        hwnd,
        attribute,
        ctypes.byref(value),
        ctypes.sizeof(value),
    )
    if result < 0:
        error_code = result & 0xFFFFFFFF
        message = f"DwmSetWindowAttribute failed for attribute {attribute} (HRESULT 0x{error_code:08X})."
        raise OSError(message)

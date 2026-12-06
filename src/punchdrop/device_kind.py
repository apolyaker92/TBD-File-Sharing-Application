import ctypes
import subprocess
import sys
from pathlib import Path

from punchdrop.models import DeviceKind


def this_device_kind() -> DeviceKind:
    """Laptop if this computer has a battery, otherwise desktop."""
    try:
        return "laptop" if has_battery() else "desktop"
    except Exception:
        return "unknown"


def has_battery() -> bool:
    if sys.platform == "darwin":
        result = subprocess.run(
            ["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5
        )
        return "InternalBattery" in result.stdout
    if sys.platform == "win32":
        return _windows_has_battery()
    return any(Path("/sys/class/power_supply").glob("BAT*"))


class _PowerStatus(ctypes.Structure):
    _fields_ = [  # pyright: ignore[reportUnannotatedClassAttribute]
        ("ACLineStatus", ctypes.c_byte),
        ("BatteryFlag", ctypes.c_byte),
        ("BatteryLifePercent", ctypes.c_byte),
        ("SystemStatusFlag", ctypes.c_byte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


NO_BATTERY = 128


def _windows_has_battery() -> bool:
    if sys.platform != "win32":
        return False
    status = _PowerStatus()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return False
    return status.BatteryFlag & 0xFF != NO_BATTERY

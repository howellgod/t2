"""
Auto-type a password when a specific USB drive is inserted (Windows).

Overview
--------
- Polls for removable drives at a short interval.
- Matches a target USB by volume label and/or presence of a sentinel file.
- Retrieves a password from an environment variable or a file on the USB.
- Types the password into the currently-focused window and (optionally) presses Enter.

Notes
-----
- Windows only. Run the terminal as Administrator for most reliable global keystrokes.
- Keep your password out of source control. Prefer environment variables.
- Use at your own risk; auto-typing can be triggered in the wrong context if a window has focus.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import sys
import time
from datetime import datetime
from getpass import getpass
from typing import Optional, Tuple

try:
    import psutil  # type: ignore
except Exception as e:  # pragma: no cover - surfaced at runtime
    print("psutil is required. Please install dependencies from requirements.txt.")
    raise


# Optional dependencies for typing/paste
_keyboard = None
_pyperclip = None
try:
    import keyboard  # type: ignore

    _keyboard = keyboard
except Exception:
    _keyboard = None

try:
    import pyperclip  # type: ignore

    _pyperclip = pyperclip
except Exception:
    _pyperclip = None


# Windows drive type constants
DRIVE_UNKNOWN = 0
DRIVE_NO_ROOT_DIR = 1
DRIVE_REMOVABLE = 2
DRIVE_FIXED = 3
DRIVE_REMOTE = 4
DRIVE_CDROM = 5
DRIVE_RAMDISK = 6


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def is_windows() -> bool:
    return os.name == "nt"


def get_drive_type(path: str) -> int:
    """Return the Windows drive type for a drive root like 'E:\\'."""
    if not is_windows():
        return DRIVE_UNKNOWN
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    GetDriveTypeW = kernel32.GetDriveTypeW
    GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
    GetDriveTypeW.restype = ctypes.c_uint
    return int(GetDriveTypeW(path))


def get_volume_info(root_path: str) -> Tuple[Optional[str], Optional[int]]:
    """Return (volume_label, serial_number) for a drive root like 'E:\\'."""
    if not is_windows():
        return None, None

    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    GetVolumeInformationW = kernel32.GetVolumeInformationW

    vol_name_buf = ctypes.create_unicode_buffer(261)
    fs_name_buf = ctypes.create_unicode_buffer(261)
    serial_number = ctypes.c_uint(0)
    max_component_len = ctypes.c_uint(0)
    file_system_flags = ctypes.c_uint(0)

    res = GetVolumeInformationW(
        ctypes.c_wchar_p(root_path),
        vol_name_buf,
        ctypes.sizeof(vol_name_buf),
        ctypes.byref(serial_number),
        ctypes.byref(max_component_len),
        ctypes.byref(file_system_flags),
        fs_name_buf,
        ctypes.sizeof(fs_name_buf),
    )

    if res == 0:
        return None, None

    return vol_name_buf.value or None, int(serial_number.value)


def list_removable_drives() -> list[str]:
    """Return a list of drive roots (e.g., ['E:\\', 'F:\\']) for removable drives."""
    drives: list[str] = []
    for part in psutil.disk_partitions(all=False):
        root = part.device
        # Normalize like 'E:\\'
        if not root.endswith("\\"):
            root = root + "\\"
        try:
            if get_drive_type(root) == DRIVE_REMOVABLE:
                drives.append(root)
        except Exception:
            # Ignore any odd entries we can't query
            continue
    return drives


def drive_matches(
    root: str,
    expect_label: Optional[str],
    sentinel: Optional[str],
) -> bool:
    """Return True if the drive root matches by label and/or sentinel file."""
    # Label check
    if expect_label:
        label, _serial = get_volume_info(root)
        if not label or label.strip().lower() != expect_label.strip().lower():
            return False

    # Sentinel file check (if provided)
    if sentinel:
        sentinel_path = os.path.join(root, sentinel)
        if not os.path.isfile(sentinel_path):
            return False

    return True


def get_password_from_env(env_name: str) -> Optional[str]:
    val = os.environ.get(env_name)
    if val:
        return val
    return None


def get_password_from_file(root: str, relative_file: str) -> Optional[str]:
    abs_path = os.path.join(root, relative_file)
    try:
        with open(abs_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        return content if content else None
    except Exception:
        return None


def get_password_from_local_file(path: str) -> Optional[str]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        return content if content else None
    except Exception:
        return None


def type_text(text: str, press_enter: bool) -> None:
    """Type text into the focused window. Falls back to clipboard paste if available."""
    if _keyboard:
        try:
            _keyboard.write(text, delay=0)
            if press_enter:
                _keyboard.press_and_release("enter")
            return
        except Exception:
            pass

    # Fallback to clipboard + Ctrl+V if possible
    if _pyperclip and _keyboard:
        try:
            _pyperclip.copy(text)
            _keyboard.press_and_release("ctrl+v")
            if press_enter:
                _keyboard.press_and_release("enter")
            return
        except Exception:
            pass

    # Final fallback: best-effort using Windows SendInput via ctypes
    # Implement minimal SendInput for plain ASCII (no IME/Unicode). If it fails, raise.
    try:
        send_text_via_sendinput(text, press_enter)
    except Exception as e:
        raise RuntimeError(
            "Failed to type text. Install 'keyboard' package and run as Administrator."
        ) from e


# Minimal SendInput implementation for fallback
PUL = ctypes.POINTER(ctypes.c_ulong)


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", PUL),
    ]


class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT)]

    _anonymous_ = ("i",)
    _fields_ = [("type", ctypes.c_ulong), ("i", _I)]


def send_key_event(vk: int, flags: int) -> None:
    inp = INPUT()
    inp.type = 1  # INPUT_KEYBOARD
    inp.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=None)
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))  # type: ignore[attr-defined]


def send_text_via_sendinput(text: str, press_enter: bool) -> None:
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    MapVirtualKeyW = user32.MapVirtualKeyW
    # Simple mapping for ASCII letters/numbers/punct via VkKeyScanW
    VkKeyScanW = user32.VkKeyScanW

    KEYEVENTF_KEYUP = 0x0002

    for ch in text:
        code = VkKeyScanW(ord(ch))
        if code == -1:
            continue  # skip characters we can't map
        vk = code & 0xFF
        shift_state = (code >> 8) & 0xFF

        # Handle SHIFT state if needed (bit 0)
        if shift_state & 1:
            send_key_event(0x10, 0)  # SHIFT down

        send_key_event(vk, 0)  # key down
        send_key_event(vk, KEYEVENTF_KEYUP)  # key up

        if shift_state & 1:
            send_key_event(0x10, KEYEVENTF_KEYUP)  # SHIFT up

    if press_enter:
        send_key_event(0x0D, 0)  # Enter down
        send_key_event(0x0D, KEYEVENTF_KEYUP)  # Enter up


def resolve_password(
    *,
    env_name: Optional[str],
    local_file_path: Optional[str],
    pwd_file_relative: Optional[str],
    matched_drive_root: Optional[str],
    interactive: bool,
) -> str:
    # 1) explicit local file (preferred if provided)
    if local_file_path:
        local_val = get_password_from_local_file(local_file_path)
        if local_val:
            return local_val

    # 2) env var
    if env_name:
        env_val = get_password_from_env(env_name)
        if env_val:
            return env_val

    # 3) file on matched drive
    if matched_drive_root and pwd_file_relative:
        file_val = get_password_from_file(matched_drive_root, pwd_file_relative)
        if file_val:
            return file_val

    # 4) interactive prompt (last resort)
    if interactive:
        return getpass("Enter password to type: ")

    raise RuntimeError(
        "No password source available. Set an environment variable, pass --local-password-file, or provide --password-file."
    )


def main(argv: Optional[list[str]] = None) -> int:
    if not is_windows():
        print("This script currently supports Windows only.")
        return 2

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", help="Expected volume label of the USB drive.")
    parser.add_argument(
        "--sentinel",
        help="Relative file to check on the USB root (e.g., 'trigger.txt').",
    )
    parser.add_argument(
        "--password-env",
        default="USB_SECRET",
        help="Environment variable name to read the password from (default USB_SECRET).",
    )
    parser.add_argument(
        "--password-file",
        help="Relative path on the matched USB containing the password (e.g., 'secret.txt').",
    )
    parser.add_argument(
        "--local-password-file",
        help="Absolute or relative path to a local password file (e.g., '.\\USB_Password\\family_pc_password.txt').",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Seconds to wait after detection before typing (default 2.0).",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Polling interval in seconds (default 1.0).",
    )
    parser.add_argument(
        "--enter",
        action="store_true",
        help="Press Enter after typing the password.",
    )
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Keep watching after a successful type (default: exit after first).",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="If no password source is available, prompt interactively.",
    )

    args = parser.parse_args(argv)

    if not args.label and not args.sentinel:
        parser.error("Provide at least one of --label or --sentinel to identify the USB drive.")

    print(f"[{now()}] Watching for removable USB drives...")
    print(
        f"[{now()}] Match conditions: "
        + (
            f"label='{args.label}' "
            if args.label
            else ""
        )
        + (
            f"sentinel='{args.sentinel}'"
            if args.sentinel
            else ""
        )
    )

    matched_once = False
    # Resolve default local password file next to this script if present
    script_dir = os.path.dirname(__file__)
    default_local_pwd = os.path.join(script_dir, "family_pc_password.txt")
    # If user passed a local file, resolve to absolute path; otherwise use default if exists
    if args.local_password_file:
        local_pwd_file = os.path.abspath(os.path.expanduser(args.local_password_file))
    elif os.path.isfile(default_local_pwd):
        local_pwd_file = default_local_pwd
    else:
        local_pwd_file = None
    try:
        while True:
            drives = list_removable_drives()
            for root in drives:
                try:
                    if drive_matches(root, args.label, args.sentinel):
                        if matched_once and not args.persist:
                            continue

                        label, serial = get_volume_info(root)
                        print(
                            f"[{now()}] Matched drive {root} label='{label}' serial={serial}"
                        )
                        time.sleep(max(0.0, float(args.delay)))

                        password = resolve_password(
                            env_name=args.password_env,
                            local_file_path=local_pwd_file,
                            pwd_file_relative=args.password_file,
                            matched_drive_root=root,
                            interactive=args.interactive,
                        )

                        type_text(password, press_enter=args.enter)
                        print(f"[{now()}] Password typed.")

                        matched_once = True
                        if not args.persist:
                            return 0
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    # Continue polling on transient errors
                    print(f"[{now()}] Warning: {e}")
                    continue

            time.sleep(max(0.1, float(args.interval)))
    except KeyboardInterrupt:
        print(f"[{now()}] Exiting by user request.")
        return 130


if __name__ == "__main__":
    sys.exit(main())

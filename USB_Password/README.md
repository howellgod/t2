# USB Auto Password Typer (Windows)

Automatically types a stored password into the *currently focused* window when a specific USB drive is inserted.

## How It Works
1. Polls removable drives every `--interval` seconds.
2. Identifies the target USB by **volume label** (`--label`) and/or a **sentinel file** (`--sentinel`).
3. Retrieves the password from:
   - A local file (explicit `--local-password-file`) or an auto-detected `family_pc_password.txt` placed next to the script, OR
   - Environment variable (default: `USB_SECRET` via `--password-env`), OR
   - A file on the USB (`--password-file`), OR
   - Interactive prompt (`--interactive` flag).
4. Waits `--delay` seconds to allow you to focus the correct window.
5. Types the password (optionally presses Enter with `--enter`).
6. Exits after success unless `--persist` is used.

## Install Dependencies
```powershell
python -m pip install -r requirements.txt
```
If you have multiple Python versions, use the full path or `py -3` launcher.

## Set the Password Securely
Prefer an environment variable rather than a file:
```powershell
setx USB_SECRET "YourPasswordHere"
# IMPORTANT: Close and reopen terminals to see the new variable.
```
To remove later:
```powershell
reg delete HKCU\Environment /F /V USB_SECRET
```
(That deletes the persistent user-level env var.)

Alternatively, place a file (e.g. `secret.txt`) at the root of the USB and pass `--password-file secret.txt`.

## Recommended USB Identification
- Easiest: Assign a unique **volume label** (e.g., `MyAuthKey`). In Windows Explorer, right-click the drive → Rename.
- Extra safety: Add a small sentinel file (e.g., `trigger.txt`). Create with a single line of text.

Run script with both label and sentinel (stricter match):
```powershell
python .\auto_type_usb_password.py --label MyAuthKey --sentinel trigger.txt --enter
```

## Full CLI
```text
--label <LABEL>           Expected volume label of the USB drive.
--sentinel <FILE>         Relative file to check at drive root.
--local-password-file <P> Absolute or relative path to a local password file.
--password-env <NAME>     Env var name (default USB_SECRET).
--password-file <FILE>    Relative file on USB containing password.
--delay <SECONDS>         Wait before typing (default 2.0).
--interval <SECONDS>      Poll interval (default 1.0).
--enter                   Press Enter after typing.
--persist                 Keep watching after success.
--interactive             Prompt for password if not found.
```

## Example Scenarios
Type password once when USB inserted:
```powershell
python .\auto_type_usb_password.py --label MyAuthKey --enter
```
Keep watching (e.g., for repeated logins):
```powershell
python .\auto_type_usb_password.py --label MyAuthKey --persist --enter
```
Use sentinel file only:
```powershell
python .\auto_type_usb_password.py --sentinel trigger.txt --interactive
```

Use a local password file next to the script (auto-detected):
```powershell
# Place a file named family_pc_password.txt alongside auto_type_usb_password.py
python .\auto_type_usb_password.py --label MyAuthKey --enter
```

Or specify a local file explicitly:
```powershell
python .\auto_type_usb_password.py --label MyAuthKey --local-password-file .\USB_Password\family_pc_password.txt --enter
```

## Security Considerations
- Anyone with physical access could trigger auto-typing in an unintended window.
- Environment variables can be read by other processes under your user account.
- A password file on the USB can be copied; prefer env var.
- Do **not** run this script on shared or untrusted machines.
- Consider adding a manual hotkey instead of auto-typing for higher control.

## Troubleshooting
| Issue | Cause | Fix |
|-------|-------|-----|
| Password not typed | Missing admin privileges | Run PowerShell as Administrator (for keyboard injection reliability). |
| Script never matches | Wrong label or sentinel name | Verify drive label in Explorer; ensure sentinel filename exactly matches. |
| Env var not found | New terminal not launched | Open a new PowerShell after using `setx`. |
| Wrong window typed into | Focus changed during delay | Increase `--delay` and ensure correct window is active. |
| Non-ASCII chars garbled | Fallback path used | Ensure `keyboard` package installed; avoid SendInput fallback. |

## Uninstall / Cleanup
Remove the environment variable if set (see above) and delete the script directory.

## Auto-deploy (run at logon)
You can set this up to auto-run at user logon via a Scheduled Task:

1) Configure label/sentinel inside `install_auto_run.ps1` if needed.

2) Run the installer script:
```powershell
PowerShell -ExecutionPolicy Bypass -File .\USB_Password\install_auto_run.ps1
```

This copies the script into `%LOCALAPPDATA%\UsbPwdTyper` and creates a per-user Scheduled Task named `UsbPasswordTyper` that launches the watcher at logon.

To start immediately without logging off:
```powershell
Start-ScheduledTask -TaskName UsbPasswordTyper
```

To uninstall later:
```powershell
PowerShell -ExecutionPolicy Bypass -File .\USB_Password\uninstall_auto_run.ps1
```

## Future Improvements
- Optional toast notification before typing.
- Hotkey-based trigger instead of immediate typing.
- Logging to file with rotation.
- Hash-based USB identity (volume serial) plus replay protection.

---
**Use responsibly.** This is a convenience tool; treat your password as sensitive data.

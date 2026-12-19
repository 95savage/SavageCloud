"""Register the browser native messaging launcher, without an autostart entry."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

NAME = "com.savagecloud.launcher"
ROOT = Path(__file__).resolve().parent
if os.name != "nt":
    raise SystemExit("Windows only.")
import winreg

KEYS = [
    r"Software\Microsoft\Edge\NativeMessagingHosts" + "\\" + NAME,
    r"Software\Google\Chrome\NativeMessagingHosts" + "\\" + NAME,
]

if "--remove" in sys.argv:
    for key in KEYS:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
        except FileNotFoundError:
            pass
    (ROOT / "native_host.json").unlink(missing_ok=True)
    print("SavageCloud native launcher unregistered.")
    raise SystemExit(0)

public = base64.b64decode(json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))["key"])
identifier = "".join(chr(97 + int(char, 16)) for char in hashlib.sha256(public).hexdigest()[:32])
host = ROOT / "native_host.json"
host.write_text(json.dumps({
    "name": NAME,
    "description": "SavageCloud on-demand launcher",
    "path": str(ROOT / "native-host.bat"),
    "type": "stdio",
    "allowed_origins": ["chrome-extension://" + identifier + "/"],
}, indent=2, ensure_ascii=True), encoding="utf-8")
for key in KEYS:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as handle:
        winreg.SetValueEx(handle, "", 0, winreg.REG_SZ, str(host))
print("Native launcher registered for Edge and Chrome.")
print("No Windows startup entry was created.")
print("Extension directory:", ROOT / "extension")
print("Expected extension ID:", identifier)

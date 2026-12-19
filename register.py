"""Register the local browser native messaging launcher (no Windows autostart)."""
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

# Chromium forks may also use the Chrome registration as a fallback.
CHROMIUM_KEYS = [
    r"Software\Microsoft\Edge\NativeMessagingHosts",
    r"Software\Google\Chrome\NativeMessagingHosts",
    r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts",
    r"Software\Vivaldi\NativeMessagingHosts",
    r"Software\Opera Software\NativeMessagingHosts",
    r"Software\Opera Software\Opera Stable\NativeMessagingHosts",
]
FIREFOX_KEY = r"Software\Mozilla\NativeMessagingHosts"


def host_key(base):
    return base + "\\" + NAME


if "--remove" in sys.argv:
    for key in CHROMIUM_KEYS + [FIREFOX_KEY]:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, host_key(key))
        except FileNotFoundError:
            pass
    for filename in ("native_host.json", "native_host_firefox.json"):
        (ROOT / filename).unlink(missing_ok=True)
    print("SavageCloud native launcher unregistered.")
    raise SystemExit(0)


def write_host(filename, permissions, keys):
    host = ROOT / filename
    host.write_text(json.dumps({
        "name": NAME,
        "description": "SavageCloud on-demand launcher",
        "path": str(ROOT / "native-host.bat"),
        "type": "stdio",
        **permissions,
    }, indent=2, ensure_ascii=True), encoding="utf-8")
    for base in keys:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, host_key(base)) as handle:
            winreg.SetValueEx(handle, "", 0, winreg.REG_SZ, str(host))


public = base64.b64decode(json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))["key"])
identifier = "".join(chr(97 + int(char, 16)) for char in hashlib.sha256(public).hexdigest()[:32])
gecko_id = json.loads((ROOT / "extension-firefox" / "manifest.json").read_text(encoding="utf-8"))["browser_specific_settings"]["gecko"]["id"]
write_host("native_host.json", {"allowed_origins": ["chrome-extension://" + identifier + "/"]}, CHROMIUM_KEYS)
write_host("native_host_firefox.json", {"allowed_extensions": [gecko_id]}, [FIREFOX_KEY])
print("Native launcher registered for Chromium browsers and Firefox.")
print("No Windows startup entry was created.")
print("Chromium extension directory:", ROOT / "extension")
print("Expected Chromium extension ID:", identifier)
print("Firefox test extension directory:", ROOT / "extension-firefox")

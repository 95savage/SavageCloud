"""Register the local native messaging launcher, without Windows autostart."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path

NAME = "com.savagecloud.launcher"
ROOT = Path(__file__).resolve().parent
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


def manifests(root):
    root = Path(root).resolve()
    public = base64.b64decode(json.loads((root / "extension" / "manifest.json").read_text(encoding="utf-8"))["key"])
    identifier = "".join(chr(97 + int(char, 16)) for char in hashlib.sha256(public).hexdigest()[:32])
    gecko_id = json.loads((root / "extension-firefox" / "manifest.json").read_text(encoding="utf-8"))["browser_specific_settings"]["gecko"]["id"]
    common = {"name": NAME, "description": "SavageCloud on-demand launcher",
              "path": str(root / "native-host.bat"), "type": "stdio"}
    return [
        ("native_host.json", {**common, "allowed_origins": ["chrome-extension://" + identifier + "/"]}, CHROMIUM_KEYS),
        ("native_host_firefox.json", {**common, "allowed_extensions": [gecko_id]}, [FIREFOX_KEY]),
    ]


def register(root):
    import winreg
    root = Path(root).resolve()
    for filename, data, keys in manifests(root):
        host = root / filename
        host.write_text(json.dumps(data, indent=2, ensure_ascii=True), encoding="utf-8")
        for base in keys:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, host_key(base)) as handle:
                winreg.SetValueEx(handle, "", 0, winreg.REG_SZ, str(host))
    print("Native launcher registered. No Windows startup entry was created.")


def unregister(root):
    import winreg
    root = Path(root).resolve()
    expected = [os.path.normcase(str(root / f)) for f in ("native_host.json", "native_host_firefox.json")]
    for key in CHROMIUM_KEYS + [FIREFOX_KEY]:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, host_key(key)) as handle:
                value, _ = winreg.QueryValueEx(handle, "")
            if isinstance(value, str) and os.path.normcase(os.path.abspath(value)) in expected:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, host_key(key))
        except FileNotFoundError:
            pass
    for filename in ("native_host.json", "native_host_firefox.json"):
        (root / filename).unlink(missing_ok=True)
    print("SavageCloud native launcher unregistered from:", root)


def main():
    if os.name != "nt":
        raise SystemExit("Windows only.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--remove", action="store_true")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    (unregister if args.remove else register)(args.root)


if __name__ == "__main__":
    main()

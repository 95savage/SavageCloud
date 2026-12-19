"""Copy only the runnable package into a stable per-user Windows location."""
from pathlib import Path
import os
import shutil
import socket
import tempfile
import time
import register

SOURCE = Path(__file__).resolve().parent
APP_FILES = ("main.py", "native_launcher.py", "native-host.bat", "register.py", "settings.json",
             "DEBUG.bat", "UNREGISTER.bat")
EXT_FILES = ("manifest.json", "worker.js", "media.js", "player.js", "status.html", "status.js")
RUNTIME_FILES = tuple(Path(p) for p in APP_FILES) + tuple(
    Path(folder) / name for folder in ("extension", "extension-firefox") for name in EXT_FILES
)
MARKER = ".savagecloud-install"


def copy_runtime(source, target):
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target:
        # Running from the managed folder needs no copy.
        return
    for rel in RUNTIME_FILES:
        if not (source / rel).is_file():
            raise FileNotFoundError("Missing release file: " + str(rel))
    target.mkdir(parents=True, exist_ok=True)
    if not (target / MARKER).exists() and any(target.iterdir()):
        raise OSError("Installation folder is not empty and is not a managed SavageCloud install: " + str(target))
    # Validate and stage only explicit runtime files. No archives, tests, docs,
    # source debug logs, or generated registry manifests are copied.
    with tempfile.TemporaryDirectory(prefix="SavageCloud-setup-", dir=target.parent) as staged:
        stage = Path(staged)
        for rel in RUNTIME_FILES:
            if rel == Path("settings.json") and (target / rel).is_file():
                continue  # retain the user's Discord settings on upgrade
            dst = stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / rel, dst)
        (target / MARKER).write_text("SavageCloud per-user install\n", encoding="utf-8")
        for rel in RUNTIME_FILES:
            src = stage / rel
            if not src.exists():
                continue
            dst = target / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(src, dst)


def bridge_running():
    try:
        with socket.create_connection(("127.0.0.1", 18745), timeout=0.15):
            return True
    except OSError:
        return False


def main():
    if os.name != "nt":
        raise SystemExit("SavageCloud setup is Windows only.")
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise SystemExit("LOCALAPPDATA is not set.")
    target = Path(local) / "SavageCloud"
    if bridge_running():
        print("Close SoundCloud in every browser. Waiting for the old bridge to exit...", flush=True)
        deadline = time.monotonic() + 20
        while bridge_running() and time.monotonic() < deadline:
            time.sleep(0.5)
        if bridge_running():
            raise SystemExit("Port 18745 is still in use. Close SoundCloud and run REGISTER.bat again.")
    copy_runtime(SOURCE, target)
    register.register(target)
    print("\nSetup complete. Installed to:", target)
    print("Load or reload this extension in your browser:", target / "extension")
    print("Firefox temporary add-on:", target / "extension-firefox" / "manifest.json")
    print("After loading the extension from the installed folder, you may delete the downloaded ZIP and its extracted folder.")
    print("Keep the installed folder in LocalAppData. Do not load the extension from the downloaded copy.")
    try:
        os.startfile(str(target))
    except OSError:
        pass


if __name__ == "__main__":
    main()

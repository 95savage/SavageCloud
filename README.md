# SavageCloud — SoundCloud Rich Presence
[Download the latest release](https://github.com/95savage/SavageCloud/releases/latest)

Show what you are listening to on SoundCloud in Discord. SavageCloud v2.3 targets the Windows desktop Discord client (classic and Phoenix), normal SoundCloud tabs and installed SoundCloud web apps (PWAs). It runs on demand, with no permanent service or Windows startup entry.

## Features

- Listening activity with track title, artist, cover and progress. Track and artist names link to their SoundCloud pages when available.
- Click the track cover to open the song; click the small SavageCloud logo to visit this repository.
- When paused (up to 10 minutes) or exploring SoundCloud, click the large SavageCloud logo or the SavageCloud title to visit this repository.
- Preserves the session timer, clears activity when the last SoundCloud tab closes, and reconnects if Discord restarts.
- Classic Discord receives the large-logo tooltip; Phoenix and unidentified clients use a compact layout by default because Phoenix can render that tooltip as a duplicate third line. The small logo always includes hover text in the full payload.
- No tokens, passwords, Discord developer account, Nitro, or extra Python packages are needed.

## Requirements

- Windows 10 or 11.
- [Python 3.14 for Windows](https://www.python.org/downloads/), with the Python launcher (`py`).
- A logged-in **desktop Discord app** (the Discord web client cannot receive local RPC). Official Discord is the primary protocol target; Phoenix is supported via compatibility mode. End-to-end validation on Windows is still needed for v2.3.
- A supported browser and the SavageCloud extension in the same profile where SoundCloud runs.

## Install (once)

1. Open [Releases](https://github.com/95savage/SavageCloud/releases/latest). Under **Assets**, download **Source code (zip)**. This archive includes the complete runnable Python application, browser extensions and setup scripts; no separate executable is needed.
2. Extract the ZIP. Keep the extracted folder in a permanent location, e.g. `Documents\SavageCloud`. Do not run the scripts from inside the ZIP.
3. Install Python 3.14 if necessary. In Command Prompt, run `py -3.14 --version` to confirm it is available.
4. Double-click **REGISTER.bat** in the extracted folder. This creates the current-user native messaging registrations; it does not install any browser extension or start a Windows service. Close the console after it reports success.
5. Open the extensions page in your browser and enable **Developer mode**:
   - Microsoft Edge: `edge://extensions`
   - Google Chrome: `chrome://extensions`
   - Brave: `brave://extensions`
   - Vivaldi: `vivaldi://extensions`
   - Opera / Opera GX: `opera://extensions`
6. Select **Load unpacked**, then choose the **extension** folder inside SavageCloud (not the outer folder).
7. Open the desktop Discord app. In Discord's **User Settings → Activity Privacy**, make sure activity sharing is enabled.
8. Open or reload [SoundCloud](https://soundcloud.com/) in your browser or installed SoundCloud app. Play a song. SavageCloud launches in the background automatically. No need to manually start Python or run REGISTER every time.

Use the extension in each browser/profile in which you listen. Edge and Chrome are the primary browser targets. Brave, Vivaldi and Opera/GX have native host registrations but have not been tested end-to-end. Browser policies may prevent loading unpacked extensions.

### Firefox (experimental)

Run REGISTER as above. Open `about:debugging#/runtime/this-firefox`, choose **Load Temporary Add-on**, and select `extension-firefox/manifest.json`. Reload SoundCloud. The temporary extension disappears when Firefox restarts; permanent installation in standard Firefox requires Mozilla signing. This build is experimental.

## Discord compatibility

SavageCloud uses Discord's local named-pipe RPC with the application ID, not account credentials. The same integration can connect to both classic Discord and Phoenix. In `settings.json`, the default `"discord_client": "auto"` tries to identify the running Discord client from its IPC server process path. On classic Discord it sends timestamps in epoch seconds, as documented by Discord RPC; on Phoenix it retains the millisecond payload used in earlier SavageCloud builds.

If automatic detection is incorrect, close all SoundCloud tabs and wait 15 seconds, then edit `settings.json`:
- `"discord_client": "classic"` for the standard desktop Discord client.
- `"discord_client": "phoenix"` for Phoenix.
- `"discord_client": "auto"` to detect automatically.

The `"large_logo_tooltip": "auto"` setting enables the tooltip on classic and suppresses it on Phoenix or an unidentified client to avoid the extra third line. Set it to `true` to force the tooltip (the third line may return in Phoenix), or `false` for a compact card on any client. The large logo and the title still receive the GitHub URL in compact mode. The track cover never receives a track-name tooltip. Some client versions may render or ignore clickable URLs differently; if the RPC server rejects newer fields, SavageCloud attempts a reduced payload and records the compatibility level in its log.

## Update from an earlier version

1. Close all SoundCloud tabs and any SoundCloud app windows. Wait 15 seconds to let the old background process exit.
2. Download the new release ZIP and extract it over your existing project folder (or choose a new permanent folder).
3. Run the new `REGISTER.bat` once. Reload SavageCloud Bridge in your browser; if the path changed, remove the old extension and load the new `extension` folder instead.
4. Reopen SoundCloud. Check `SavageCloud.log` for the new version if needed.

## Troubleshooting

- **No activity:** make sure Discord is running as a desktop app, activity sharing is on, and SoundCloud is open in the browser profile with the extension. Reload SoundCloud.
- **Browser bridge connection failed:** open the SavageCloud Bridge extension popup. Check its diagnostic message. Confirm Python 3.14 is installed, run REGISTER again and reload the extension.
- **Still not working:** close SoundCloud and wait 15 seconds, then run `DEBUG.bat` for a visible Python console. Open SoundCloud and check the `[Discord]` and `[SoundCloud]` lines. Close the console after testing. Alternatively inspect `SavageCloud.log`.
- **Wrong timestamp or duplicate third line:** set the Discord compatibility mode as described above. The app cannot control how the Discord client renders a tooltip independently of that field.
- **Discord closed:** launch it again; SavageCloud will retry while SoundCloud remains open.
- **No logo / links not clickable:** update the Discord client if possible. These UI behaviors are rendered by Discord, not by SavageCloud.

## Privacy

Playback metadata is read only on SoundCloud pages and sent to a local Python bridge on 127.0.0.1. Discord receives the activity through its local IPC connection. No credentials are needed. The fixed bridge header is a public local protocol marker, not a secret or protection against programs running on the same PC. Debug logs may contain track names, so review them before sharing.

## Uninstall

Close SoundCloud in every browser and wait for the background process to exit. Remove the SavageCloud Bridge extensions from all browser profiles. Run `UNREGISTER.bat` and delete the extracted project folder if desired.

# SavageCloud v2.0 — Personal, on demand

SoundCloud Rich Presence for Discord on Windows. No Windows autostart, no permanent background service, no extra Python packages.

## One-time setup (Windows, Python 3.14)

1. Keep this folder in a stable location and run `REGISTER.bat` once. It registers a local native messaging host for Edge and Chrome, with only this extension's ID allowed.
2. Go to `edge://extensions` (or `chrome://extensions`) in the browser profile where SoundCloud runs. Enable Developer Mode and load the unpacked `extension` folder.
3. Open SoundCloud. Its extension starts SavageCloud silently when necessary; close SoundCloud and the activity is cleared, then the Python process exits.

Nothing is added to Windows startup. No separate start button or installation of Python libraries is needed. If the project folder moves, run REGISTER again and reload the extension from the new location.

On-demand activation is available when the extension and its native messaging registration are enabled. Browser policies, disabled extensions, or a stopped Discord client may prevent immediate activity; the app reconnects while SoundCloud is open.

The playing card uses two text lines with direct track/artist links, cover artwork, progress, and a small SavageCloud badge. Only the small badge has hover text; the cover has none (to prevent the extra text line in Phoenix).
Paused and exploring modes keep the total session timer. With no SoundCloud tab, the activity clears within roughly eight seconds in the fallback case.

## Remove

Close SoundCloud, remove the extension, then run `UNREGISTER.bat`. Delete the project folder if desired. Debug logs are written locally to SavageCloud.log; they are excluded from Git.

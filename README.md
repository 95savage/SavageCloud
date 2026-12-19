# SavageCloud v2.1 — Personal, on demand

SoundCloud Rich Presence for Discord on Windows. Supports normal SoundCloud tabs and installed browser apps (PWA). No Windows autostart, no permanent background service, no extra Python packages.

## One-time setup (Windows, Python 3.14)

1. Download the repository: **Code → Download ZIP**. Extract it to a stable location.
2. Run `REGISTER.bat` once. The script registers a local native messaging launcher without installing extensions or creating an autostart entry.
3. Open the extensions page in each browser/profile where you listen to SoundCloud. Turn on Developer Mode and use **Load unpacked**, selecting the `extension` folder:
   - Edge: `edge://extensions`
   - Chrome: `chrome://extensions`
   - Brave: `brave://extensions`
   - Vivaldi: `vivaldi://extensions`
   - Opera / Opera GX: `opera://extensions`
4. Open or reload https://soundcloud.com in a regular tab or in the installed SoundCloud app. SavageCloud starts silently when needed, reconnects to Discord, and clears activity when the last SoundCloud tab closes. The Python process then exits.

Edge and Chrome are the primary targets; Brave, Vivaldi and Opera/GX use the same Chromium extension and additional native host registrations, but these forks have not been tested end-to-end. Other Chromium forks can work if they support unpacked MV3 extensions and the compatible native messaging registration. This is not universal support for every browser.

### Firefox (experimental)

The separate `extension-firefox` directory contains a Firefox build with its own native messaging manifest and extension ID. In a recent Firefox, open `about:debugging#/runtime/this-firefox`, choose **Load Temporary Add-on**, and select `extension-firefox/manifest.json`. Reload SoundCloud. Temporary add-ons are removed when Firefox restarts; persistent use in stable Firefox requires Mozilla signing of the extension. This build has not been tested on Windows Firefox.

## Updating / troubleshooting

Keep the folder in one location. If updating an earlier version or moving the project, close SoundCloud, run REGISTER again from the new folder, remove the old SavageCloud extension or reload it if the path is unchanged, and load the current extension. Reload open SoundCloud tabs. Each browser/profile needs the extension once. No need to enable unrelated permissions or change browser security settings.

If presence doesn't appear, click SavageCloud Bridge in the browser to inspect the diagnostic result. Native messaging registration or browser policies can prevent launch. Discord must be running and activity sharing enabled. Closing all SoundCloud tabs clears activity (normally immediately to a few seconds; unexpected browser termination relies on the heartbeat timeout). Browser throttling or suspension can affect detection.

The playing card uses two text lines with direct track/artist links, cover artwork, progress, and a small SavageCloud badge. Only the small badge has hover text; the cover has none (to prevent the extra text line in Phoenix). Paused and exploring modes retain the session timer. Multiple browser profiles have separate source IDs, so closing one does not clear another's playback.

## Remove

Close SoundCloud in every browser, remove their SavageCloud extensions, then run `UNREGISTER.bat`. Delete the project folder if desired. Debug logs are written locally to SavageCloud.log; they are excluded from Git.

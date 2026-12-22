# SavageCloud — SoundCloud Rich Presence
[Download the latest release](https://github.com/95savage/SavageCloud/releases/latest)

Show what you are listening to on SoundCloud in Discord. SavageCloud v2.6.2 targets the Windows desktop Discord client (classic and Phoenix), normal SoundCloud tabs and installed SoundCloud web apps (PWAs). It runs on demand, with no permanent service or Windows startup entry. Setup installs only the files it needs in `%LOCALAPPDATA%\SavageCloud`, allowing you to remove the original download.

## Features

- Listening activity with track title, artist, cover and progress. Track and artist names link to their SoundCloud pages when available.
- Click the track cover to open the song; click the small SavageCloud logo to visit this repository.
- When paused (up to 10 minutes) or exploring SoundCloud, click the large SavageCloud logo or the SavageCloud title to visit this repository.
- Consecutive plays of the same track are counted from observed progress. Starting on play 3, SavageCloud displays `×3 on repeat`, then `×4 on repeat`, etc. Changing tracks resets the streak; pausing does not. On Phoenix the count is sent as the cover caption (which can render beneath the artist); on classic Discord it is appended to the artist because there is no independent third text field. A replay requires observed progress through most of the previous play and a near-end to near-start transition; rapid scrubbing is not counted as a normal replay. Counts are per SoundCloud tab and last for that session.
- **Weekly top artist:** plays are counted locally in calendar weeks using your PC’s local date, beginning with your first qualifying play after installation. Every Monday at 00:00, the previous week ends and the new week begins. The previous completed week’s most-played artist receives the suffix `• #1 last week` while you play their tracks. If the same artist wins consecutive completed weeks, the badge grows to `• #1 for 2 weeks`, `• #1 for 3 weeks`, etc. A different winner starts a new streak. The current week’s plays cannot change the displayed winner until the next Monday. A week with no qualifying plays breaks the streak. The existing track repeat counter is independent. Names are case-insensitive (e.g. Radik and radik). Collaborations listed in the artist field (for example `niq, Radik`, or common separators such as ` & `, ` x ` and ` feat. `) give one play to every distinct credited artist and show the weekly badge if any credited artist is the reigning winner. Splitting is based on display names, not verified SoundCloud artist IDs, so ambiguous punctuation in an artist’s actual name may be interpreted as a collaboration. A play qualifies after 30 seconds of observed forward playback, or half of a track shorter than 60 seconds; pause, seeks and repeated snapshots do not add plays. Verified replays can qualify again. A tie is resolved alphabetically by normalized artist name. No badge is shown if the previous week had no recorded plays. A play is assigned to the week in which it qualifies; a track already counted before midnight is not counted again simply because Monday begins. Existing v2.6.0 and v2.6.1 totals are migrated automatically: stored collaboration counts are distributed in full to each distinct artist and combined with their individual totals. The migration is saved in a new format and never adds the same old counts again on restart. Archived weeks for which only the winner name was retained cannot be recalculated; their winner names are preserved. Older data already discarded cannot be recovered.
- A **Download SavageCloud** button on every activity links to the latest release. Depending on Discord client/version the button may appear only in the full profile; older RPC clients may reject it.
- Preserves the session timer, clears activity when the last SoundCloud tab closes, and reconnects if Discord restarts.
- Classic Discord receives the large-logo tooltip; Phoenix and unidentified clients use a compact layout by default because Phoenix can render that tooltip as a duplicate third line. The small logo always includes hover text in the full payload.
- No tokens, passwords, Discord developer account, Nitro, or extra Python packages are needed.

## Requirements

- Windows 10 or 11.
- [Python 3.14 for Windows](https://www.python.org/downloads/), with the Python launcher (`py`).
- A logged-in **desktop Discord app** (the Discord web client cannot receive local RPC). Official Discord is the primary protocol target; Phoenix is supported via compatibility mode. End-to-end validation on Windows is still needed for v2.6.2.
- A supported browser and the SavageCloud extension in the same profile where SoundCloud runs.

## Install (once)

1. Open [Releases](https://github.com/95savage/SavageCloud/releases/latest). Under **Assets**, download **Source code (zip)**. The ZIP contains everything needed for setup except Python itself.
2. Extract the ZIP anywhere (for example, Downloads). Do not run the scripts from inside the ZIP.
3. Install Python 3.14 if needed. In Command Prompt, run `py -3.14 --version` to verify it is available.
4. Close SoundCloud in all browser windows. Double-click **REGISTER.bat** in the extracted folder. It copies only the runtime into `%LOCALAPPDATA%\SavageCloud` and registers the local native messaging host. No administrator rights or startup task is required. A window with the installed folder opens when setup finishes.
5. Open the extensions page in the browser profile where SoundCloud runs and enable **Developer mode**:
   - Microsoft Edge: `edge://extensions`
   - Google Chrome: `chrome://extensions`
   - Brave: `brave://extensions`
   - Vivaldi: `vivaldi://extensions`
   - Opera / Opera GX: `opera://extensions`
6. If you used a version before 2.4, remove the old SavageCloud extension first. Choose **Load unpacked**, and select the installed folder `%LOCALAPPDATA%\SavageCloud\extension` (paste the path into Explorer if necessary). **Do not select the extension from Downloads.** Repeat in each browser/profile you use.
7. Open desktop Discord and enable activity sharing in **User Settings → Activity Privacy**.
8. Open or reload [SoundCloud](https://soundcloud.com/) or the installed SoundCloud app. Play a song and verify the presence.
9. After confirming the extension is loaded from the installed folder, you can safely delete the original ZIP and its extracted download folder. Keep `%LOCALAPPDATA%\SavageCloud` and Python installed. REGISTER is not needed again until an update or repair. Temporary setup files are automatically cleaned; documentation, tests and setup-only scripts are not copied into the installed folder.

Edge and Chrome are the primary browser targets. Brave, Vivaldi and Opera/GX have native host registrations but have not been tested end-to-end. Browser policies may prevent loading unpacked extensions.

### Firefox (experimental)

Run REGISTER as above. Open `about:debugging#/runtime/this-firefox`, choose **Load Temporary Add-on**, and select the installed `%LOCALAPPDATA%\SavageCloud\extension-firefox\manifest.json`. Reload SoundCloud. The temporary extension disappears when Firefox restarts; permanent installation in standard Firefox requires Mozilla signing.

## Discord compatibility

SavageCloud uses Discord's local named-pipe RPC with the application ID, not account credentials. The same integration can connect to both classic Discord and Phoenix. In `settings.json`, the default `"discord_client": "auto"` tries to identify the running Discord client from its IPC server process path. On classic Discord it sends timestamps in epoch seconds, as documented by Discord RPC; on Phoenix it retains the millisecond payload used in earlier SavageCloud builds.

If automatic detection is incorrect, close all SoundCloud tabs and wait 15 seconds, then edit `%LOCALAPPDATA%\SavageCloud\settings.json`:
- `"discord_client": "classic"` for the standard desktop Discord client.
- `"discord_client": "phoenix"` for Phoenix.
- `"discord_client": "auto"` to detect automatically.

The `"large_logo_tooltip": "auto"` setting enables the tooltip on classic and suppresses it on Phoenix or an unidentified client to avoid the extra third line. Set it to `true` to force the tooltip (the third line may return in Phoenix), or `false` for a compact card on any client. The large logo and the title still receive the GitHub URL in compact mode. The track cover never receives a track-name tooltip. Some client versions may render or ignore clickable URLs differently; if the RPC server rejects newer fields, SavageCloud attempts a reduced payload and records the compatibility level in its log.

## Update from an earlier version

1. Close all SoundCloud tabs and app windows. Wait 15 seconds for the old bridge to exit.
2. Download and extract the new release ZIP anywhere. Run **REGISTER.bat** from that new extract.
3. If updating from v2.3 or older, remove the old extension and load the one from `%LOCALAPPDATA%\SavageCloud\extension` in every browser/profile. For v2.4 and later, just reload the existing installed extension; its folder stays the same. Your installed settings, log and weekly artist counts are retained on update.
4. Reopen SoundCloud and verify the presence. Delete the downloaded ZIP and extracted folder when no browser is using them.

## Troubleshooting

- **No activity:** make sure Discord is running as a desktop app, activity sharing is on, and SoundCloud is open in the browser profile with the extension. Reload SoundCloud.
- **Browser bridge connection failed:** open the SavageCloud Bridge extension popup. Check its diagnostic message. Confirm Python 3.14 is installed, run REGISTER again and reload the extension.
- **Still not working:** close SoundCloud and wait 15 seconds, then run `%LOCALAPPDATA%\SavageCloud\DEBUG.bat` for a visible Python console. Open SoundCloud and check the `[Discord]` and `[SoundCloud]` lines. Close the console after testing. Alternatively inspect `%LOCALAPPDATA%\SavageCloud\SavageCloud.log`.
- **Wrong timestamp or duplicate third line:** set the Discord compatibility mode as described above. The app cannot control how the Discord client renders a tooltip independently of that field.
- **Discord closed:** launch it again; SavageCloud will retry while SoundCloud remains open.
- **No logo / links not clickable:** update the Discord client if possible. These UI behaviors are rendered by Discord, not by SavageCloud.

## Privacy

Playback metadata is read only on SoundCloud pages and sent to a local Python bridge on 127.0.0.1. Discord receives the activity through its local IPC connection. No credentials are needed. The fixed bridge header is a public local protocol marker, not a secret or protection against programs running on the same PC. Debug logs may contain track names, so review them before sharing. Recent weekly play totals and older weekly winner names are stored only locally in `weekly_artists.json` alongside the installed runtime; only the previous week’s winning badge and consecutive-week count are included in presence when applicable. The file is excluded from Git and retained during upgrades. Delete it with SoundCloud closed to reset weekly statistics.

## Uninstall

Close SoundCloud in every browser and wait for the background process to exit. Remove the SavageCloud Bridge extensions from all browser profiles. Run `%LOCALAPPDATA%\SavageCloud\UNREGISTER.bat`. After it closes, delete `%LOCALAPPDATA%\SavageCloud` if desired. This removes the installed files, local logs and weekly statistics. Python may be used by other programs and is not removed.

# ZYRON BYPASS MUSIC

A lightweight Windows desktop utility for preparing audio and uploading it to Roblox Creator through the official Roblox Open Cloud Assets API.

The app can use a local audio file or detect a YouTube URL, process it with FFmpeg, and upload the result to a Roblox user or group. It is designed for a Roblox playback speed of `0.43`: the default conversion speed is `2.33x` using sample-rate conversion so playback returns close to its original tempo and pitch in Roblox.

## Features

- Lightweight native Windows interface; no browser or local web server
- YouTube URL detection through `yt-dlp`
- Local MP3, WAV, OGG, and FLAC support
- Speed presets: 2.1x, 2.33x, 2.5x, 2.7x, and 2.9x
- Amplification and maximum-duration controls
- Direct Roblox Open Cloud upload for users and groups
- Upload history with status and Asset ID
- API keys are never saved to disk

## Requirements

- Windows 10 or Windows 11
- Python 3.10 or newer
- A Roblox Open Cloud API key with `asset:read` and `asset:write`
- A verified Roblox account may receive a higher audio upload quota

## Installation

1. Download this repository using **Code → Download ZIP** and extract it.
2. Double-click `setup.bat` once. It creates a private Python environment, installs `yt-dlp`, and downloads FFmpeg Essentials.
3. Double-click `start.bat` whenever you want to open the app.

## Usage

1. Select `User` or `Group`.
2. Enter the Roblox User/Group ID.
3. Paste an Open Cloud API key with Assets read/write permissions.
4. Paste an authorized YouTube URL or select a local audio file.
   If YouTube returns HTTP 403, enable **Use login** and choose the browser where you are signed in to YouTube. Browser cookies are read only for that download and are not saved by ZYRON.
5. Choose the speed, amplification, and duration.
6. Click **Convert & Upload to Roblox**.
7. Wait for Roblox moderation. The Asset ID and moderation state appear in the History table.

For a Roblox configuration containing `Speed = 0.43`, use the default `2.33x` preset.

## Privacy and security

- The API key exists only in the app field while the program is open.
- `.env`, databases, output audio, history, virtual environments, and downloaded tools are excluded from Git.
- Create API keys with the minimum permissions required and rotate them if exposed.

## Responsible use

Only download, process, or upload audio that you created or are legally authorized to use. You are responsible for complying with YouTube's terms, Roblox's Terms of Use, copyright law, and Roblox audio moderation rules. This project does not bypass Roblox moderation or upload quotas.

## Troubleshooting

- **FFmpeg not found:** run `setup.bat` again.
- **YouTube download fails:** update yt-dlp with `.venv\Scripts\python.exe -m pip install -U yt-dlp`.
- **Roblox rejects the upload:** check API permissions, upload quota, file duration/size, and copyright moderation.
- **Connection error:** allow Python and `curl.exe` through Windows Firewall, then retry.

## License

MIT License. See [LICENSE](LICENSE).

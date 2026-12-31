# Zamify

Identifies the music that is playing, for KDE Plasma. It listens to your desktop
audio (a video, a stream, a game) or to your microphone.

## Install

    sudo pacman -S --needed pyside6 python-numpy kirigami qqc2-desktop-style libpulse
    ./install.sh

Run it without installing: `python3 -m zamify`. Remove it: `./install.sh --uninstall`.

## Use

- Press the big button. A clear recording is identified after about 4 seconds.
- Closing the window keeps Zamify in the system tray. Middle-click the tray icon
  to identify a song without opening the window; the result is a notification.
- For a global shortcut, open System Settings > Keyboard > Shortcuts, add the
  application Zamify and assign a key to "Identify Song".
- From a terminal: `zamify --listen`, optionally with `--source system` or `--source mic`.

## Privacy

Zamify records only while it is listening. Audio stays on your computer: only a
fingerprint (a list of spectral peaks) goes to Shazam's servers, which also see
your IP address. Cover images load from Apple's servers. The history is stored in
`~/.local/share/zamify/history.json`.

## Limitations

Zamify uses Shazam's unofficial web interface. It is not affiliated with Shazam
or Apple, and it can stop working if they change that interface.

## Tests

    python3 -m unittest discover tests

## Credits

The fingerprint format was reverse engineered by
[SongRec](https://github.com/marin-m/SongRec). The peak picking parameters follow
[ShazamIO](https://github.com/shazamio/ShazamIO) 0.4 (MIT, © 2021 dotX12).

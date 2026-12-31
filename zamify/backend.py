"""The object the QML interface talks to."""

import shutil
import sys

from PySide6.QtCore import Property, QObject, QProcess, QSettings, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

from .history import History
from .recognizer import DEVICES, Recognizer
from .service import spotify_app_uri


# The native package, Arch's launcher and the Flatpak.
SPOTIFY_COMMANDS = ("spotify", "spotify-launcher", "com.spotify.Client")


def _start_spotify(uri: str) -> bool:
    """Start the desktop app, or hand the link to it if it is already running.

    It is run directly because "spotify:" links are often not registered with
    the desktop, which then asks the user to choose an application.
    """
    for command in SPOTIFY_COMMANDS:
        path = shutil.which(command)
        if path:
            process = QProcess()
            process.setProgram(path)
            process.setArguments([uri])
            started = process.startDetached()
            if started[0] if isinstance(started, tuple) else started:
                return True
    return False


class Backend(QObject):
    stateChanged = Signal()
    levelChanged = Signal()
    sourceChanged = Signal()
    historyChanged = Signal()
    finished = Signal(str, str)  # heading and text describing the outcome

    def __init__(self, history: History, parent=None):
        super().__init__(parent)
        self._history = history
        self._settings = QSettings()
        saved = self._settings.value("source", "system")
        self._source = saved if saved in DEVICES else "system"
        self._state = "idle"  # idle, listening, found, notfound, error
        self._message = ""
        self._track = {}
        self._level = 0.0

        self._recognizer = Recognizer(self)
        self._recognizer.levelChanged.connect(self._set_level)
        self._recognizer.found.connect(self._on_found)
        self._recognizer.notFound.connect(self._on_not_found)
        self._recognizer.failed.connect(self._on_failed)

    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    @Property(str, notify=stateChanged)
    def message(self):
        return self._message

    @Property("QVariantMap", notify=stateChanged)
    def track(self):
        return self._track

    @Property(float, notify=levelChanged)
    def level(self):
        return self._level

    @Property("QVariantList", notify=historyChanged)
    def history(self):
        return self._history.entries

    @Property(str, notify=sourceChanged)
    def source(self):
        return self._source

    @Slot(str)
    def setSource(self, source):
        if source not in DEVICES or source == self._source:
            return
        self._source = source
        self._settings.setValue("source", source)
        self.sourceChanged.emit()
        if self._state == "listening":
            self.listen()

    @Slot()
    def listen(self):
        self._set_state("listening")
        self._recognizer.start(self._source)

    @Slot()
    def cancel(self):
        self._recognizer.stop()
        self._set_state("idle")

    @Slot()
    def toggle(self):
        self.cancel() if self._state == "listening" else self.listen()

    @Slot(int)
    def showEntry(self, index):
        if 0 <= index < len(self._history.entries):
            self._recognizer.stop()
            self._set_state("found", track=self._history.entries[index])

    @Slot(int)
    def removeEntry(self, index):
        self._change_history(self._history.remove, index)

    @Slot()
    def clearHistory(self):
        self._change_history(self._history.clear)

    @Slot(str)
    def openUrl(self, url):
        if url.startswith("https://"):
            QDesktopServices.openUrl(QUrl(url))

    @Slot(str)
    def openSpotify(self, url):
        """Open a Spotify search in the desktop app, or on the web without it."""
        uri = spotify_app_uri(url)
        if not (uri and _start_spotify(uri)):
            self.openUrl(url)

    @Slot(str)
    def copy(self, text):
        QGuiApplication.clipboard().setText(text)

    def _change_history(self, change, *args):
        try:
            change(*args)
        except OSError as error:
            print(f"zamify: could not save history: {error}", file=sys.stderr)
        self.historyChanged.emit()

    def _set_state(self, state, message="", track=None):
        self._state = state
        self._message = message
        self._track = track or {}
        self.stateChanged.emit()

    def _set_level(self, level):
        self._level = level
        self.levelChanged.emit()

    def _on_found(self, track):
        self._change_history(self._history.add, track)
        self._set_state("found", track=track)
        self.finished.emit(track["title"], track["artist"])

    def _on_not_found(self, silent):
        if not silent:
            message = "No match. Try a part with more music and less talking."
        elif self._source == "system":
            message = "Nothing is playing on your default audio output."
        else:
            message = "Your microphone is silent. Check that it isn't muted."
        self._set_state("notfound", message)
        self.finished.emit("Song not identified", message)

    def _on_failed(self, message):
        self._set_state("error", message)
        self.finished.emit("Song not identified", message)

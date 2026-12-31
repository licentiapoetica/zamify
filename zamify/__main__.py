"""Command line entry point: single instance, window, tray icon."""

import argparse
import json
import os
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QLoggingCategory, QStandardPaths, QTimer, QUrl
from PySide6.QtGui import QAction, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import __version__
from .backend import Backend
from .history import History

HERE = Path(__file__).resolve().parent
TOKEN = "XDG_ACTIVATION_TOKEN"


def send_to_running_instance(name: str, command: dict) -> bool:
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(500):
        return False
    socket.write(json.dumps(command).encode() + b"\n")
    socket.waitForBytesWritten(1000)
    socket.disconnectFromServer()
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="zamify", description="Identify the music that is playing."
    )
    parser.add_argument("--listen", action="store_true", help="start identifying at once")
    parser.add_argument(
        "--source", choices=("system", "mic"), help="desktop audio or microphone"
    )
    parser.add_argument("--version", action="version", version=f"Zamify {__version__}")
    args = parser.parse_args()

    # Qt lacks a method that newer AT-SPI versions ask for, and warns each time.
    QLoggingCategory.setFilterRules("qt.accessibility.atspi.warning=false")

    app = QApplication(sys.argv[:1])
    app.setApplicationName("zamify")
    app.setOrganizationName("zamify")
    app.setApplicationDisplayName("Zamify")
    app.setApplicationVersion(__version__)
    # The desktop portal rejects ids without an installed desktop file, which is
    # the case when running from the source folder.
    if QStandardPaths.locate(
        QStandardPaths.StandardLocation.ApplicationsLocation, "zamify.desktop"
    ):
        app.setDesktopFileName("zamify")
    icon = QIcon.fromTheme("zamify", QIcon(str(HERE / "zamify.svg")))
    app.setWindowIcon(icon)

    server_name = f"zamify-{os.getuid()}"
    command = {
        "listen": args.listen,
        "source": args.source,
        "token": os.environ.get(TOKEN, ""),
    }
    if send_to_running_instance(server_name, command):
        return 0
    QLocalServer.removeServer(server_name)  # left behind by a crash
    server = QLocalServer(app)
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    if not server.listen(server_name):
        print(f"zamify: {server.errorString()}", file=sys.stderr)

    if "QT_QUICK_CONTROLS_STYLE" not in os.environ:
        QQuickStyle.setStyle("org.kde.desktop")

    data_dir = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.GenericDataLocation
    )
    backend = Backend(History(Path(data_dir) / "zamify" / "history.json"), app)

    has_tray = QSystemTrayIcon.isSystemTrayAvailable()
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"backend": backend})
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        print("zamify: could not load the interface", file=sys.stderr)
        return 1
    window = engine.rootObjects()[0]

    # With a tray icon, closing the window leaves Zamify ready in the background.
    app.setQuitOnLastWindowClosed(not has_tray)

    def show_window():
        window.show()
        window.raise_()
        window.requestActivate()

    def handle(cmd: dict):
        if cmd.get("source"):
            backend.setSource(cmd["source"])
        if cmd.get("listen"):
            backend.listen()
        else:
            if cmd.get("token"):
                os.environ[TOKEN] = cmd["token"]
            show_window()

    def on_connection():
        socket = server.nextPendingConnection()

        def read():
            while socket.canReadLine():
                try:
                    cmd = json.loads(socket.readLine().data())
                except ValueError:
                    continue
                if isinstance(cmd, dict):
                    handle(cmd)

        socket.readyRead.connect(read)
        socket.disconnected.connect(socket.deleteLater)
        read()

    server.newConnection.connect(on_connection)

    if has_tray:
        menu = QMenu()
        listen_action = QAction("Identify Song", menu)
        listen_action.triggered.connect(backend.toggle)
        menu.addAction(listen_action)
        menu.addAction("Show Zamify", show_window)
        menu.addSeparator()
        menu.addAction(QIcon.fromTheme("application-exit"), "Quit", app.quit)

        tray = QSystemTrayIcon(icon, app)
        tray.setContextMenu(menu)
        tray.setToolTip("Zamify")

        def on_tray_activated(reason):
            if reason == QSystemTrayIcon.ActivationReason.Trigger:
                window.hide() if window.isActive() else show_window()
            elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
                backend.toggle()

        def on_state_changed():
            listening = backend.state == "listening"
            listen_action.setText("Stop Listening" if listening else "Identify Song")
            tray.setToolTip("Zamify: listening…" if listening else "Zamify")

        def on_finished(heading, text):
            if not window.isActive():
                tray.showMessage(heading, text, icon)

        tray.activated.connect(on_tray_activated)
        tray.messageClicked.connect(show_window)
        backend.stateChanged.connect(on_state_changed)
        backend.finished.connect(on_finished)
        tray.show()

    if args.source:
        backend.setSource(args.source)
    if args.listen:
        backend.listen()

    app.aboutToQuit.connect(backend.cancel)
    # Let Python run regularly so that Ctrl+C in a terminal works.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    heartbeat = QTimer(app, interval=500)
    heartbeat.timeout.connect(lambda: None)
    heartbeat.start()

    status = app.exec()
    del engine  # before the backend its bindings refer to
    return status


if __name__ == "__main__":
    sys.exit(main())

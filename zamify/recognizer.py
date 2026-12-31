"""Records audio and identifies it, reporting progress through Qt signals."""

import numpy as np
from PySide6.QtCore import QObject, QProcess, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import fingerprint, service

DEVICES = {"system": "@DEFAULT_MONITOR@", "mic": "@DEFAULT_SOURCE@"}

# Seconds of audio after which a lookup is made. Clear recordings match on the
# first one; noisy ones need more material.
ATTEMPTS = (4, 8, 12)
BYTES_PER_SECOND = fingerprint.SAMPLE_RATE * 2
SILENCE_PEAK = 40  # out of 32767
NO_DATA_TIMEOUT_MS = 6000
REQUEST_TIMEOUT_MS = 15000


def _is_silent(samples) -> bool:
    return int(np.abs(samples.astype(np.int32)).max(initial=0)) < SILENCE_PEAK


class Recognizer(QObject):
    levelChanged = Signal(float)
    found = Signal(dict)
    notFound = Signal(bool)  # True if the recording was silent
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._network = QNetworkAccessManager(self)
        self._process = None
        self._replies = []
        self._audio = bytearray()
        self._attempt = 0
        self._active = False
        self._watchdog = QTimer(self, singleShot=True, interval=NO_DATA_TIMEOUT_MS)
        self._watchdog.timeout.connect(self._on_no_data)

    def start(self, source: str):
        self.stop()
        self._active = True
        self._audio = bytearray()
        self._attempt = 0

        process = QProcess(self)
        self._process = process
        process.readyReadStandardOutput.connect(self._on_audio)
        process.errorOccurred.connect(self._on_process_error)
        process.finished.connect(self._on_process_finished)
        process.start(
            "parec",
            [
                "--raw",
                "--format=s16le",
                f"--rate={fingerprint.SAMPLE_RATE}",
                "--channels=1",
                "--latency-msec=50",
                "--client-name=Zamify",
                f"--device={DEVICES[source]}",
            ],
        )
        self._watchdog.start()

    def stop(self):
        """Stop recording and drop all outstanding lookups."""
        self._active = False
        self._stop_recording()
        replies, self._replies = self._replies, []
        for reply in replies:
            reply.abort()

    def _stop_recording(self):
        self._watchdog.stop()
        process, self._process = self._process, None
        if process is not None:
            process.blockSignals(True)
            process.kill()
            process.waitForFinished(1000)
            process.deleteLater()
        self.levelChanged.emit(0.0)

    def _finish(self, signal, *args):
        self.stop()
        signal.emit(*args)

    # Recording

    def _on_audio(self):
        chunk = self._process.readAllStandardOutput().data()
        if not chunk:
            return
        self._watchdog.start()
        self._audio += chunk

        end = len(self._audio) // 2 * 2  # chunks may split a sample
        recent = np.frombuffer(bytes(self._audio[max(0, end - 3200) : end]), "<i2")
        if not len(recent):
            return
        rms = float(np.sqrt(np.mean(recent.astype(np.float64) ** 2))) / 32768
        # Map roughly -60..-10 dBFS to 0..1.
        self.levelChanged.emit(
            min(1.0, max(0.0, (20 * np.log10(max(rms, 1e-6)) + 60) / 50))
        )

        while (
            self._active
            and self._attempt < len(ATTEMPTS)
            and len(self._audio) >= ATTEMPTS[self._attempt] * BYTES_PER_SECOND
        ):
            size = ATTEMPTS[self._attempt] * BYTES_PER_SECOND
            self._attempt += 1
            if self._attempt == len(ATTEMPTS):
                self._stop_recording()
            self._look_up(np.frombuffer(bytes(self._audio[:size]), "<i2"))

    def _on_process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._finish(
                self.failed, "Could not start parec. Install libpulse to record audio."
            )

    def _on_process_finished(self):
        details = self._process.readAllStandardError().data().decode(errors="replace")
        self._finish(
            self.failed, f"Recording stopped unexpectedly. {details.strip()}".strip()
        )

    def _on_no_data(self):
        self._finish(self.notFound, True)

    # Lookup

    def _look_up(self, samples):
        uri = None if _is_silent(samples) else fingerprint.signature_uri(samples)
        if uri is None:
            self._check_exhausted()
            return

        request = QNetworkRequest(QUrl(service.request_url()))
        request.setTransferTimeout(REQUEST_TIMEOUT_MS)
        for name, value in service.HEADERS.items():
            request.setRawHeader(name.encode(), value.encode())
        sample_ms = len(samples) * 1000 // fingerprint.SAMPLE_RATE
        reply = self._network.post(request, service.request_body(uri, sample_ms))
        self._replies.append(reply)
        reply.finished.connect(lambda: self._on_reply(reply))

    def _on_reply(self, reply):
        reply.deleteLater()
        if reply not in self._replies:  # cancelled
            return
        self._replies.remove(reply)

        if reply.error() != QNetworkReply.NetworkError.NoError:
            status = reply.attribute(
                QNetworkRequest.Attribute.HttpStatusCodeAttribute
            )
            if status == 429:
                message = "Too many lookups. Wait a minute and try again."
            elif status:
                message = f"The recognition service answered with error {status}."
            else:
                message = "Could not reach the recognition service. Check your connection."
            self._finish(self.failed, message)
            return

        try:
            track = service.parse_response(reply.readAll().data())
        except (ValueError, AttributeError, TypeError):
            self._finish(
                self.failed, "The recognition service sent an answer Zamify can't read."
            )
            return
        if track:
            self._finish(self.found, track)
        else:
            self._check_exhausted()

    def _check_exhausted(self):
        if self._attempt < len(ATTEMPTS) or self._replies:
            return
        whole = np.frombuffer(bytes(self._audio[: len(self._audio) // 2 * 2]), "<i2")
        self._finish(self.notFound, _is_silent(whole))

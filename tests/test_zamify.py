import base64
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

import numpy as np

from zamify import fingerprint, service
from zamify.history import History


def tones(seconds=4):
    """Short notes at 440, 1000, 2000 and 4000 Hz: one per frequency band."""
    t = np.arange(seconds * 16000) / 16000
    note = (t * 4).astype(int) % 4
    hertz = np.array([440, 1000, 2000, 4000])[note]
    return (8000 * np.sin(2 * np.pi * hertz * t) * np.exp(-8 * (t * 4 % 1))).astype("<i2")


class FingerprintTest(unittest.TestCase):
    def test_peaks_are_at_the_played_frequencies(self):
        for peaks, hertz in zip(fingerprint.find_peaks(tones()), (440, 1000, 2000, 4000)):
            found = [p[2] * 8000 / 65536 for p in peaks]
            self.assertTrue(any(abs(f - hertz) < 8 for f in found), (hertz, found))

    def test_signature_layout(self):
        uri = fingerprint.signature_uri(tones())
        data = base64.b64decode(uri.split(",")[1])
        magic, crc, size = struct.unpack_from("<III", data)
        self.assertEqual(magic, 0xCAFE2580)
        self.assertEqual(crc, zlib.crc32(data[8:]))
        self.assertEqual(size, len(data) - 48)

    def test_long_gaps_between_peaks(self):
        data = fingerprint.encode([[(1, 2, 3), (400, 5, 6)], [], [], []], 64000)
        self.assertIn(b"\xff" + struct.pack("<IBHH", 400, 0, 5, 6), data)

    def test_silence_and_short_input(self):
        self.assertIsNone(fingerprint.signature_uri(np.zeros(64000, "<i2")))
        self.assertIsNone(fingerprint.signature_uri(np.zeros(10, "<i2")))


class ServiceTest(unittest.TestCase):
    def test_match(self):
        track = service.parse_response(json.dumps({"matches": [{}], "track": {
            "key": "1", "title": "A&B", "subtitle": "C", "url": "file:///etc/passwd",
            "sections": [{"metadata": [{"title": "Album", "text": "D"}]}]}}))
        self.assertEqual((track["title"], track["artist"], track["album"]), ("A&B", "C", "D"))
        self.assertEqual(track["shazamUrl"], "")
        self.assertTrue(track["youtubeUrl"].endswith("C%20A%26B"))
        self.assertEqual(service.spotify_app_uri(track["spotifyUrl"]), "spotify:search:C%20A%26B")

    def test_only_spotify_searches_become_app_links(self):
        self.assertEqual(service.spotify_app_uri("https://example.com/search/x"), "")

    def test_no_match_and_garbage(self):
        self.assertIsNone(service.parse_response('{"matches": []}'))
        for bad in ("<html>", "[]", "{}"):
            with self.assertRaises(ValueError):
                service.parse_response(bad)


class HistoryTest(unittest.TestCase):
    def test_round_trip_and_repeats(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sub" / "history.json"
            history = History(path)
            for key in ("a", "b", "b"):
                history.add({"key": key})
            self.assertEqual([e["key"] for e in History(path).entries], ["b", "a"])
            history.remove(0)
            self.assertEqual([e["key"] for e in History(path).entries], ["a"])

    def test_broken_file_is_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history.json"
            path.write_text("{oops")
            self.assertEqual(History(path).entries, [])
            self.assertEqual(path.with_suffix(".json.broken").read_text(), "{oops")


if __name__ == "__main__":
    unittest.main()

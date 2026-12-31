"""Shazam-compatible audio fingerprints, computed with numpy.

Only the strongest spectral peaks of the recording end up in a fingerprint;
the audio itself cannot be reconstructed from it.

The signature format was reverse engineered by the SongRec project; the peak
picking constants follow the MIT-licensed Python port in ShazamIO 0.4.
"""

import base64
import struct
import zlib

import numpy as np

SAMPLE_RATE = 16000
HOP = 128
FFT_SIZE = 2048
MAX_SECONDS = 12  # the service stops matching signatures much longer than this

_BINS = FFT_SIZE // 2 + 1
_WINDOW = np.hanning(FFT_SIZE + 2)[1:-1]
_FLOOR = 1 / 64
_PAD = 128  # silent frames before the start, so look-behind needs no bounds checks

# (lowest Hz, highest Hz) for band ids 0..3
_BANDS = ((250, 520), (520, 1450), (1450, 3500), (3500, 5500))

# Neighbourhood a peak has to dominate, relative to the peak's own frame/bin.
_BIN_OFFSETS = (-10, -7, -4, -3, 1, 2, 5, 8)
_FRAME_OFFSETS = (-46, -39, -32, -25, -18, -11, -7, 1, 3, 10, 17, 24, 31, 38)
_LOOKAHEAD = 45


def _spectrogram(samples: np.ndarray) -> np.ndarray:
    frames = len(samples) // HOP
    padded = np.concatenate([np.zeros(FFT_SIZE - HOP), samples[: frames * HOP]])
    windows = np.lib.stride_tricks.sliding_window_view(padded, FFT_SIZE)[::HOP]
    spectrum = np.fft.rfft(windows * _WINDOW, axis=1)
    return np.maximum((spectrum.real**2 + spectrum.imag**2) / (1 << 17), 1e-10)


def _spread(power: np.ndarray) -> np.ndarray:
    """Smear each frame's energy over nearby bins and back over earlier frames."""
    out = np.zeros((_PAD + len(power), _BINS))
    wide = power.copy()
    wide[:, :-3] = np.maximum(
        np.maximum(power[:, :-3], power[:, 1:-2]), power[:, 2:-1]
    )
    for t, frame in enumerate(wide, start=_PAD):
        running = frame
        for back in (1, 3, 6):
            running = np.maximum(out[t - back], running)
            out[t - back] = running
        out[t] = frame
    return out


def find_peaks(samples: np.ndarray) -> list[list[tuple[int, int, int]]]:
    """Return (frame, magnitude, fractional bin) peaks for each frequency band."""
    bands: list[list[tuple[int, int, int]]] = [[] for _ in _BANDS]
    if len(samples) <= _LOOKAHEAD * HOP:
        return bands
    power = _spectrogram(np.asarray(samples, dtype=np.float64))
    count = len(power) - _LOOKAHEAD
    if count <= 0:
        return bands

    spread = _spread(power)
    bins = np.arange(10, 1015)
    centre = power[:count, bins]
    start = _PAD

    before = spread[start - 3 : start - 3 + count]
    is_peak = (centre >= _FLOOR) & (centre >= before[:, bins - 1])
    for offset in _BIN_OFFSETS:
        is_peak &= centre > before[:, bins + offset]
    for offset in _FRAME_OFFSETS:
        rows = spread[start + offset : start + offset + count]
        is_peak &= centre > rows[:, bins - 1]

    frames, columns = np.nonzero(is_peak)
    positions = bins[columns]
    if not len(frames):
        return bands

    def magnitude(shift: int) -> np.ndarray:
        value = np.maximum(power[frames, positions + shift], _FLOOR)
        return np.log(value) * 1477.3 + 6144

    left, middle, right = magnitude(-1), magnitude(0), magnitude(1)
    curvature = middle * 2 - left - right
    valid = curvature > 0
    correction = (right - left) * 32 / np.where(valid, curvature, 1)
    exact = positions * 64 + correction
    hertz = exact * SAMPLE_RATE / 2 / 1024 / 64

    for frame, mag, position, hz, ok in zip(frames, middle, exact, hertz, valid):
        if not ok:
            continue
        for band, (low, high) in enumerate(_BANDS):
            if low < hz <= high:
                bands[band].append((int(frame), int(mag), int(position)))
                break
    return bands


def encode(bands: list[list[tuple[int, int, int]]], sample_count: int) -> bytes:
    """Serialise peaks into the binary signature format."""
    body = bytearray()
    for band, peaks in enumerate(bands):
        if not peaks:
            continue
        data = bytearray()
        last = 0
        for frame, mag, position in peaks:
            if frame - last >= 255:
                data += b"\xff" + struct.pack("<I", frame)
                last = frame
            data += struct.pack("<BHH", frame - last, mag, position)
            last = frame
        body += struct.pack("<II", 0x60030040 + band, len(data))
        body += data + b"\0" * (-len(data) % 4)

    size = len(body) + 8
    checked = struct.pack(
        "<II12xI8xII",
        size,
        0x94119C00,
        3 << 27,  # sample rate id: 16 kHz
        int(sample_count + SAMPLE_RATE * 0.24),
        (15 << 19) + 0x40000,
    )
    checked += struct.pack("<II", 0x40000000, size) + body
    return struct.pack("<II", 0xCAFE2580, zlib.crc32(checked)) + checked


def signature_uri(samples: np.ndarray) -> str | None:
    """Fingerprint 16 kHz mono samples; None if there is nothing to match on."""
    samples = samples[-MAX_SECONDS * SAMPLE_RATE :]
    bands = find_peaks(samples)
    if not any(bands):
        return None
    encoded = base64.b64encode(encode(bands, len(samples))).decode("ascii")
    return "data:audio/vnd.shazam.sig;base64," + encoded

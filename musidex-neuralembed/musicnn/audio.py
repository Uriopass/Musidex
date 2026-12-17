"""Audio front-end of musicnn, reproducing bit for bit what Musidex computed with the original
musicnn + librosa 0.8.1 + resampy (kaiser_best) + ffmpeg decoding, without depending on librosa.

Every step mirrors the librosa 0.8.1 code path the original extractor took:
  librosa.load(path, sr=16000)  ->  audioread/ffmpeg decode, to_mono, resampy kaiser_best
  librosa.feature.melspectrogram(n_fft=512, hop_length=256, n_mels=96)  ->  reflect-padded STFT
  .astype(float16), log10(10000 * x + 1)
The mel filterbank and Hann window are the exact arrays librosa 0.8.1 produced, stored in
frontend_constants.npz, so later library changes can't alter them.
"""
import json
import os
import subprocess

import numpy as np

from .resample import resample_kaiser_best

SR = 16000
FFT_SIZE = 512
FFT_HOP = 256
N_MELS = 96
# librosa.time_to_frames(3, sr=16000, n_fft=512, hop_length=256) + 1
N_FRAMES = 187

_CONSTANTS = np.load(os.path.join(os.path.dirname(__file__), "frontend_constants.npz"))
MEL_BASIS = _CONSTANTS["mel_basis"]  # (96, 257) float32
WINDOW = _CONSTANTS["window"]  # (512,) float64


def _probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=sample_rate,channels", "-of", "json", "--", path],
        check=True, capture_output=True,
    ).stdout
    stream = json.loads(out)["streams"][0]
    return int(stream["sample_rate"]), int(stream["channels"])


def decode(path):
    """Native-rate mono float32 audio, as librosa 0.8.1's audioread fallback produced it:
    `ffmpeg -i path -f s16le -`, int16 * 2**-15 in float32, mean over channels."""
    sr_native, n_channels = _probe(path)
    pcm = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout
    # librosa.util.buf_to_float(n_bytes=2, dtype=float32)
    y = (1.0 / float(1 << 15)) * np.frombuffer(pcm, "<i2").astype(np.float32)
    if n_channels > 1:
        y = y[: len(y) - len(y) % n_channels]
        y = y.reshape((-1, n_channels)).T
        # librosa.to_mono
        y = np.mean(np.asfortranarray(y), axis=0)
    return y, sr_native


def resample(y, sr_native):
    """librosa 0.8.1 resample(res_type='kaiser_best')."""
    if sr_native == SR:
        return y
    ratio = float(SR) / sr_native
    n_samples = int(np.ceil(y.shape[-1] * ratio))
    y_hat = resample_kaiser_best(y, sr_native, SR)
    # librosa.util.fix_length
    if y_hat.shape[-1] > n_samples:
        y_hat = y_hat[:n_samples]
    elif y_hat.shape[-1] < n_samples:
        y_hat = np.pad(y_hat, (0, n_samples - y_hat.shape[-1]))
    return np.asfortranarray(y_hat, dtype=y.dtype)


def _mel_project(power):
    """MEL_BASIS @ power, accumulated the way single-threaded OpenBLAS sgemm did for librosa:
    one float32 multiply then float32 add per k, in increasing k. A BLAS call would make the
    result depend on the CPU's kernel and the thread count. Filters are non-negative, so the
    skipped zero products would only have added +0.0."""
    acc = np.zeros((MEL_BASIS.shape[0], power.shape[1]), dtype=np.float32)
    for k in range(MEL_BASIS.shape[1]):
        rows = _MEL_NONZERO_ROWS[k]
        if rows.size:
            acc[rows] += MEL_BASIS[rows, k][:, None] * power[k][None, :]
    return acc


_MEL_NONZERO_ROWS = [np.nonzero(MEL_BASIS[:, k])[0] for k in range(MEL_BASIS.shape[1])]


def log_mel(y):
    """(frames, 96) float32 log-mel spectrogram, as musicnn's batch_data computed it."""
    # librosa 0.8.1 stft(center=True, pad_mode='reflect'), complex64 output
    y = np.pad(y, FFT_SIZE // 2, mode="reflect")
    n_frames = 1 + (len(y) - FFT_SIZE) // FFT_HOP
    frames = np.lib.stride_tricks.as_strided(
        y, shape=(FFT_SIZE, n_frames), strides=(y.itemsize, FFT_HOP * y.itemsize), writeable=False
    )
    # float64 window * float32 frames -> float64 FFT (numpy 1.x always computed in double),
    # rounded to complex64 like librosa's preallocated stft matrix
    stft = np.fft.rfft(WINDOW[:, None] * frames, axis=0).astype(np.complex64)
    # |stft| ** 2 in float32; complex64 abs is hypotf, i.e. computed in double then rounded
    mag = np.sqrt(stft.real.astype(np.float64) ** 2 + stft.imag.astype(np.float64) ** 2).astype(np.float32)
    power = mag * mag
    mel = _mel_project(power).T
    mel = mel.astype(np.float16)
    # numpy 1.x promoted `10000 * float16_array` to float32 (value-based casting). numpy >= 2
    # keeps float16, which overflows to inf above ~6.5 and turns every embedding into NaN.
    return np.log10(np.float32(10000) * mel.astype(np.float32) + np.float32(1))


def patches(log_mel_spec):
    """Non-overlapping 3 s patches, (n, 187, 96). Audio shorter than 3 s has none."""
    last = log_mel_spec.shape[0] - N_FRAMES + 1
    if last <= 0:
        return np.zeros((0, N_FRAMES, N_MELS), dtype=log_mel_spec.dtype)
    return np.stack([log_mel_spec[t: t + N_FRAMES] for t in range(0, last, N_FRAMES)])


def load_patches(path):
    y, sr_native = decode(path)
    return patches(log_mel(resample(y, sr_native)))

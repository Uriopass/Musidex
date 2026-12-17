"""resampy 0.2.2's kaiser_best resampler, which the original Musidex embeddings went through
(via librosa 0.8.1). resampy >= 0.3 computes the time register differently and ships a
regenerated filter, so its output differs; this keeps 0.2.2's exact arithmetic.

resampy: Copyright (c) 2016, Brian McFee. ISC licence:
Permission to use, copy, modify, and/or distribute this software for any purpose with or without
fee is hereby granted, provided that the above copyright notice and this permission notice appear
in all copies. THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES.
"""
import os

import numba
import numpy as np

_FILTER = np.load(os.path.join(os.path.dirname(__file__), "resampy_kaiser_best.npz"))


@numba.jit(nopython=True, nogil=True)
def _resample_f(x, y, sample_ratio, interp_win, interp_delta, num_table):
    scale = min(1.0, sample_ratio)
    time_increment = 1. / sample_ratio
    index_step = int(scale * num_table)
    time_register = 0.0

    nwin = interp_win.shape[0]
    n_orig = x.shape[0]
    n_out = y.shape[0]
    n_channels = y.shape[1]

    for t in range(n_out):
        n = int(time_register)
        frac = scale * (time_register - n)
        index_frac = frac * num_table
        offset = int(index_frac)
        eta = index_frac - offset

        # left wing
        i_max = min(n + 1, (nwin - offset) // index_step)
        for i in range(i_max):
            weight = (interp_win[offset + i * index_step] + eta * interp_delta[offset + i * index_step])
            for j in range(n_channels):
                y[t, j] += weight * x[n - i, j]

        # right wing
        frac = scale - frac
        index_frac = frac * num_table
        offset = int(index_frac)
        eta = index_frac - offset
        k_max = min(n_orig - n - 1, (nwin - offset) // index_step)
        for k in range(k_max):
            weight = (interp_win[offset + k * index_step] + eta * interp_delta[offset + k * index_step])
            for j in range(n_channels):
                y[t, j] += weight * x[n + k + 1, j]

        time_register += time_increment


def resample_kaiser_best(x, sr_orig, sr_new):
    """resampy.resample(x, sr_orig, sr_new, filter='kaiser_best') for a 1-D signal (0.2.2 semantics)."""
    sample_ratio = float(sr_new) / sr_orig
    n_out = int(x.shape[0] * sample_ratio)
    if n_out < 1:
        raise ValueError(f"Input signal length={x.shape[0]} is too small to resample from {sr_orig}->{sr_new}")
    y = np.zeros((n_out, 1), dtype=x.dtype)
    interp_win = _FILTER["half_window"].copy()
    precision = int(_FILTER["precision"])
    if sample_ratio < 1:
        interp_win *= sample_ratio
    interp_delta = np.zeros_like(interp_win)
    interp_delta[:-1] = np.diff(interp_win)
    _resample_f(x.reshape((x.shape[0], 1)), y, sample_ratio, interp_win, interp_delta, precision)
    return y[:, 0]

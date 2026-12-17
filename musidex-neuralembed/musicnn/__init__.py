"""Upgraded musicnn MTT model used by Musidex to embed songs.

Based on https://github.com/jordipons/musicnn (ISC licence, see ../LICENSE).
"""
import numpy as np

from .audio import load_patches
from .model import MTT_LABELS, MusiCNN

_model = None


def get_model():
    global _model
    if _model is None:
        _model = MusiCNN()
    return _model


def analyze(path):
    """Returns (embedding float32[200], penultimate (n, 200), taggram (n, 50)) for an audio file.
    The embedding is the mean of the penultimate layer over 3 s patches, like Musidex always stored."""
    batch = load_patches(path)
    if batch.shape[0] == 0:
        raise ValueError(f"{path}: shorter than 3 seconds, nothing to embed")
    m = get_model()
    pen, tags = [], []
    for patch in batch:  # one patch at a time, the original BATCH_SIZE
        p, t = m(patch[None].astype(np.float32))
        pen.append(p.numpy())
        tags.append(t.numpy())
    penultimate = np.concatenate(pen, axis=0)
    return np.mean(penultimate, axis=0), penultimate, np.concatenate(tags, axis=0)


def embed(path):
    return analyze(path)[0]

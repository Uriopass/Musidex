"""Checks the upgraded musicnn against the original Musidex pipeline (musicnn + librosa 0.8.1 +
resampy 0.2.2 + TensorFlow 2.5, see fixture_44k_stereo.reference.json).

  python3 -m unittest discover -s tests      (from musidex-neuralembed/)

The front-end is deterministic for a given ffmpeg: with the same ffmpeg as the reference its
output is byte-identical, other ffmpeg releases decode MP3 with sub-LSB differences. The network's
last float bits depend on the TensorFlow build, CPU and thread count (they did for TF 2.5 too).
So both are compared with tolerances, and byte-identity is reported when it holds.
"""
import hashlib
import json
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import musicnn  # noqa: E402
from musicnn import audio  # noqa: E402

FIXTURE = os.path.join(HERE, "fixture_44k_stereo.mp3")
REFERENCE = json.load(open(os.path.join(HERE, "fixture_44k_stereo.reference.json")))


class ReferenceTest(unittest.TestCase):
    def test_frontend(self):
        patches = audio.load_patches(FIXTURE)
        self.assertEqual(list(patches.shape), REFERENCE["patches_shape"])
        self.assertEqual(str(patches.dtype), REFERENCE["patches_dtype"])
        self.assertTrue(np.all(np.isfinite(patches)))
        if hashlib.sha256(np.ascontiguousarray(patches).tobytes()).hexdigest() == REFERENCE["patches_sha256"]:
            print("front-end output is byte-identical to the reference")

    def test_embedding_matches(self):
        emb, _, taggram = musicnn.analyze(FIXTURE)
        ref = np.array(REFERENCE["embedding"], dtype=np.float32)
        self.assertEqual(emb.dtype, np.float32)
        self.assertEqual(emb.shape, (200,))
        self.assertTrue(np.all(np.isfinite(emb)))
        np.testing.assert_allclose(emb, ref, rtol=0, atol=1e-4)
        np.testing.assert_allclose(taggram.mean(axis=0), REFERENCE["taggram_mean"], rtol=0, atol=1e-4)
        self.assertGreater(float(emb @ ref / np.linalg.norm(emb) / np.linalg.norm(ref)), 0.99999)
        if hashlib.sha256(emb.tobytes()).hexdigest() == REFERENCE["embedding_sha256"]:
            print("embedding is byte-identical to the reference")


if __name__ == "__main__":
    unittest.main()

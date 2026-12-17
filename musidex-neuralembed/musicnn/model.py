"""musicnn (MTT_musicnn) forward pass in plain TensorFlow 2 ops.

Port of the original tf.compat.v1.layers graph (https://github.com/jordipons/musicnn, ISC licence)
that no longer builds on Keras 3. It issues the same kernels, in the same order, with the same
inference-mode arithmetic, so its outputs match the original graph bit for bit:
  conv2d / dense layers   -> Conv2D|MatMul + BiasAdd (+ Relu)
  4-D batch_normalization -> FusedBatchNormV3(is_training=False, epsilon=1e-3)
  2-D batch_normalization -> x * (gamma * rsqrt(var + eps)) + (beta - mean * gamma * rsqrt(var + eps))
Dropout is the identity at inference. Variables are numbered in the original creation order,
which is how the checkpoint names them (conv2d, conv2d_1, ..., batch_normalization_10).
"""
import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
# oneDNN reorders float accumulations; the original embeddings were computed with Eigen kernels
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

import tensorflow as tf

from .audio import N_FRAMES, N_MELS

CHECKPOINT = os.path.join(os.path.dirname(__file__), "MTT_musicnn", "")
BN_EPSILON = 1e-3

MTT_LABELS = ['guitar', 'classical', 'slow', 'techno', 'strings', 'drums', 'electronic', 'rock', 'fast', 'piano',
              'ambient', 'beat', 'violin', 'vocal', 'synth', 'female', 'indian', 'opera', 'male', 'singing',
              'vocals', 'no vocals', 'harpsichord', 'loud', 'quiet', 'flute', 'woman', 'male vocal', 'no vocal',
              'pop', 'soft', 'sitar', 'solo', 'man', 'classic', 'choir', 'voice', 'new age', 'dance',
              'male voice', 'female vocal', 'beats', 'harp', 'cello', 'no voice', 'weird', 'country', 'metal',
              'female voice', 'choral']


class MusiCNN(tf.Module):
    def __init__(self, checkpoint=CHECKPOINT):
        super().__init__()
        # the checkpoint's files are named MTT_musicnn/.index etc., i.e. the prefix is the directory
        reader = tf.compat.v1.train.NewCheckpointReader(checkpoint)
        self._w = {
            name: tf.Variable(reader.get_tensor(name), trainable=False, name=name.replace("/", "_"))
            for name in reader.get_variable_to_shape_map()
            if "Adam" not in name and "power" not in name
        }
        self._counters = {}

    # -- layers, numbered like tf.compat.v1.layers did -------------------------------------
    def _next(self, kind):
        i = self._counters.get(kind, 0)
        self._counters[kind] = i + 1
        return kind if i == 0 else f"{kind}_{i}"

    def _conv(self, x, padding):
        name = self._next("conv2d")
        y = tf.nn.conv2d(x, self._w[name + "/kernel"], strides=[1, 1, 1, 1], padding=padding)
        return tf.nn.relu(tf.nn.bias_add(y, self._w[name + "/bias"]))

    def _bn(self, x):
        name = self._next("batch_normalization")
        gamma, beta = self._w[name + "/gamma"], self._w[name + "/beta"]
        mean, var = self._w[name + "/moving_mean"], self._w[name + "/moving_variance"]
        if len(x.shape) == 4:
            y, _, _ = tf.compat.v1.nn.fused_batch_norm(
                x, gamma, beta, mean=mean, variance=var, epsilon=BN_EPSILON, is_training=False)
            return y
        inv = tf.math.rsqrt(var + BN_EPSILON)
        inv *= gamma
        return x * inv + (beta - mean * inv)

    def _dense(self, x, relu):
        name = self._next("dense")
        y = tf.nn.bias_add(tf.linalg.matmul(x, self._w[name + "/kernel"]), self._w[name + "/bias"])
        return tf.nn.relu(y) if relu else y

    @staticmethod
    def _pool_freq(x):
        width = x.shape[2]
        return tf.squeeze(tf.nn.max_pool2d(x, [1, width], [1, width], "VALID"), [2])

    # -- network ----------------------------------------------------------------------------
    @tf.function(input_signature=[tf.TensorSpec([1, N_FRAMES, N_MELS], tf.float32)])
    def __call__(self, x):
        """One 3 s log-mel patch -> (penultimate (1, 200), taggram (1, 50))."""
        self._counters = {}
        # front-end: musically motivated CNN
        normalized = self._bn(tf.expand_dims(x, 3))
        pad7 = tf.pad(normalized, [[0, 0], [3, 3], [0, 0], [0, 0]], "CONSTANT")
        f74 = self._pool_freq(self._bn(self._conv(pad7, "VALID")))  # [7, 38]
        f77 = self._pool_freq(self._bn(self._conv(pad7, "VALID")))  # [7, 67]
        s1 = self._pool_freq(self._bn(self._conv(normalized, "SAME")))  # [128, 1]
        s2 = self._pool_freq(self._bn(self._conv(normalized, "SAME")))  # [64, 1]
        s3 = self._pool_freq(self._bn(self._conv(normalized, "SAME")))  # [32, 1]
        frontend = tf.concat([f74, f77, s1, s2, s3], 2)

        # mid-end: dense residual 1-D convolutions
        front = tf.expand_dims(frontend, 3)
        pad = lambda t: tf.pad(t, [[0, 0], [3, 3], [0, 0], [0, 0]], "CONSTANT")
        bn1_t = tf.transpose(self._bn(self._conv(pad(front), "VALID")), [0, 1, 3, 2])
        res2 = tf.add(tf.transpose(self._bn(self._conv(pad(bn1_t), "VALID")), [0, 1, 3, 2]), bn1_t)
        res3 = tf.add(tf.transpose(self._bn(self._conv(pad(res2), "VALID")), [0, 1, 3, 2]), res2)
        midend = tf.concat([front, bn1_t, res2, res3], 2)

        # back-end: temporal pooling + dense layers
        max_pool = tf.reduce_max(midend, axis=1)
        mean_pool = tf.squeeze(tf.reduce_mean(midend, [1], keepdims=True), [1])
        flat = tf.reshape(tf.concat([max_pool, mean_pool], 2), [-1, 2 * midend.shape[2]])
        penultimate = self._bn(self._dense(self._bn(flat), relu=True))
        logits = self._dense(penultimate, relu=False)
        return penultimate, tf.nn.sigmoid(logits)

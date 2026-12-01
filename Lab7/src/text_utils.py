"""
Shared text preprocessing for the SMS spam task (Lab 7 and Lab 8).

This module is deterministic: given the same seed it always produces the same
train/validation/test split and the same vocabulary, so the LSTM (Lab 7) and the
Transformer (Lab 8) are trained and evaluated on *identical* data.
"""

import os
import re
from collections import Counter
import numpy as np

SEED = 42
PAD, UNK = "<pad>", "<unk>"
MAX_LEN = 40          # SMS messages are short; 40 tokens covers the vast majority
MAX_VOCAB = 5000


def load_sms(data_dir):
    """Load sms.tsv (tab separated: label<TAB>message, no header)."""
    path = os.path.join(data_dir, "sms.tsv")
    texts, labels = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            label, msg = line.split("\t", 1)
            labels.append(1 if label.strip() == "spam" else 0)
            texts.append(msg)
    return texts, np.array(labels, dtype="int64")


def tokenize(text):
    return re.findall(r"[a-z0-9']+", text.lower())


def build_vocab(token_lists, max_vocab=MAX_VOCAB):
    counter = Counter()
    for toks in token_lists:
        counter.update(toks)
    itos = [PAD, UNK] + [w for w, _ in counter.most_common(max_vocab)]
    stoi = {w: i for i, w in enumerate(itos)}
    return stoi, itos


def encode(tokens, stoi, max_len=MAX_LEN):
    ids = [stoi.get(t, 1) for t in tokens][:max_len]   # 1 == <unk>
    if len(ids) < max_len:
        ids += [0] * (max_len - len(ids))              # 0 == <pad>
    return ids


def prepare(data_dir, seed=SEED, max_len=MAX_LEN, max_vocab=MAX_VOCAB):
    """Return a dict with encoded train/val/test splits and vocab metadata."""
    texts, y = load_sms(data_dir)
    toks = [tokenize(t) for t in texts]

    rng = np.random.RandomState(seed)
    idx = np.arange(len(y))
    rng.shuffle(idx)
    n = len(idx)
    n_test = int(0.20 * n)
    n_val = int(0.10 * n)
    test_idx = idx[:n_test]
    val_idx = idx[n_test:n_test + n_val]
    train_idx = idx[n_test + n_val:]

    # build vocabulary on the TRAINING split only (avoids leakage)
    stoi, itos = build_vocab([toks[i] for i in train_idx], max_vocab)

    def mat(ixs):
        return np.array([encode(toks[i], stoi, max_len) for i in ixs], dtype="int64")

    return {
        "X_train": mat(train_idx), "y_train": y[train_idx],
        "X_val": mat(val_idx),     "y_val": y[val_idx],
        "X_test": mat(test_idx),   "y_test": y[test_idx],
        "vocab_size": len(itos),
        "max_len": max_len,
    }

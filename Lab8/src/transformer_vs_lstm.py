"""
CSET456 DevOps Lab 8 - Transformer vs LSTM on the same task

Task : SMS spam detection (identical task, data, split and vocabulary as Lab 7)
Goal : Solve the Lab 7 problem with an open-source Transformer model and compare
       performance (accuracy / F1) and computation (parameters, training time,
       inference latency, model size) against the Lab 7 LSTM.

Note on the model: this environment has no internet access to the Hugging Face
model hub, so instead of downloading a pretrained checkpoint (e.g. DistilBERT) we
build a Transformer encoder with PyTorch's open-source `nn.TransformerEncoder`
(the same self-attention architecture that powers BERT-style models) and train it
from scratch on the SMS data. Both models are trained under identical settings on
the same machine for a fair head-to-head comparison.

Run from the Lab8 folder:  python src/transformer_vs_lstm.py
"""

import os
import time
import json
import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from sklearn.metrics import (confusion_matrix, f1_score, precision_score,
                             recall_score, accuracy_score)

import text_utils as T

SEED = T.SEED
np.random.seed(SEED)
torch.manual_seed(SEED)

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(LAB, "Data")
SHOTS = os.path.join(LAB, "Output", "screenshots")
os.makedirs(SHOTS, exist_ok=True)

EPOCHS = 10
BS = 64
LR = 1e-3

# ----------------------------------------------------------------------
# data (identical to Lab 7)
# ----------------------------------------------------------------------
d = T.prepare(DATA)
VOCAB = d["vocab_size"]
MAXLEN = d["max_len"]
print(f"vocab {VOCAB} | train/val/test {len(d['y_train'])}/{len(d['y_val'])}/{len(d['y_test'])}")


def loader(X, y, bs=BS, shuffle=False):
    ds = TensorDataset(torch.tensor(X), torch.tensor(y))
    return DataLoader(ds, batch_size=bs, shuffle=shuffle)


train_dl = loader(d["X_train"], d["y_train"], shuffle=True)
val_dl = loader(d["X_val"], d["y_val"])
test_dl = loader(d["X_test"], d["y_test"])

counts = np.bincount(d["y_train"])
weights = torch.tensor([counts.sum() / c for c in counts], dtype=torch.float32)
weights = weights / weights.sum() * len(counts)


# ----------------------------------------------------------------------
# models
# ----------------------------------------------------------------------
class LSTMClassifier(nn.Module):
    def __init__(self, vocab, emb=64, hidden=64, n_classes=2, pad_idx=0):
        super().__init__()
        self.emb = nn.Embedding(vocab, emb, padding_idx=pad_idx)
        self.lstm = nn.LSTM(emb, hidden, batch_first=True)
        self.fc = nn.Linear(hidden, n_classes)

    def forward(self, x):
        e = self.emb(x)
        _, (h, _) = self.lstm(e)
        return self.fc(h[-1])


class TransformerClassifier(nn.Module):
    def __init__(self, vocab, d_model=64, nhead=4, nlayers=2, dim_ff=128,
                 n_classes=2, max_len=40, pad_idx=0, dropout=0.1):
        super().__init__()
        self.pad_idx = pad_idx
        self.tok = nn.Embedding(vocab, d_model, padding_idx=pad_idx)
        self.pos = nn.Embedding(max_len, d_model)
        layer = nn.TransformerEncoderLayer(d_model, nhead, dim_ff,
                                           batch_first=True, dropout=dropout)
        self.encoder = nn.TransformerEncoder(layer, nlayers)
        self.fc = nn.Linear(d_model, n_classes)

    def forward(self, x):
        B, L = x.shape
        pos = torch.arange(L, device=x.device).unsqueeze(0).expand(B, L)
        h = self.tok(x) + self.pos(pos)
        pad_mask = (x == self.pad_idx)                 # True -> ignored by attention
        h = self.encoder(h, src_key_padding_mask=pad_mask)
        keep = (~pad_mask).unsqueeze(-1).float()       # mean-pool over real tokens
        pooled = (h * keep).sum(1) / keep.sum(1).clamp(min=1)
        return self.fc(pooled)


def train_and_eval(model, name):
    criterion = nn.CrossEntropyLoss(weight=weights)
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    n_params = sum(p.numel() for p in model.parameters())
    val_hist = []

    t0 = time.time()
    for ep in range(1, EPOCHS + 1):
        model.train()
        for xb, yb in train_dl:
            opt.zero_grad()
            loss = criterion(model(xb), yb)
            loss.backward()
            opt.step()
        # validation accuracy
        model.eval()
        ys, ps = [], []
        with torch.no_grad():
            for xb, yb in val_dl:
                ps.append(model(xb).argmax(1).numpy()); ys.append(yb.numpy())
        va = accuracy_score(np.concatenate(ys), np.concatenate(ps))
        val_hist.append(va)
        print(f"[{name}] epoch {ep:2d} | val_acc {va:.4f}")
    train_time = time.time() - t0

    # test metrics
    model.eval()
    ys, ps = [], []
    with torch.no_grad():
        for xb, yb in test_dl:
            ps.append(model(xb).argmax(1).numpy()); ys.append(yb.numpy())
    y_true = np.concatenate(ys); y_pred = np.concatenate(ps)

    # inference latency: average over 3 full passes of the test set
    with torch.no_grad():
        for xb, _ in test_dl:                 # warm-up
            model(xb)
        ti = time.time()
        for _ in range(3):
            for xb, _ in test_dl:
                model(xb)
        infer_total = (time.time() - ti) / 3
    ms_per_sample = infer_total / len(y_true) * 1000

    size_mb = n_params * 4 / 1e6               # float32 params

    return {
        "model": name,
        "params": int(n_params),
        "size_MB": round(size_mb, 2),
        "train_time_s": round(train_time, 2),
        "infer_ms_per_msg": round(ms_per_sample, 3),
        "test_accuracy_pct": round(accuracy_score(y_true, y_pred) * 100, 2),
        "precision_spam": round(precision_score(y_true, y_pred), 4),
        "recall_spam": round(recall_score(y_true, y_pred), 4),
        "f1_spam": round(f1_score(y_true, y_pred), 4),
    }, val_hist, (y_true, y_pred)


# ----------------------------------------------------------------------
# run both
# ----------------------------------------------------------------------
torch.manual_seed(SEED)
lstm_res, lstm_hist, _ = train_and_eval(LSTMClassifier(VOCAB), "LSTM")
torch.manual_seed(SEED)
tr_res, tr_hist, tr_cm = train_and_eval(
    TransformerClassifier(VOCAB, max_len=MAXLEN), "Transformer")

import pandas as pd
df = pd.DataFrame([lstm_res, tr_res]).set_index("model")
print("\n================ LSTM vs TRANSFORMER ================")
print(df.to_string())
df.to_csv(os.path.join(LAB, "Output", "comparison_results.csv"))
json.dump({"LSTM": lstm_res, "Transformer": tr_res},
          open(os.path.join(LAB, "Output", "comparison_results.json"), "w"), indent=2)

# ----------------------------------------------------------------------
# figures
# ----------------------------------------------------------------------
# convergence
plt.figure(figsize=(7, 5))
plt.plot(range(1, EPOCHS + 1), lstm_hist, marker="o", label="LSTM")
plt.plot(range(1, EPOCHS + 1), tr_hist, marker="s", label="Transformer")
plt.title("Validation Accuracy vs Epoch")
plt.xlabel("Epoch"); plt.ylabel("Validation accuracy"); plt.legend(); plt.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "val_accuracy_comparison.png"), dpi=120); plt.close()

# metric bars
models = ["LSTM", "Transformer"]
def bars(values, title, ylabel, fname, fmt="{:.2f}", color="#4C72B0"):
    plt.figure(figsize=(6, 5))
    plt.bar(models, values, color=color)
    plt.title(title); plt.ylabel(ylabel)
    for i, v in enumerate(values):
        plt.text(i, v, fmt.format(v), ha="center", va="bottom")
    plt.tight_layout(); plt.savefig(os.path.join(SHOTS, fname), dpi=120); plt.close()

bars([lstm_res["test_accuracy_pct"], tr_res["test_accuracy_pct"]],
     "Test Accuracy (%)", "Accuracy (%)", "cmp_accuracy.png", "{:.2f}", "#55A868")
bars([lstm_res["f1_spam"], tr_res["f1_spam"]],
     "F1 score (spam class)", "F1", "cmp_f1.png", "{:.3f}", "#55A868")
bars([lstm_res["params"], tr_res["params"]],
     "Trainable Parameters", "Params", "cmp_params.png", "{:,.0f}", "#C44E52")
bars([lstm_res["train_time_s"], tr_res["train_time_s"]],
     "Training Time (10 epochs)", "Seconds", "cmp_train_time.png", "{:.1f}", "#C44E52")
bars([lstm_res["infer_ms_per_msg"], tr_res["infer_ms_per_msg"]],
     "Inference Latency", "ms per message", "cmp_inference.png", "{:.3f}", "#C44E52")

# transformer confusion matrix
cm = confusion_matrix(*tr_cm)
plt.figure(figsize=(5, 4))
plt.imshow(cm, cmap="Blues"); plt.colorbar()
plt.title("Transformer Confusion Matrix")
plt.xticks([0, 1], ["ham", "spam"]); plt.yticks([0, 1], ["ham", "spam"])
plt.xlabel("Predicted"); plt.ylabel("True")
for i in range(2):
    for j in range(2):
        plt.text(j, i, cm[i, j], ha="center", va="center",
                 color="white" if cm[i, j] > cm.max() / 2 else "black")
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "transformer_confusion_matrix.png"), dpi=120); plt.close()

print("\nSaved comparison CSV/JSON and figures. Lab 8 complete.")

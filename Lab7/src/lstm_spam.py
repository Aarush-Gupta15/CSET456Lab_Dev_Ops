"""
CSET456 DevOps Lab 7 - Sequence modelling with an LSTM

Task     : SMS spam detection (binary text classification: ham vs spam)
Dataset  : SMS Spam Collection (5,574 messages, ~13% spam) in Data/sms.tsv
Model    : Embedding -> LSTM -> Linear  (PyTorch)

Run from the Lab7 folder:  python src/lstm_spam.py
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
from sklearn.metrics import (classification_report, confusion_matrix,
                             f1_score, precision_score, recall_score, accuracy_score)

import text_utils as T

SEED = T.SEED
np.random.seed(SEED)
torch.manual_seed(SEED)

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(LAB, "Data")
SHOTS = os.path.join(LAB, "Output", "screenshots")
os.makedirs(SHOTS, exist_ok=True)

# ----------------------------------------------------------------------
# data
# ----------------------------------------------------------------------
d = T.prepare(DATA)
print(f"vocab size: {d['vocab_size']} | train/val/test: "
      f"{len(d['y_train'])}/{len(d['y_val'])}/{len(d['y_test'])}")


def loader(X, y, bs=64, shuffle=False):
    ds = TensorDataset(torch.tensor(X), torch.tensor(y))
    return DataLoader(ds, batch_size=bs, shuffle=shuffle)


train_dl = loader(d["X_train"], d["y_train"], shuffle=True)
val_dl = loader(d["X_val"], d["y_val"])
test_dl = loader(d["X_test"], d["y_test"])


# ----------------------------------------------------------------------
# model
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


model = LSTMClassifier(d["vocab_size"])
n_params = sum(p.numel() for p in model.parameters())

# class weights to counter the ham/spam imbalance
counts = np.bincount(d["y_train"])
w = torch.tensor([counts.sum() / c for c in counts], dtype=torch.float32)
w = w / w.sum() * len(counts)
criterion = nn.CrossEntropyLoss(weight=w)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)


def evaluate(dl):
    model.eval()
    ys, ps = [], []
    loss_sum = total = 0
    with torch.no_grad():
        for xb, yb in dl:
            out = model(xb)
            loss_sum += criterion(out, yb).item() * xb.size(0)
            total += xb.size(0)
            ps.append(out.argmax(1).numpy())
            ys.append(yb.numpy())
    y = np.concatenate(ys)
    p = np.concatenate(ps)
    return accuracy_score(y, p), loss_sum / total, y, p


# ----------------------------------------------------------------------
# training
# ----------------------------------------------------------------------
EPOCHS = 10
hist = {"val_acc": [], "val_loss": [], "train_loss": []}
t0 = time.time()
for ep in range(1, EPOCHS + 1):
    model.train()
    run = nb = 0
    for xb, yb in train_dl:
        optimizer.zero_grad()
        loss = criterion(model(xb), yb)
        loss.backward()
        optimizer.step()
        run += loss.item(); nb += 1
    va, vl, _, _ = evaluate(val_dl)
    hist["train_loss"].append(run / nb)
    hist["val_acc"].append(va)
    hist["val_loss"].append(vl)
    print(f"epoch {ep:2d} | train_loss {run/nb:.4f} | val_acc {va:.4f} | val_loss {vl:.4f}")
train_time = time.time() - t0

# ----------------------------------------------------------------------
# test evaluation
# ----------------------------------------------------------------------
te_acc, te_loss, y_true, y_pred = evaluate(test_dl)
prec = precision_score(y_true, y_pred)
rec = recall_score(y_true, y_pred)
f1 = f1_score(y_true, y_pred)

print("\n=== LSTM TEST RESULTS (spam = positive class) ===")
print(f"Accuracy {te_acc*100:.2f}% | Precision {prec:.3f} | "
      f"Recall {rec:.3f} | F1 {f1:.3f}")
print(f"Params {n_params} | training time {train_time:.1f}s")
print("\n", classification_report(y_true, y_pred, target_names=["ham", "spam"]))

metrics = {
    "model": "LSTM",
    "params": int(n_params),
    "epochs": EPOCHS,
    "train_time_s": round(train_time, 2),
    "test_accuracy_pct": round(te_acc * 100, 2),
    "precision_spam": round(prec, 4),
    "recall_spam": round(rec, 4),
    "f1_spam": round(f1, 4),
    "test_loss": round(te_loss, 4),
}
json.dump(metrics, open(os.path.join(LAB, "Output", "lstm_metrics.json"), "w"), indent=2)

# ----------------------------------------------------------------------
# figures
# ----------------------------------------------------------------------
plt.figure(figsize=(7, 5))
plt.plot(hist["train_loss"], label="train loss")
plt.plot(hist["val_loss"], label="val loss")
plt.plot(hist["val_acc"], label="val accuracy")
plt.title("LSTM training (SMS spam detection)")
plt.xlabel("Epoch"); plt.legend(); plt.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "lstm_training_curve.png"), dpi=120); plt.close()

cm = confusion_matrix(y_true, y_pred)
plt.figure(figsize=(5, 4))
plt.imshow(cm, cmap="Blues"); plt.colorbar()
plt.title("LSTM Confusion Matrix")
plt.xticks([0, 1], ["ham", "spam"]); plt.yticks([0, 1], ["ham", "spam"])
plt.xlabel("Predicted"); plt.ylabel("True")
for i in range(2):
    for j in range(2):
        plt.text(j, i, cm[i, j], ha="center", va="center",
                 color="white" if cm[i, j] > cm.max() / 2 else "black")
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "lstm_confusion_matrix.png"), dpi=120); plt.close()

print("\nSaved metrics (Output/lstm_metrics.json) and figures. Lab 7 complete.")

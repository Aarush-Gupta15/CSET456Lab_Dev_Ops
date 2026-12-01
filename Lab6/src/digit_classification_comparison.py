"""
CSET456 DevOps Lab 6 - Neural Network Architecture Experiment
Part B: Keep the TOTAL number of hidden nodes constant (~30) but change the
        DEPTH of the network, and study how fast each architecture reaches a
        target accuracy.

Architectures compared (all have 30 hidden nodes in total):
    1x30  ->  one hidden layer  of 30
    2x15  ->  two hidden layers of 15
    3x10  ->  three hidden layers of 10
    5x6   ->  five hidden layers of 6

Everything else (optimizer, learning rate, batch size, epochs, data split,
seed) is held identical so the only variable is network depth.

Task     : Handwritten digit classification (scikit-learn "digits")
Framework: PyTorch

Run from the Lab6 folder:  python src/digit_classification_comparison.py
"""

import os
import time
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader

from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# ----------------------------------------------------------------------
SEED = 42
np.random.seed(SEED)
torch.manual_seed(SEED)

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(LAB, "Output", "screenshots")
os.makedirs(SHOTS, exist_ok=True)

TARGET = 0.95     # target validation accuracy we time each model against
EPOCHS = 80
LR = 0.005
BS = 32

# ----------------------------------------------------------------------
# data
# ----------------------------------------------------------------------
digits = load_digits()
X = digits.data.astype("float32")
y = digits.target.astype("int64")

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=SEED, stratify=y)
X_train, X_val, y_train, y_val = train_test_split(
    X_train, y_train, test_size=0.2, random_state=SEED, stratify=y_train)

scaler = StandardScaler()
X_train = scaler.fit_transform(X_train)
X_val = scaler.transform(X_val)
X_test = scaler.transform(X_test)


def make_loader(Xa, ya, bs=BS, shuffle=False):
    ds = TensorDataset(torch.tensor(Xa, dtype=torch.float32),
                       torch.tensor(ya, dtype=torch.long))
    return DataLoader(ds, batch_size=bs, shuffle=shuffle)


# ----------------------------------------------------------------------
# model factory
# ----------------------------------------------------------------------
ARCHS = {
    "1x30": [30],
    "2x15": [15, 15],
    "3x10": [10, 10, 10],
    "5x6":  [6, 6, 6, 6, 6],
}


class MLP(nn.Module):
    def __init__(self, hidden, in_dim=64, n_classes=10):
        super().__init__()
        layers, prev = [], in_dim
        for h in hidden:
            layers += [nn.Linear(prev, h), nn.ReLU()]
            prev = h
        layers.append(nn.Linear(prev, n_classes))
        self.net = nn.Sequential(*layers)

    def forward(self, x):
        return self.net(x)


def evaluate(model, dl, crit):
    model.eval()
    correct = total = 0
    loss_sum = 0.0
    with torch.no_grad():
        for xb, yb in dl:
            out = model(xb)
            loss_sum += crit(out, yb).item() * xb.size(0)
            correct += (out.argmax(1) == yb).sum().item()
            total += xb.size(0)
    return correct / total, loss_sum / total


# ----------------------------------------------------------------------
# train every architecture under identical settings
# ----------------------------------------------------------------------
results = {}
histories = {}

for name, hidden in ARCHS.items():
    torch.manual_seed(SEED)       # identical weight-init regime per run
    train_dl = make_loader(X_train, y_train, shuffle=True)
    val_dl = make_loader(X_val, y_val)
    test_dl = make_loader(X_test, y_test)

    model = MLP(hidden)
    crit = nn.CrossEntropyLoss()
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    n_params = sum(p.numel() for p in model.parameters())

    val_hist, loss_hist = [], []
    epochs_to_target = None

    t0 = time.time()
    for ep in range(1, EPOCHS + 1):
        model.train()
        for xb, yb in train_dl:
            opt.zero_grad()
            loss = crit(model(xb), yb)
            loss.backward()
            opt.step()
        va_acc, _ = evaluate(model, val_dl, crit)
        _, tr_loss = evaluate(model, train_dl, crit)
        val_hist.append(va_acc)
        loss_hist.append(tr_loss)
        if epochs_to_target is None and va_acc >= TARGET:
            epochs_to_target = ep
    train_time = time.time() - t0

    te_acc, te_loss = evaluate(model, test_dl, crit)
    histories[name] = {"val_acc": val_hist, "train_loss": loss_hist}
    results[name] = {
        "Depth": len(hidden),
        "Params": n_params,
        "Epochs_to_95pct_val": epochs_to_target if epochs_to_target else f">{EPOCHS}",
        "Test_Accuracy_pct": round(te_acc * 100, 2),
        "Test_Loss": round(te_loss, 4),
        "Train_Time_s": round(train_time, 2),
    }
    print(f"{name:5s} | depth {len(hidden)} | params {n_params:4d} | "
          f"epochs->95% {epochs_to_target} | test_acc {te_acc*100:.2f}% | {train_time:.2f}s")

# ----------------------------------------------------------------------
# comparison table
# ----------------------------------------------------------------------
dfres = pd.DataFrame(results).T
print("\n================ FINAL COMPARISON ================")
print(dfres.to_string())
dfres.to_csv(os.path.join(LAB, "Output", "model_comparison_results.csv"))

# ----------------------------------------------------------------------
# figures
# ----------------------------------------------------------------------
plt.figure(figsize=(8, 5))
for name, h in histories.items():
    plt.plot(range(1, EPOCHS + 1), h["val_acc"], label=name)
plt.axhline(TARGET, ls="--", color="gray", label="95% target")
plt.title("Validation Accuracy vs Epoch\n(same 30 nodes, different depth)")
plt.xlabel("Epoch"); plt.ylabel("Validation accuracy"); plt.legend(); plt.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "val_accuracy_vs_epoch.png"), dpi=120); plt.close()

plt.figure(figsize=(8, 5))
for name, h in histories.items():
    plt.plot(range(1, EPOCHS + 1), h["train_loss"], label=name)
plt.title("Training Loss vs Epoch")
plt.xlabel("Epoch"); plt.ylabel("Training loss"); plt.legend(); plt.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "training_loss_vs_epoch.png"), dpi=120); plt.close()

names = list(results.keys())
ev = [results[n]["Epochs_to_95pct_val"] for n in names]
ev = [EPOCHS if isinstance(v, str) else v for v in ev]
plt.figure(figsize=(7, 5))
plt.bar(names, ev, color="#4C72B0")
plt.title("Epochs needed to reach 95% validation accuracy")
plt.xlabel("Architecture"); plt.ylabel("Epochs")
for i, v in enumerate(ev):
    plt.text(i, v + 0.4, str(v), ha="center")
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "epochs_to_target_bar.png"), dpi=120); plt.close()

ta = [results[n]["Test_Accuracy_pct"] for n in names]
plt.figure(figsize=(7, 5))
plt.bar(names, ta, color="#55A868")
plt.ylim(min(ta) - 2, 100)
plt.title("Final Test Accuracy by Architecture")
plt.xlabel("Architecture"); plt.ylabel("Accuracy (%)")
for i, v in enumerate(ta):
    plt.text(i, v + 0.1, f"{v:.1f}", ha="center")
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "test_accuracy_bar.png"), dpi=120); plt.close()

print("\nComparison CSV + 4 figures saved to Output/. Part B complete.")

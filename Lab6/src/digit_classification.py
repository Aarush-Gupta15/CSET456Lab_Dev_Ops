"""
CSET456 DevOps Lab 6 - Neural Network Architecture Experiment
Part A: Design a single hidden-layer neural network with 30 nodes and verify
        that it works correctly on a real classification task.

Task chosen : Handwritten digit classification
Dataset     : scikit-learn "digits" (1797 samples, 8x8 grayscale, 10 classes)
Framework   : PyTorch

Run from the Lab6 folder:  python src/digit_classification.py
"""

import os
import time
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")            # headless / save-to-file backend
import matplotlib.pyplot as plt

import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader

from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report, confusion_matrix

# ----------------------------------------------------------------------
# reproducibility + paths
# ----------------------------------------------------------------------
SEED = 42
np.random.seed(SEED)
torch.manual_seed(SEED)

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../Lab6
SHOTS = os.path.join(LAB, "Output", "screenshots")
DATA = os.path.join(LAB, "Data")
os.makedirs(SHOTS, exist_ok=True)
os.makedirs(DATA, exist_ok=True)

# ----------------------------------------------------------------------
# 1. Load the dataset
# ----------------------------------------------------------------------
digits = load_digits()
X = digits.data.astype("float32")      # (1797, 64)
y = digits.target.astype("int64")      # (1797,)
print("Dataset shape :", X.shape, "| classes:", len(np.unique(y)))

# keep a CSV copy of the data inside the repo
df = pd.DataFrame(X, columns=[f"px{i}" for i in range(X.shape[1])])
df["label"] = y
df.to_csv(os.path.join(DATA, "digits.csv"), index=False)

# ----------------------------------------------------------------------
# 2. Train / validation / test split + feature scaling
# ----------------------------------------------------------------------
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=SEED, stratify=y)
X_train, X_val, y_train, y_val = train_test_split(
    X_train, y_train, test_size=0.2, random_state=SEED, stratify=y_train)

X_test_raw = X_test.copy()             # keep raw pixels for the image plot

scaler = StandardScaler()
X_train = scaler.fit_transform(X_train)
X_val = scaler.transform(X_val)
X_test = scaler.transform(X_test)


def make_loader(Xa, ya, bs=32, shuffle=False):
    ds = TensorDataset(torch.tensor(Xa, dtype=torch.float32),
                       torch.tensor(ya, dtype=torch.long))
    return DataLoader(ds, batch_size=bs, shuffle=shuffle)


train_dl = make_loader(X_train, y_train, shuffle=True)
val_dl = make_loader(X_val, y_val)
test_dl = make_loader(X_test, y_test)

# ----------------------------------------------------------------------
# 3. The neural network: 64 -> [30] -> 10  (one hidden layer, 30 nodes)
# ----------------------------------------------------------------------
class MLP(nn.Module):
    def __init__(self, in_dim=64, hidden=(30,), n_classes=10):
        super().__init__()
        layers, prev = [], in_dim
        for h in hidden:
            layers += [nn.Linear(prev, h), nn.ReLU()]
            prev = h
        layers.append(nn.Linear(prev, n_classes))
        self.net = nn.Sequential(*layers)

    def forward(self, x):
        return self.net(x)


model = MLP(hidden=(30,))
n_params = sum(p.numel() for p in model.parameters())
print("Architecture  : 64 -> 30 -> 10")
print("Trainable params:", n_params)

criterion = nn.CrossEntropyLoss()
optimizer = torch.optim.Adam(model.parameters(), lr=0.005)


def evaluate(dl):
    model.eval()
    correct = total = 0
    loss_sum = 0.0
    with torch.no_grad():
        for xb, yb in dl:
            out = model(xb)
            loss_sum += criterion(out, yb).item() * xb.size(0)
            correct += (out.argmax(1) == yb).sum().item()
            total += xb.size(0)
    return correct / total, loss_sum / total


# ----------------------------------------------------------------------
# 4. Training loop
# ----------------------------------------------------------------------
EPOCHS = 80
hist = {"train_acc": [], "val_acc": [], "val_loss": []}
t0 = time.time()
for ep in range(1, EPOCHS + 1):
    model.train()
    for xb, yb in train_dl:
        optimizer.zero_grad()
        loss = criterion(model(xb), yb)
        loss.backward()
        optimizer.step()
    tr_acc, _ = evaluate(train_dl)
    va_acc, va_loss = evaluate(val_dl)
    hist["train_acc"].append(tr_acc)
    hist["val_acc"].append(va_acc)
    hist["val_loss"].append(va_loss)
    if ep == 1 or ep % 10 == 0:
        print(f"epoch {ep:3d} | train_acc {tr_acc:.3f} | val_acc {va_acc:.3f} | val_loss {va_loss:.3f}")
train_time = time.time() - t0

# ----------------------------------------------------------------------
# 5. Correctness check on the held-out test set
# ----------------------------------------------------------------------
test_acc, test_loss = evaluate(test_dl)
model.eval()
with torch.no_grad():
    y_pred = model(torch.tensor(X_test, dtype=torch.float32)).argmax(1).numpy()

print("\n=== CORRECTNESS CHECK (single hidden layer, 30 nodes) ===")
print(f"Test accuracy : {test_acc*100:.2f}%")
print(f"Test loss     : {test_loss:.4f}")
print(f"Training time : {train_time:.2f}s")
print("\nClassification report:\n", classification_report(y_test, y_pred))

# ----------------------------------------------------------------------
# 6. Figures
# ----------------------------------------------------------------------
plt.figure(figsize=(7, 5))
plt.plot(hist["train_acc"], label="Train accuracy")
plt.plot(hist["val_acc"], label="Validation accuracy")
plt.title("Single Hidden Layer (30 nodes) - Accuracy over epochs")
plt.xlabel("Epoch"); plt.ylabel("Accuracy"); plt.legend(); plt.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "single_training_curve.png"), dpi=120); plt.close()

cm = confusion_matrix(y_test, y_pred)
plt.figure(figsize=(6, 5))
plt.imshow(cm, cmap="Blues")
plt.title("Confusion Matrix (1x30)"); plt.colorbar()
plt.xlabel("Predicted label"); plt.ylabel("True label")
for i in range(10):
    for j in range(10):
        plt.text(j, i, cm[i, j], ha="center", va="center", fontsize=7,
                 color="white" if cm[i, j] > cm.max() / 2 else "black")
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "single_confusion_matrix.png"), dpi=120); plt.close()

plt.figure(figsize=(8, 3.5))
for k in range(10):
    plt.subplot(2, 5, k + 1)
    plt.imshow(X_test_raw[k].reshape(8, 8), cmap="gray")
    plt.title(f"pred {y_pred[k]} / true {y_test[k]}", fontsize=8)
    plt.axis("off")
plt.suptitle("Sample test predictions (1x30)")
plt.tight_layout(); plt.savefig(os.path.join(SHOTS, "single_sample_predictions.png"), dpi=120); plt.close()

print("\nFigures written to Output/screenshots/. Part A complete.")

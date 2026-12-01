# Lab 6 — Neural Network Architecture Experiment

**Course:** CSET456 DevOps Lab
**Framework:** PyTorch · scikit-learn · matplotlib

## Aim

Design a neural network with a **single hidden layer of 30 nodes**, verify that it
works correctly on a real task, and then **redistribute the same 30 hidden nodes
across deeper architectures** (keeping the total node count constant). The goal is
to understand how the *shape* of a network — its depth vs. width — changes **how
fast it reaches a given accuracy**, even when the total number of hidden units is
the same.

## Task & Dataset

I chose **handwritten digit classification** using the scikit-learn `digits`
dataset:

- 1,797 samples, each an **8×8 grayscale image flattened to 64 features**
- **10 classes** (digits 0–9)
- Split 64% train / 16% validation / 20% test, features standardized with
  `StandardScaler`

The dataset is saved to [`Data/digits.csv`](Data/digits.csv) for reproducibility.

## Experiment Design

All models keep **30 hidden nodes in total**; only the depth changes:

| Name | Hidden layers | Nodes per layer | Total hidden nodes |
|------|---------------|-----------------|--------------------|
| 1×30 | 1 | 30 | 30 |
| 2×15 | 2 | 15, 15 | 30 |
| 3×10 | 3 | 10, 10, 10 | 30 |
| 5×6  | 5 | 6, 6, 6, 6, 6 | 30 |

Everything else is held identical so depth is the only variable: **Adam (lr =
0.005)**, batch size 32, 80 epochs, ReLU activations, `CrossEntropyLoss`, and a
fixed random seed (42). For each run I record the number of epochs needed to first
reach **95% validation accuracy**, the final test accuracy/loss, the parameter
count, and the training time.

## How to Run

```bash
cd Lab6
python src/digit_classification.py              # Part A: single 1x30 model + correctness check
python src/digit_classification_comparison.py   # Part B: depth comparison
```

- `src/digit_classification.py` — builds the single-hidden-layer (30-node) network,
  trains it, and checks correctness on the test set (accuracy, classification
  report, confusion matrix, sample predictions).
- `src/digit_classification_comparison.py` — trains all four architectures under
  identical settings and produces the comparison table and plots.

## Part A — Correctness of the single 30-node network

The `64 → 30 → 10` network (2,260 trainable parameters) trains cleanly and
classifies digits correctly:

- **Test accuracy: 96.94%**, test loss 0.1091, trained in ~2 s
- Balanced precision/recall across all 10 digits (macro-avg F1 = 0.97)

![Training curve](Output/screenshots/single_training_curve.png)
![Confusion matrix](Output/screenshots/single_confusion_matrix.png)
![Sample predictions](Output/screenshots/single_sample_predictions.png)

The confusion matrix shows errors concentrated on visually similar digits (e.g. 1
vs 8), which is exactly what we would expect — confirming the network is behaving
sensibly, not memorizing noise.

## Part B — Same 30 nodes, different depth

| Architecture | Depth | Params | Epochs to 95% val | Test accuracy | Test loss |
|--------------|:-----:|:------:|:-----------------:|:-------------:|:---------:|
| **1×30** | 1 | 2,260 | **3** | **96.94%** | 0.1091 |
| 2×15 | 2 | 1,375 | 5 | 96.11% | 0.1861 |
| 3×10 | 3 | 980 | 11 | 95.00% | 0.3679 |
| 5×6  | 5 | 628 | never (>80) | 89.72% | 4.8401 |

![Validation accuracy vs epoch](Output/screenshots/val_accuracy_vs_epoch.png)
![Training loss vs epoch](Output/screenshots/training_loss_vs_epoch.png)
![Epochs to target](Output/screenshots/epochs_to_target_bar.png)
![Test accuracy](Output/screenshots/test_accuracy_bar.png)

## Observations

1. **Wider-and-shallower reaches the target fastest.** With the same 30 nodes, the
   single-layer 1×30 network crosses 95% validation accuracy in just **3 epochs**,
   while 2×15 needs 5, 3×10 needs 11, and 5×6 never gets there within 80 epochs.
2. **More layers ≠ more capacity here.** Counterintuitively, the deeper models have
   *fewer* parameters (2,260 → 1,375 → 980 → 628). Splitting a fixed node budget
   across more layers reduces the number of connections, so depth here trades raw
   capacity for (in principle) more non-linear composition.
3. **Depth makes optimization harder on a small dataset.** The deepest 5×6 network
   has the longest gradient path through the narrowest layers (only 6 units each),
   which slows learning and leaves it stuck around ~90%. Its test loss (4.84) shows
   it is both under-trained and poorly calibrated.
4. **Convergence speed, not just final accuracy, is the real differentiator.** All
   of 1×30, 2×15, 3×10 eventually land at ~95–97% test accuracy, but the number of
   epochs to get there grows sharply with depth — the core point of this
   experiment.

## Conclusion

For this task and this node budget, a **shallow, wide network (1×30) is both the
fastest to train and the most accurate.** As the same 30 nodes are spread across
more layers, each layer becomes narrower, the network has fewer parameters, and
optimization becomes progressively harder — so it takes more epochs to reach the
same accuracy, and beyond a point (5×6) it fails to reach it at all. Depth is
powerful when paired with enough width per layer and enough data; starved of both,
a deeper network of the *same* total size converges more slowly than a wide one.

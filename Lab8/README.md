# Lab 8 — Transformer vs LSTM on the Same Task

**Course:** CSET456 DevOps Lab
**Framework:** PyTorch · scikit-learn · matplotlib

## Aim

Take the **Lab 7** problem (SMS spam detection) and solve it again with an
**open-source Transformer model**, then compare the two approaches on both
**performance** (accuracy / F1) and **computation** (parameters, training time,
inference latency, model size).

## Task & Dataset

Identical to Lab 7 — SMS spam detection on [`Data/sms.tsv`](Data/sms.tsv), using
the **same deterministic split and vocabulary** (`src/text_utils.py` is the same
module as Lab 7). This guarantees the LSTM and the Transformer are compared on
exactly the same data.

## The Transformer model

> **Note:** this workspace has no internet access to the Hugging Face model hub, so
> instead of downloading a pretrained checkpoint (e.g. DistilBERT) the experiment
> builds a Transformer **encoder from scratch** with PyTorch's open-source
> `nn.TransformerEncoder` — the same multi-head self-attention architecture that
> underlies BERT-style models — and trains it on the SMS data. Both models are
> trained under identical settings on the same machine, which actually makes the
> *computation* comparison cleaner (no pretrained head-start on either side).

```
Token Embedding(64) + Positional Embedding
      -> TransformerEncoder(2 layers, 4 heads, d_model=64, ff=128)
      -> mean-pool over real tokens -> Linear(64 -> 2)
```

Padding positions are masked out of attention (`src_key_padding_mask`). Training
mirrors Lab 7 exactly: Adam (lr 1e-3), class-weighted cross-entropy, batch size 64,
10 epochs. For a fair head-to-head, this script **also retrains the Lab 7 LSTM** on
the same data in the same run.

## How to Run

```bash
cd Lab8
python src/transformer_vs_lstm.py
```

## Results

| Model | Params | Size (MB) | Train time (10 ep) | Inference (ms/msg) | Test acc | Precision (spam) | Recall (spam) | F1 (spam) |
|-------|:------:|:---------:|:------------------:|:------------------:|:--------:|:----------------:|:-------------:|:---------:|
| **LSTM** | 353,538 | 1.41 | **3.79 s** | **0.030** | 97.94% | 0.926 | 0.931 | **0.928** |
| **Transformer** | 389,762 | 1.56 | 20.32 s | 0.107 | 97.76% | 0.919 | 0.925 | 0.922 |

![Validation accuracy comparison](Output/screenshots/val_accuracy_comparison.png)
![Accuracy](Output/screenshots/cmp_accuracy.png)
![F1](Output/screenshots/cmp_f1.png)
![Parameters](Output/screenshots/cmp_params.png)
![Training time](Output/screenshots/cmp_train_time.png)
![Inference latency](Output/screenshots/cmp_inference.png)
![Transformer confusion matrix](Output/screenshots/transformer_confusion_matrix.png)

## Performance vs Computation — the comparison

**Performance:** the two models are essentially tied — LSTM 97.94% / F1 0.928 vs
Transformer 97.76% / F1 0.922. The Transformer reaches a strong validation accuracy
*earlier* (92% already at epoch 1, because self-attention sees the whole message at
once instead of stepping through it), but both plateau at the same place.

**Computation:** this is where they diverge sharply —

- **Training time:** the Transformer takes **~5.4× longer** (20.3 s vs 3.8 s). Self-
  attention is O(L²·d) per layer and there are 2 layers with 4 heads, versus the
  LSTM's single lightweight recurrent pass.
- **Inference latency:** **~3.6× slower** per message (0.107 ms vs 0.030 ms).
- **Size:** the Transformer has ~10% more parameters (389K vs 353K) and a slightly
  larger footprint (1.56 MB vs 1.41 MB). For both, the word-embedding table
  dominates the parameter count.

## Observations

1. **Bigger/newer is not automatically better.** On a small, fairly easy dataset
   like SMS spam, a from-scratch Transformer does **not** beat a simple LSTM — it
   matches it while costing several times more compute.
2. **Transformers shine with scale, not here.** Their advantage (parallelism,
   long-range attention, transfer learning) really shows up with *pretraining* and
   *long sequences*. With 40-token messages and no pretrained weights, that
   advantage is neutralised, and the extra cost is pure overhead.
3. **The right tradeoff is task-dependent.** If you need the cheapest, fastest spam
   filter, the LSTM wins here. A Transformer would become worthwhile with a
   pretrained checkpoint and/or much longer, more complex text.

## Conclusion

Solving the Lab 7 task with a Transformer gives **the same accuracy (~97.8%) at
roughly 5× the training cost and ~3.5× the inference cost** of the LSTM. The
experiment shows that model choice is a performance-vs-computation tradeoff:
self-attention buys faster early convergence and scales to much harder problems, but
for a small, short-text classification task a lightweight LSTM is the more efficient
choice for the same result.

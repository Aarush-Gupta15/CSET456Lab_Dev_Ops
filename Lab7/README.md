# Lab 7 — Sequence Modelling with an LSTM

**Course:** CSET456 DevOps Lab
**Framework:** PyTorch · scikit-learn · matplotlib

## Aim

Pick a task and solve it with a **Long Short-Term Memory (LSTM)** network. The same
task is reused in **Lab 8**, where an open-source **Transformer** tackles the same
problem so the two approaches can be compared.

## Task & Dataset

**Task:** SMS spam detection — a binary text-classification problem (ham vs spam).

**Dataset:** the SMS Spam Collection ([`Data/sms.tsv`](Data/sms.tsv)) — 5,574
real text messages, of which ~13% (747) are spam. The class imbalance makes this a
good test of a sequence model, because plain accuracy can be misleading, so
precision / recall / F1 on the spam class are reported as well.

Split: 70% train / 10% validation / 20% test (deterministic, seed 42). The
vocabulary (top 5,000 words + `<pad>`/`<unk>`) is built on the **training split
only** to avoid leakage. All of this lives in `src/text_utils.py`, which Lab 8
reuses verbatim so both models see identical data.

## Model

A compact recurrent classifier:

```
Embedding(vocab=5002, dim=64)  ->  LSTM(hidden=64)  ->  Linear(64 -> 2)
```

Messages are tokenized, mapped to word IDs, padded/truncated to 40 tokens, and fed
through the embedding + LSTM. The final hidden state is passed to a linear layer for
the ham/spam decision. Training uses Adam (lr 1e-3), cross-entropy with
**class weights** (to offset the imbalance), batch size 64, for 10 epochs.

## How to Run

```bash
cd Lab7
python src/lstm_spam.py
```

## Results

| Metric | Value |
|--------|:-----:|
| Test accuracy | **97.94%** |
| Precision (spam) | 0.925 |
| Recall (spam) | 0.931 |
| F1 (spam) | 0.928 |
| Trainable parameters | 353,538 |
| Training time (10 epochs, CPU) | ~4 s |

![LSTM training curve](Output/screenshots/lstm_training_curve.png)
![LSTM confusion matrix](Output/screenshots/lstm_confusion_matrix.png)

Validation accuracy climbs from ~88% to ~98% within 10 epochs. On the held-out test
set the LSTM catches **93% of spam** while keeping ham precision at 0.99 — i.e. it
rarely flags a genuine message as spam, which is the behaviour you want from a spam
filter.

## Observations

- The LSTM learns the sequential cues of spam (phrases like "free", "win", "claim",
  shortcodes, prize language) rather than just bag-of-words counts, and converges
  quickly on this relatively small dataset.
- Class weighting matters: without it the model is biased toward the majority "ham"
  class and spam recall suffers. Weighting pushes spam recall up to 0.93.
- Most of the 353K parameters sit in the embedding table (5002 × 64 ≈ 320K); the
  recurrent core itself is small. This is worth remembering for the Lab 8
  comparison against a Transformer.

## Conclusion

An LSTM solves SMS spam detection well — ~98% accuracy and 0.93 F1 on the minority
spam class, trained in seconds on CPU. The exact same task, split, and vocabulary
are carried into **Lab 8**, where a Transformer model is applied to the same problem
and the two are compared on both accuracy and computational cost.

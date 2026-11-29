"""
Step 5 - Model evaluation on the TEST set (images the model has never seen)
Toll booth project

Assignment items covered here:
  - Validation / test loss
  - Plotting losses ................ (training_curves.png from train.py)
  - Confusion matrix, TP / TN / FP / FN per class
  - Precision, Recall (TPR), FPR, Accuracy, F1
  - ROC curves and AUC (one-vs-rest, per class)
  - Classification threshold ....... heavy-vehicle detector, threshold sweep
  - Visualizing filters ............ first convolution layer
  - Visualizing feature maps ....... one image through the network
  - Visualizing classifier layers .. classifier weights + 2D feature space (PCA)
  - Bonus: toll-category accuracy and revenue impact

Run:  python ai\\evaluate.py
"""

import csv
import json

import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.decomposition import PCA
from sklearn.metrics import auc, confusion_matrix, roc_curve

from data_prep import MODELS_DIR, REPORTS_DIR, get_dataloaders
from model import TollNet
from toll_config import CATEGORY, CATEGORY_NAME, FEE_EUR, HEAVY_CATEGORIES, SHORT_NAME

OUT = REPORTS_DIR / "evaluation"
OUT.mkdir(parents=True, exist_ok=True)
COLORS = ["#534AB7", "#1D9E75", "#D85A30", "#378ADD", "#BA7517", "#D4537E", "#639922"]


def denorm(t, mean, std):
    m = torch.tensor(mean).view(3, 1, 1)
    s = torch.tensor(std).view(3, 1, 1)
    return (t.cpu() * s + m).clamp(0, 1).permute(1, 2, 0).numpy()


# ---------------- Predictions ----------------
@torch.no_grad()
def predict(model, loader, device):
    model.eval()
    probs, targets, feats, images = [], [], [], []
    features = {}
    hook = model.classifier[1].register_forward_hook(           # after avg-pool + flatten
        lambda m, i, o: features.__setitem__("f", o.detach().cpu()))
    for x, y in loader:
        logits = model(x.to(device))
        probs.append(F.softmax(logits.float(), dim=1).cpu())
        targets.append(y)
        feats.append(features["f"])
        images.append(x)
    hook.remove()
    return (torch.cat(probs).numpy(), torch.cat(targets).numpy(),
            torch.cat(feats).numpy(), torch.cat(images))


# ---------------- Plots ----------------
def plot_confusion(cm, labels, path, title, normalize=True):
    data = cm / cm.sum(axis=1, keepdims=True) if normalize else cm
    fig, ax = plt.subplots(figsize=(8, 6.5))
    im = ax.imshow(data, cmap="Blues", vmin=0, vmax=1 if normalize else None)
    ax.set_xticks(range(len(labels)), labels, rotation=35, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    for i in range(len(labels)):
        for j in range(len(labels)):
            txt = f"{data[i, j]*100:.0f}%\n({cm[i, j]})" if normalize else str(cm[i, j])
            ax.text(j, i, txt, ha="center", va="center", fontsize=8,
                    color="white" if data[i, j] > (0.5 if normalize else data.max() / 2)
                    else "black")
    fig.colorbar(im, ax=ax, fraction=0.046)
    ax.set_title(title)
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close()


def plot_roc(probs, targets, labels):
    plt.figure(figsize=(7.5, 6.5))
    aucs = {}
    for k, name in enumerate(labels):
        fpr, tpr, _ = roc_curve(targets == k, probs[:, k])
        aucs[name] = auc(fpr, tpr)
        plt.plot(fpr, tpr, color=COLORS[k % len(COLORS)], label=f"{name} (AUC {aucs[name]:.3f})")
    plt.plot([0, 1], [0, 1], "k--", lw=0.8, label="random guess")
    plt.xlabel("False positive rate (FPR)")
    plt.ylabel("True positive rate (TPR / recall)")
    plt.title("ROC curves - one vs rest")
    plt.legend(fontsize=8, loc="lower right")
    plt.tight_layout()
    plt.savefig(OUT / "roc_curves.png", dpi=120)
    plt.close()
    return aucs


def threshold_analysis(probs, targets, classes):
    """Binary question for the toll booth: 'is this a heavy vehicle?'"""
    heavy_idx = [i for i, c in enumerate(classes) if CATEGORY[c] in HEAVY_CATEGORIES]
    score = probs[:, heavy_idx].sum(axis=1)
    truth = np.isin(targets, heavy_idx)

    rows = []
    thresholds = np.round(np.arange(0.05, 0.96, 0.05), 2)
    for t in thresholds:
        pred = score >= t
        tp = int((pred & truth).sum())
        fp = int((pred & ~truth).sum())
        fn = int((~pred & truth).sum())
        tn = int((~pred & ~truth).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        rows.append({"threshold": float(t), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                     "precision": precision, "recall": recall})

    plt.figure(figsize=(8, 5))
    plt.plot(thresholds, [r["precision"] for r in rows], marker="o", ms=3,
             color="#378ADD", label="precision")
    plt.plot(thresholds, [r["recall"] for r in rows], marker="o", ms=3,
             color="#D85A30", label="recall")
    plt.axvline(0.5, color="gray", ls="--", lw=0.8, label="default 0.5")
    plt.xlabel("Threshold on P(heavy vehicle)")
    plt.ylabel("Score")
    plt.title("Classification threshold - heavy-vehicle lane decision")
    plt.legend()
    plt.tight_layout()
    plt.savefig(OUT / "threshold_heavy_vehicle.png", dpi=120)
    plt.close()
    return rows


def plot_filters(model):
    w = model.featurizer[0][0].weight.detach().cpu()           # 32 x 3 x 3 x 3
    w = (w - w.min()) / (w.max() - w.min())
    fig, axes = plt.subplots(4, 8, figsize=(8, 4.4))
    for i, ax in enumerate(axes.ravel()):
        ax.imshow(w[i].permute(1, 2, 0).numpy(), interpolation="nearest")
        ax.axis("off")
    fig.suptitle("First convolution layer: 32 learned 3x3 RGB filters")
    plt.tight_layout()
    plt.savefig(OUT / "filters_first_layer.png", dpi=120)
    plt.close()


@torch.no_grad()
def plot_feature_maps(model, image, label, mean, std, device):
    stages = {"Stem": 0, "Residual 1": 1, "Residual 2": 2, "Inception": 3, "Dense block": 5}
    maps = {}
    hooks = [model.featurizer[i].register_forward_hook(
        lambda m, inp, out, n=name: maps.__setitem__(n, out[0].float().cpu()))
        for name, i in stages.items()]
    model.eval()
    model(image.unsqueeze(0).to(device))
    for h in hooks:
        h.remove()

    n_show = 8
    fig, axes = plt.subplots(len(stages), n_show + 1, figsize=(13, 8))
    for r, name in enumerate(stages):
        fm = maps[name]
        top = fm.mean(dim=(1, 2)).argsort(descending=True)[:n_show]    # most active channels
        axes[r, 0].imshow(denorm(image, mean, std))
        axes[r, 0].set_title(f"{name}\n{tuple(fm.shape)}", fontsize=8)
        for c, ch in enumerate(top):
            axes[r, c + 1].imshow(fm[ch], cmap="viridis")
        for ax in axes[r]:
            ax.axis("off")
    fig.suptitle(f"Feature maps for one test image ({label}) - most active channels")
    plt.tight_layout()
    plt.savefig(OUT / "feature_maps.png", dpi=110)
    plt.close()


def plot_classifier(model, feats, targets, labels):
    w = model.classifier[3].weight.detach().cpu().numpy()      # 7 x 256
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))
    im = ax1.imshow(w, aspect="auto", cmap="coolwarm")
    ax1.set_yticks(range(len(labels)), labels)
    ax1.set_xlabel("Feature index (256 features from the featurizer)")
    ax1.set_title("Classifier layer weights")
    fig.colorbar(im, ax=ax1, fraction=0.03)

    xy = PCA(n_components=2, random_state=0).fit_transform(feats)
    for k, name in enumerate(labels):
        m = targets == k
        ax2.scatter(xy[m, 0], xy[m, 1], s=6, alpha=0.6, color=COLORS[k % len(COLORS)], label=name)
    ax2.set_title("Feature space before the classifier (PCA to 2D)")
    ax2.legend(fontsize=8, markerscale=2)
    plt.tight_layout()
    plt.savefig(OUT / "classifier_layer.png", dpi=120)
    plt.close()


def plot_mistakes(images, probs, targets, labels, mean, std, n=12):
    preds = probs.argmax(1)
    wrong = np.where(preds != targets)[0]
    if len(wrong) == 0:
        return
    worst = wrong[np.argsort(-probs[wrong, preds[wrong]])][:n]      # most confident mistakes
    cols = 6
    rows = int(np.ceil(len(worst) / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 2.3, rows * 2.6))
    for ax in np.atleast_1d(axes).ravel():
        ax.axis("off")
    for ax, i in zip(np.atleast_1d(axes).ravel(), worst):
        ax.imshow(denorm(images[i], mean, std))
        ax.set_title(f"true: {labels[targets[i]]}\npred: {labels[preds[i]]} "
                     f"({probs[i, preds[i]]*100:.0f}%)", fontsize=8)
    fig.suptitle("Most confident mistakes on the test set")
    plt.tight_layout()
    plt.savefig(OUT / "misclassified_examples.png", dpi=110)
    plt.close()


# ---------------- Main ----------------
def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    ckpt = torch.load(MODELS_DIR / "best_model.pt", map_location=device, weights_only=False)
    cfg = ckpt["config"]
    classes = cfg["classes"]
    labels = [SHORT_NAME.get(c, c) for c in classes]

    model = TollNet(n_classes=len(classes)).to(device)
    model.load_state_dict(ckpt["model_state_dict"])
    print(f"Loaded best model from epoch {ckpt['epoch']}")

    _, _, test_loader, _ = get_dataloaders(batch_size=128, balance="none")
    probs, targets, feats, images = predict(model, test_loader, device)
    preds = probs.argmax(1)

    # ---- loss and accuracy
    test_loss = F.nll_loss(torch.log(torch.tensor(probs) + 1e-12), torch.tensor(targets)).item()
    accuracy = float((preds == targets).mean())
    print(f"\nTest images: {len(targets)}")
    print(f"Test loss    : {test_loss:.4f}")
    print(f"Test accuracy: {accuracy*100:.2f}%")

    # ---- confusion matrix and per-class TP / FP / FN / TN
    cm = confusion_matrix(targets, preds, labels=range(len(classes)))
    plot_confusion(cm, labels, OUT / "confusion_matrix.png", "Confusion matrix (test set)")
    plot_confusion(cm, labels, OUT / "confusion_matrix_counts.png",
                   "Confusion matrix - counts", normalize=False)

    aucs = plot_roc(probs, targets, labels)

    total = cm.sum()
    per_class = []
    print(f"\n{'Class':<10}{'TP':>6}{'FP':>6}{'FN':>6}{'TN':>7}{'Prec':>8}{'Recall':>8}"
          f"{'FPR':>8}{'F1':>8}{'AUC':>8}")
    for k, name in enumerate(labels):
        tp = int(cm[k, k])
        fp = int(cm[:, k].sum() - tp)
        fn = int(cm[k, :].sum() - tp)
        tn = int(total - tp - fp - fn)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        fpr = fp / (fp + tn) if fp + tn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class.append({"class": classes[k], "TP": tp, "FP": fp, "FN": fn, "TN": tn,
                          "precision": precision, "recall_TPR": recall, "FPR": fpr,
                          "F1": f1, "AUC": aucs[name], "support": tp + fn})
        print(f"{name:<10}{tp:>6}{fp:>6}{fn:>6}{tn:>7}{precision:>8.3f}{recall:>8.3f}"
              f"{fpr:>8.3f}{f1:>8.3f}{aucs[name]:>8.3f}")
    macro_f1 = float(np.mean([r["F1"] for r in per_class]))
    macro_auc = float(np.mean(list(aucs.values())))
    print(f"\nMacro F1: {macro_f1:.3f} | Macro AUC: {macro_auc:.3f}")

    with open(OUT / "metrics_per_class.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=per_class[0].keys())
        writer.writeheader()
        writer.writerows(per_class)

    # ---- classification threshold (heavy-vehicle lane)
    rows = threshold_analysis(probs, targets, classes)
    print("\nHeavy-vehicle detector (Truck + Big Truck) - threshold sweep:")
    print(f"{'thr':>5}{'precision':>11}{'recall':>8}{'missed heavy':>14}")
    for r in rows:
        if r["threshold"] in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
            print(f"{r['threshold']:>5.1f}{r['precision']:>11.3f}{r['recall']:>8.3f}{r['fn']:>14}")

    # ---- toll category accuracy and revenue
    cat_true = np.array([CATEGORY[classes[t]] for t in targets])
    cat_pred = np.array([CATEGORY[classes[p]] for p in preds])
    cat_acc = float((cat_true == cat_pred).mean())
    fee_true = np.array([FEE_EUR[c] for c in cat_true])
    fee_pred = np.array([FEE_EUR[c] for c in cat_pred])
    under = float(np.clip(fee_true - fee_pred, 0, None).sum())
    over = float(np.clip(fee_pred - fee_true, 0, None).sum())
    cat_ids = sorted(CATEGORY_NAME)
    cat_cm = confusion_matrix(cat_true, cat_pred, labels=cat_ids)
    plot_confusion(cat_cm, [CATEGORY_NAME[c] for c in cat_ids],
                   OUT / "toll_category_confusion.png", "Toll category confusion (test set)")
    print(f"\nToll category accuracy: {cat_acc*100:.2f}%  (vehicle class accuracy "
          f"{accuracy*100:.2f}%)")
    print(f"Revenue on test set: expected {fee_true.sum():.0f} EUR, charged "
          f"{fee_pred.sum():.0f} EUR")
    print(f"  under-charged: {under:.0f} EUR | over-charged: {over:.0f} EUR")

    # ---- visualizations
    plot_filters(model)
    heavy = [i for i in range(len(targets))
             if classes[targets[i]] == "Big Truck" and preds[i] == targets[i]]
    idx = heavy[0] if heavy else 0
    plot_feature_maps(model, images[idx], classes[targets[idx]], cfg["mean"], cfg["std"], device)
    plot_classifier(model, feats, targets, labels)
    plot_mistakes(images, probs, targets, labels, cfg["mean"], cfg["std"])

    summary = {
        "best_epoch": ckpt["epoch"], "test_images": int(len(targets)),
        "test_loss": test_loss, "test_accuracy": accuracy,
        "macro_f1": macro_f1, "macro_auc": macro_auc,
        "toll_category_accuracy": cat_acc,
        "revenue_expected_eur": float(fee_true.sum()),
        "revenue_charged_eur": float(fee_pred.sum()),
        "under_charged_eur": under, "over_charged_eur": over,
        "per_class": per_class,
        "confusion_matrix": cm.tolist(), "classes": classes,
    }
    (MODELS_DIR / "test_metrics.json").write_text(json.dumps(summary, indent=2))
    print(f"\nAll figures saved in {OUT}")
    print(f"Metrics saved in {MODELS_DIR / 'test_metrics.json'}")


if __name__ == "__main__":
    main()
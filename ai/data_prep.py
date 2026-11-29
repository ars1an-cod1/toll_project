"""
Step 2 - Data preparation
Toll booth project: vehicle type classification

Covers the "Data Preparation" items from the assignment:
  - Index splitter ........ stratified train / val / test split (70 / 15 / 15)
  - Image resizer ......... every image -> 128 x 128
  - Data augmentation ..... flip, small rotation, crop, color jitter (train only)
  - Tensor transforms ..... PIL image -> tensor
  - Standardization /
    Normalizer ............ mean / std computed on the TRAIN set only
  - Imbalanced classes .... WeightedRandomSampler (or class weights in the loss)

Used in two ways:
  1. Run it directly  ->  python ai\\data_prep.py
     Creates the split, computes statistics and saves report figures.
  2. Import it later  ->  from data_prep import get_dataloaders
     The training script gets ready-made DataLoaders.
"""

import json
import os
import random
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import torch
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import datasets, transforms

# ---------------- Settings ----------------
PROJECT_DIR = Path(os.environ.get("TOLL_PROJECT", r"C:\toll_project"))
DATA_DIR = PROJECT_DIR / "data"
MODELS_DIR = PROJECT_DIR / "models"
REPORTS_DIR = PROJECT_DIR / "reports"
SPLIT_FILE = MODELS_DIR / "splits.json"   # which image goes to which set
STATS_FILE = MODELS_DIR / "stats.json"    # mean / std of the train set

IMG_SIZE = 128
VAL_SIZE = 0.15
TEST_SIZE = 0.15
SEED = 42

MODELS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


# ---------------- Helper dataset ----------------
class TransformSubset(Dataset):
    """A part of the dataset (given by indices) with its own transform."""

    def __init__(self, base, indices, transform):
        self.base = base
        self.indices = list(indices)
        self.transform = transform

    def __len__(self):
        return len(self.indices)

    def __getitem__(self, i):
        path, label = self.base.samples[self.indices[i]]
        image = self.base.loader(path)          # PIL image (RGB)
        return self.transform(image), label

    @property
    def targets(self):
        return [self.base.targets[i] for i in self.indices]


# ---------------- 1. Index splitter ----------------
def make_or_load_split(base):
    """Stratified 70/15/15 split. Saved to disk so it is identical every run."""
    if SPLIT_FILE.exists():
        split = json.loads(SPLIT_FILE.read_text())
        if split["n_images"] == len(base.samples) and split["classes"] == base.classes:
            return split

    all_idx = list(range(len(base.samples)))
    targets = base.targets

    train_idx, temp_idx = train_test_split(
        all_idx, test_size=VAL_SIZE + TEST_SIZE,
        stratify=targets, random_state=SEED)
    temp_targets = [targets[i] for i in temp_idx]
    val_idx, test_idx = train_test_split(
        temp_idx, test_size=TEST_SIZE / (VAL_SIZE + TEST_SIZE),
        stratify=temp_targets, random_state=SEED)

    split = {
        "classes": base.classes,
        "n_images": len(base.samples),
        "train": sorted(train_idx),
        "val": sorted(val_idx),
        "test": sorted(test_idx),
    }
    SPLIT_FILE.write_text(json.dumps(split))
    return split


# ---------------- 2. Standardization statistics ----------------
def compute_mean_std(base, train_idx):
    """Per-channel mean and std of the TRAIN images (after resizing)."""
    if STATS_FILE.exists():
        return json.loads(STATS_FILE.read_text())

    plain = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
    ])
    loader = DataLoader(TransformSubset(base, train_idx, plain),
                        batch_size=256, shuffle=False, num_workers=0)

    n_pixels = 0
    channel_sum = torch.zeros(3)
    channel_sq_sum = torch.zeros(3)
    for x, _ in loader:
        n_pixels += x.numel() / 3
        channel_sum += x.sum(dim=[0, 2, 3])
        channel_sq_sum += (x ** 2).sum(dim=[0, 2, 3])

    mean = channel_sum / n_pixels
    std = (channel_sq_sum / n_pixels - mean ** 2).sqrt()
    stats = {"mean": mean.tolist(), "std": std.tolist()}
    STATS_FILE.write_text(json.dumps(stats))
    return stats


# ---------------- 3. Transforms ----------------
def build_transforms(mean, std):
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(IMG_SIZE, scale=(0.8, 1.0), ratio=(0.9, 1.1)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomRotation(degrees=10),
        transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.3),
        transforms.ToTensor(),
        transforms.Normalize(mean, std),
    ])
    eval_tf = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(mean, std),
    ])
    return train_tf, eval_tf


# ---------------- 4. Imbalanced classes ----------------
def class_counts(targets, n_classes):
    c = Counter(targets)
    return [c[i] for i in range(n_classes)]


def make_sampler(train_targets, n_classes):
    """Rare classes are drawn more often, so every class is seen ~equally."""
    counts = class_counts(train_targets, n_classes)
    sample_weights = [1.0 / counts[t] for t in train_targets]
    return WeightedRandomSampler(sample_weights, num_samples=len(train_targets),
                                 replacement=True)


def make_class_weights(train_targets, n_classes):
    """Alternative to the sampler: weights for CrossEntropyLoss(weight=...)."""
    counts = class_counts(train_targets, n_classes)
    total = sum(counts)
    return torch.tensor([total / (n_classes * c) for c in counts], dtype=torch.float32)


# ---------------- Main entry for the training script ----------------
def get_dataloaders(batch_size=64, balance="sampler", num_workers=0):
    """
    Returns: train_loader, val_loader, test_loader, info
    balance: "sampler" -> WeightedRandomSampler
             "weights" -> normal shuffle, use info["class_weights"] in the loss
             "none"    -> no balancing (for comparison)
    """
    base = datasets.ImageFolder(DATA_DIR)
    split = make_or_load_split(base)
    stats = compute_mean_std(base, split["train"])
    train_tf, eval_tf = build_transforms(stats["mean"], stats["std"])

    train_ds = TransformSubset(base, split["train"], train_tf)
    val_ds = TransformSubset(base, split["val"], eval_tf)
    test_ds = TransformSubset(base, split["test"], eval_tf)

    n_classes = len(base.classes)
    pin = torch.cuda.is_available()

    if balance == "sampler":
        train_loader = DataLoader(train_ds, batch_size=batch_size,
                                  sampler=make_sampler(train_ds.targets, n_classes),
                                  num_workers=num_workers, pin_memory=pin)
    else:
        train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True,
                                  num_workers=num_workers, pin_memory=pin)

    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False,
                            num_workers=num_workers, pin_memory=pin)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False,
                             num_workers=num_workers, pin_memory=pin)

    info = {
        "classes": base.classes,
        "mean": stats["mean"],
        "std": stats["std"],
        "img_size": IMG_SIZE,
        "class_weights": make_class_weights(train_ds.targets, n_classes),
        "sizes": {"train": len(train_ds), "val": len(val_ds), "test": len(test_ds)},
    }
    return train_loader, val_loader, test_loader, info


# ---------------- Report figures (only when run directly) ----------------
def denormalize(t, mean, std):
    m = torch.tensor(mean).view(3, 1, 1)
    s = torch.tensor(std).view(3, 1, 1)
    return (t * s + m).clamp(0, 1).permute(1, 2, 0).numpy()


def figure_split(base, split):
    n = len(base.classes)
    sets = {k: class_counts([base.targets[i] for i in split[k]], n)
            for k in ("train", "val", "test")}
    x = range(n)
    w = 0.27
    plt.figure(figsize=(11, 5))
    for j, (name, color) in enumerate([("train", "#378ADD"), ("val", "#1D9E75"),
                                       ("test", "#BA7517")]):
        plt.bar([i + (j - 1) * w for i in x], sets[name], width=w,
                label=f"{name} ({sum(sets[name])})", color=color)
    plt.xticks(list(x), base.classes, rotation=30, ha="right")
    plt.ylabel("Number of images")
    plt.title("Stratified split per class (70 / 15 / 15)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "split_distribution.png", dpi=120)
    plt.close()
    return sets


def figure_augmentation(base, split, train_tf, stats):
    random.seed(SEED)
    idx = random.choice(split["train"])
    path, label = base.samples[idx]
    original = base.loader(path)

    fig, axes = plt.subplots(2, 4, figsize=(10, 5.4))
    axes = axes.ravel()
    axes[0].imshow(original)
    axes[0].set_title("Original", fontsize=10)
    for k in range(1, 8):
        axes[k].imshow(denormalize(train_tf(original), stats["mean"], stats["std"]))
        axes[k].set_title(f"Augmented {k}", fontsize=10)
    for ax in axes:
        ax.axis("off")
    fig.suptitle(f"Data augmentation example - class: {base.classes[label]}")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "augmentation_examples.png", dpi=120)
    plt.close()


def figure_sampler(classes, train_targets):
    """How many images of each class the model sees in ONE epoch."""
    n = len(classes)
    without = class_counts(train_targets, n)
    sampler = make_sampler(train_targets, n)
    drawn = [train_targets[i] for i in sampler]
    with_sampler = class_counts(drawn, n)

    x = range(n)
    w = 0.4
    plt.figure(figsize=(11, 5))
    plt.bar([i - w / 2 for i in x], without, width=w, label="Without sampler",
            color="#B4B2A9")
    plt.bar([i + w / 2 for i in x], with_sampler, width=w, label="With WeightedRandomSampler",
            color="#378ADD")
    plt.xticks(list(x), classes, rotation=30, ha="right")
    plt.ylabel("Images seen in one epoch")
    plt.title("Handling imbalanced classes")
    plt.legend()
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "sampler_balance.png", dpi=120)
    plt.close()
    return without, with_sampler


if __name__ == "__main__":
    print("Loading dataset ...")
    base = datasets.ImageFolder(DATA_DIR)
    split = make_or_load_split(base)
    print(f"Classes: {base.classes}")
    print(f"Split  : train {len(split['train'])}, val {len(split['val'])}, "
          f"test {len(split['test'])}")

    print("Computing mean / std on the train set (first run takes ~1 min) ...")
    stats = compute_mean_std(base, split["train"])
    print(f"Mean: {[round(v, 3) for v in stats['mean']]}")
    print(f"Std : {[round(v, 3) for v in stats['std']]}")

    train_tf, _ = build_transforms(stats["mean"], stats["std"])

    sets = figure_split(base, split)
    figure_augmentation(base, split, train_tf, stats)
    train_targets = [base.targets[i] for i in split["train"]]
    without, with_s = figure_sampler(base.classes, train_targets)

    print("\n=== One training epoch: images per class ===")
    print(f"{'Class':<25}{'without':>9}{'with sampler':>14}")
    for c, a, b in zip(base.classes, without, with_s):
        print(f"{c:<25}{a:>9}{b:>14}")

    # Final check: one batch from the real DataLoader
    train_loader, _, _, info = get_dataloaders(batch_size=64)
    x, y = next(iter(train_loader))
    print(f"\nOne batch -> images {tuple(x.shape)}, labels {tuple(y.shape)}")
    print(f"Pixel values after normalization: mean {x.mean():.2f}, std {x.std():.2f}")
    print(f"Class weights (alternative to sampler): "
          f"{[round(v, 2) for v in info['class_weights'].tolist()]}")
    print(f"\nSaved: {SPLIT_FILE.name}, {STATS_FILE.name} in {MODELS_DIR}")
    print(f"Figures: split_distribution.png, augmentation_examples.png, "
          f"sampler_balance.png in {REPORTS_DIR}")
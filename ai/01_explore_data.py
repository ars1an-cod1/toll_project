"""
Step 1 - Dataset exploration
Toll booth project: vehicle type classification

What this script does:
  1. Counts images per class (vehicle type)
  2. Checks image sizes (on a sample)
  3. Saves two figures into C:\\toll_project\\reports\\
       - class_distribution.png  (bar chart)
       - sample_grid.png         (example images per class)
"""

from pathlib import Path
import random

import matplotlib.pyplot as plt
from PIL import Image

DATA_DIR = Path(r"C:\toll_project\data")
OUT_DIR = Path(r"C:\toll_project\reports")
OUT_DIR.mkdir(parents=True, exist_ok=True)

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}
random.seed(42)


def list_images(folder: Path):
    return [p for p in folder.iterdir() if p.suffix.lower() in IMG_EXT]


# ---------- 1. Classes and counts ----------
classes = sorted(d.name for d in DATA_DIR.iterdir() if d.is_dir())
if not classes:
    raise SystemExit(f"No class folders found in {DATA_DIR}")

counts = {c: len(list_images(DATA_DIR / c)) for c in classes}
total = sum(counts.values())

print("\n=== Images per class ===")
for c in classes:
    share = counts[c] / total * 100
    print(f"{c:<25} {counts[c]:>5}  ({share:4.1f}%)")
print(f"{'TOTAL':<25} {total:>5}")

biggest, smallest = max(counts.values()), min(counts.values())
print(f"\nImbalance ratio (largest / smallest class): {biggest / smallest:.2f}")
if biggest / smallest > 1.5:
    print("-> Classes are imbalanced: we will handle this in data preparation.")
else:
    print("-> Classes are roughly balanced.")

# ---------- 2. Image sizes (sample of 50 per class) ----------
widths, heights = [], []
for c in classes:
    imgs = list_images(DATA_DIR / c)
    for p in random.sample(imgs, min(50, len(imgs))):
        with Image.open(p) as im:
            w, h = im.size
        widths.append(w)
        heights.append(h)

print("\n=== Image sizes (sample) ===")
print(f"Width : min {min(widths)}, max {max(widths)}, mean {sum(widths)/len(widths):.0f}")
print(f"Height: min {min(heights)}, max {max(heights)}, mean {sum(heights)/len(heights):.0f}")

# ---------- 3a. Bar chart ----------
plt.figure(figsize=(10, 5))
bars = plt.bar(classes, [counts[c] for c in classes], color="#378ADD")
for b, c in zip(bars, classes):
    plt.text(b.get_x() + b.get_width() / 2, b.get_height(), str(counts[c]),
             ha="center", va="bottom", fontsize=9)
plt.title("Images per vehicle class")
plt.ylabel("Number of images")
plt.xticks(rotation=30, ha="right")
plt.tight_layout()
plt.savefig(OUT_DIR / "class_distribution.png", dpi=120)
plt.close()

# ---------- 3b. Sample grid ----------
n_per_class = 5
fig, axes = plt.subplots(len(classes), n_per_class,
                         figsize=(n_per_class * 2.2, len(classes) * 2.0))
for row, c in enumerate(classes):
    imgs = random.sample(list_images(DATA_DIR / c), n_per_class)
    for col, p in enumerate(imgs):
        ax = axes[row, col]
        ax.imshow(Image.open(p).convert("RGB"))
        ax.axis("off")
        if col == 0:
            ax.set_title(c, fontsize=9, loc="left")
plt.tight_layout()
plt.savefig(OUT_DIR / "sample_grid.png", dpi=110)
plt.close()

print(f"\nFigures saved to: {OUT_DIR}")
"""
Step 3b - Finding the learning rate (LR range test)
Toll booth project

Idea: train for a short time while the learning rate grows exponentially
from very small (1e-7) to very large (1). Record the loss at each step.
  - LR too small  -> loss barely moves
  - LR good       -> loss drops fast
  - LR too large  -> loss explodes
We pick the LR where the loss falls the fastest.

Run:  python ai\\lr_finder.py
Output:
  reports\\lr_finder.png        (loss vs learning rate)
  models\\lr_finder.json        (suggested LR, used by the training script)
"""

import argparse
import json
import math

import matplotlib.pyplot as plt
import torch
import torch.nn as nn

from data_prep import MODELS_DIR, REPORTS_DIR, get_dataloaders
from model import TollNet


def lr_range_test(model, loader, device, start_lr=1e-7, end_lr=1.0,
                  num_iter=150, weight_decay=1e-4):
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=start_lr,
                                  weight_decay=weight_decay)
    gamma = (end_lr / start_lr) ** (1 / num_iter)   # multiply LR by this each step

    lrs, losses = [], []
    avg_loss, best_loss, beta = 0.0, float("inf"), 0.98
    lr = start_lr
    model.train()
    data_iter = iter(loader)

    for step in range(1, num_iter + 1):
        try:
            x, y = next(data_iter)
        except StopIteration:
            data_iter = iter(loader)
            x, y = next(data_iter)
        x, y = x.to(device), y.to(device)

        for g in optimizer.param_groups:
            g["lr"] = lr
        optimizer.zero_grad()
        loss = criterion(model(x), y)
        loss.backward()
        optimizer.step()

        # exponentially smoothed loss (raw loss is very noisy)
        avg_loss = beta * avg_loss + (1 - beta) * loss.item()
        smooth = avg_loss / (1 - beta ** step)
        lrs.append(lr)
        losses.append(smooth)

        if step > 10 and smooth > 4 * best_loss:      # loss exploded -> stop
            break
        best_loss = min(best_loss, smooth)
        lr *= gamma

        if step % 25 == 0:
            print(f"  step {step:>3}  lr {lr:.2e}  loss {smooth:.3f}")

    return lrs, losses


def suggest_lr(lrs, losses):
    """Steepest descent point and min-loss/10 point."""
    skip_start, skip_end = 10, 5
    l = losses[skip_start:-skip_end] or losses
    r = lrs[skip_start:-skip_end] or lrs
    log_r = [math.log10(v) for v in r]
    grads = [(l[i + 1] - l[i]) / (log_r[i + 1] - log_r[i]) for i in range(len(l) - 1)]
    steepest_lr = r[grads.index(min(grads))]
    min_loss_lr = r[l.index(min(l))] / 10
    return steepest_lr, min_loss_lr


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--iters", type=int, default=150)
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Device: {device}")

    train_loader, _, _, info = get_dataloaders(batch_size=64, balance="sampler")
    model = TollNet(n_classes=len(info["classes"])).to(device)

    print("Running LR range test ...")
    lrs, losses = lr_range_test(model, train_loader, device, num_iter=args.iters)
    steepest, min_div10 = suggest_lr(lrs, losses)

    # For OneCycleLR we use a "max LR". A safe choice: the smaller of the two.
    chosen = min(steepest, min_div10)
    if not 1e-4 <= chosen <= 1e-1:
        print(f"\n[!] Suggested LR {chosen:.1e} looks unusual (noisy curve). "
              f"Falling back to 1e-3 - check the plot.")
        chosen = 1e-3
    print(f"\nSteepest descent LR : {steepest:.2e}")
    print(f"Min-loss LR / 10    : {min_div10:.2e}")
    print(f"Chosen max LR       : {chosen:.2e}")

    plt.figure(figsize=(9, 5))
    plt.plot(lrs, losses, color="#378ADD")
    plt.xscale("log")
    plt.axvline(steepest, color="#1D9E75", ls="--", label=f"steepest {steepest:.1e}")
    plt.axvline(min_div10, color="#BA7517", ls="--", label=f"min loss / 10 {min_div10:.1e}")
    plt.scatter([chosen], [losses[lrs.index(min(lrs, key=lambda v: abs(v - chosen)))]],
                color="#E24B4A", zorder=5, label=f"chosen {chosen:.1e}")
    plt.xlabel("Learning rate (log scale)")
    plt.ylabel("Smoothed training loss")
    plt.title("LR range test")
    plt.legend()
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "lr_finder.png", dpi=120)
    plt.close()

    (MODELS_DIR / "lr_finder.json").write_text(json.dumps(
        {"steepest": steepest, "min_loss_div10": min_div10, "max_lr": chosen}, indent=2))
    print(f"\nSaved: {REPORTS_DIR / 'lr_finder.png'}")
    print(f"Saved: {MODELS_DIR / 'lr_finder.json'}")
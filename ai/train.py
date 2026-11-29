"""
Step 4 - Model training
Toll booth project

Assignment items covered here:
  - Train model ............... AdamW + OneCycleLR, mixed precision on GPU
  - Save model state .......... checkpoint every epoch with
        model.state_dict(), optimizer.state_dict(), scheduler state,
        losses (history), epoch number, config (classes, mean/std, ...)
  - Restore later ............. python ai\\train.py --resume
  - Best model ................ models\\best_model.pt (lowest validation loss)

Run:
  python ai\\train.py                 (new training, 25 epochs)
  python ai\\train.py --epochs 30
  python ai\\train.py --resume        (continue from last checkpoint)
"""

import argparse
import json
import time

import matplotlib.pyplot as plt
import torch
import torch.nn as nn

from data_prep import MODELS_DIR, REPORTS_DIR, get_dataloaders
from model import TollNet, count_parameters

LAST_CKPT = MODELS_DIR / "last_checkpoint.pt"
BEST_MODEL = MODELS_DIR / "best_model.pt"


def run_epoch(model, loader, criterion, device, optimizer=None, scheduler=None,
              scaler=None):
    """One pass over the data. Trains if an optimizer is given, else evaluates."""
    training = optimizer is not None
    model.train(training)
    use_amp = device == "cuda"
    total_loss, correct, n = 0.0, 0, 0

    with torch.set_grad_enabled(training):
        for x, y in loader:
            x = x.to(device, non_blocking=True)
            y = y.to(device, non_blocking=True)

            with torch.autocast(device_type=device, enabled=use_amp):
                logits = model(x)
                loss = criterion(logits, y)

            if training:
                optimizer.zero_grad(set_to_none=True)
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()                       # OneCycleLR steps every batch

            total_loss += loss.item() * y.size(0)
            correct += (logits.argmax(1) == y).sum().item()
            n += y.size(0)

    return total_loss / n, correct / n


def save_checkpoint(path, epoch, model, optimizer, scheduler, scaler, history,
                    best_val_loss, config):
    torch.save({
        "epoch": epoch,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scheduler_state_dict": scheduler.state_dict(),
        "scaler_state_dict": scaler.state_dict(),
        "history": history,
        "best_val_loss": best_val_loss,
        "config": config,
    }, path)


def plot_history(history):
    epochs = range(1, len(history["train_loss"]) + 1)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    ax1.plot(epochs, history["train_loss"], label="train", color="#378ADD")
    ax1.plot(epochs, history["val_loss"], label="validation", color="#BA7517")
    ax1.set_title("Loss")
    ax1.set_xlabel("Epoch")
    ax1.legend()
    ax2.plot(epochs, [a * 100 for a in history["train_acc"]], label="train", color="#378ADD")
    ax2.plot(epochs, [a * 100 for a in history["val_acc"]], label="validation", color="#BA7517")
    ax2.set_title("Accuracy (%)")
    ax2.set_xlabel("Epoch")
    ax2.legend()
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "training_curves.png", dpi=120)
    plt.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--balance", choices=["sampler", "weights", "none"], default="sampler")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"

    ckpt = None
    if args.resume:
        if not LAST_CKPT.exists():
            raise SystemExit(f"No checkpoint found at {LAST_CKPT}")
        ckpt = torch.load(LAST_CKPT, map_location=device, weights_only=False)
        # OneCycleLR plans the whole run, so keep the original settings
        args.epochs = ckpt["config"]["epochs"]
        args.batch = ckpt["config"]["batch_size"]
        args.balance = ckpt["config"]["balance"]

    train_loader, val_loader, _, info = get_dataloaders(
        batch_size=args.batch, balance=args.balance, num_workers=args.workers)

    lr_file = MODELS_DIR / "lr_finder.json"
    max_lr = json.loads(lr_file.read_text())["max_lr"] if lr_file.exists() else 3e-3

    model = TollNet(n_classes=len(info["classes"])).to(device)
    weight = info["class_weights"].to(device) if args.balance == "weights" else None
    criterion = nn.CrossEntropyLoss(weight=weight, label_smoothing=0.05)
    optimizer = torch.optim.AdamW(model.parameters(), lr=max_lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, max_lr=max_lr, epochs=args.epochs,
        steps_per_epoch=len(train_loader), pct_start=0.3)
    scaler = torch.amp.GradScaler("cuda", enabled=(device == "cuda"))

    config = {
        "classes": info["classes"], "mean": info["mean"], "std": info["std"],
        "img_size": info["img_size"], "max_lr": max_lr, "epochs": args.epochs,
        "batch_size": args.batch, "balance": args.balance,
    }
    history = {"train_loss": [], "val_loss": [], "train_acc": [], "val_acc": [], "lr": []}
    best_val_loss = float("inf")
    start_epoch = 1

    if ckpt is not None:
        max_lr = ckpt["config"]["max_lr"]
        config["max_lr"] = max_lr
        model.load_state_dict(ckpt["model_state_dict"])
        optimizer.load_state_dict(ckpt["optimizer_state_dict"])
        scheduler.load_state_dict(ckpt["scheduler_state_dict"])
        scaler.load_state_dict(ckpt["scaler_state_dict"])
        history = ckpt["history"]
        best_val_loss = ckpt["best_val_loss"]
        start_epoch = ckpt["epoch"] + 1
        print(f"Resumed from epoch {ckpt['epoch']}")

    print(f"Device: {device} | parameters: {count_parameters(model):,} | "
          f"max LR: {max_lr:.1e} | balance: {args.balance}")
    print(f"Train {info['sizes']['train']} | Val {info['sizes']['val']} images\n")
    print(f"{'epoch':>5} {'train loss':>11} {'val loss':>9} {'train acc':>10} "
          f"{'val acc':>8} {'lr':>9} {'time':>6}")

    for epoch in range(start_epoch, args.epochs + 1):
        t0 = time.time()
        tr_loss, tr_acc = run_epoch(model, train_loader, criterion, device,
                                    optimizer, scheduler, scaler)
        va_loss, va_acc = run_epoch(model, val_loader, criterion, device)
        lr_now = optimizer.param_groups[0]["lr"]

        history["train_loss"].append(tr_loss)
        history["val_loss"].append(va_loss)
        history["train_acc"].append(tr_acc)
        history["val_acc"].append(va_acc)
        history["lr"].append(lr_now)

        marker = ""
        if va_loss < best_val_loss:
            best_val_loss = va_loss
            save_checkpoint(BEST_MODEL, epoch, model, optimizer, scheduler, scaler,
                            history, best_val_loss, config)
            marker = "  * best"
        save_checkpoint(LAST_CKPT, epoch, model, optimizer, scheduler, scaler,
                        history, best_val_loss, config)

        print(f"{epoch:>5} {tr_loss:>11.4f} {va_loss:>9.4f} {tr_acc*100:>9.1f}% "
              f"{va_acc*100:>7.1f}% {lr_now:>9.1e} {time.time()-t0:>5.0f}s{marker}")

    plot_history(history)
    (MODELS_DIR / "history.json").write_text(json.dumps(history, indent=2))
    print(f"\nBest validation loss: {best_val_loss:.4f}")
    print(f"Saved: {BEST_MODEL.name}, {LAST_CKPT.name}, history.json in {MODELS_DIR}")
    print(f"Saved: training_curves.png in {REPORTS_DIR}")


if __name__ == "__main__":      # required on Windows when num_workers > 0
    main()
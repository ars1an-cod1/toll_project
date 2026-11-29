"""
Step 6a - Trained model integration: the predictor
Toll booth project

The rest of the software talks to the AI only through this class:
    predictor = TollPredictor()
    result = predictor.predict(image)      # PIL image or file path
    result.class_name, result.confidence, result.fee, result.lane, ...

Decisions built on top of the raw model output:
  - Confidence threshold: if the top probability < 0.60 -> manual check by operator
  - Heavy-vehicle threshold: P(Truck) + P(Big Truck) >= 0.50 -> heavy lane
    (0.50 was chosen from threshold_heavy_vehicle.png: recall 1.000, precision 0.996)
"""

import time
from dataclasses import dataclass, field
from pathlib import Path

import torch
import torch.nn.functional as F
from PIL import Image
from torchvision import transforms

from data_prep import MODELS_DIR
from model import TollNet
from toll_config import CATEGORY, CATEGORY_NAME, FEE_EUR, HEAVY_CATEGORIES, SHORT_NAME


@dataclass
class Prediction:
    class_name: str
    short_name: str
    confidence: float
    top3: list = field(default_factory=list)       # [(class_name, probability), ...]
    category: int = 0
    category_name: str = ""
    fee: float = 0.0
    lane: str = "NORMAL"                            # "NORMAL" or "HEAVY"
    heavy_probability: float = 0.0
    needs_manual_check: bool = False
    inference_ms: float = 0.0

    def summary(self):
        flag = "  [MANUAL CHECK]" if self.needs_manual_check else ""
        return (f"{self.short_name:<9} {self.confidence*100:5.1f}% | {self.category_name:<24} "
                f"| {self.fee:5.2f} EUR | lane {self.lane}{flag}")


class TollPredictor:
    def __init__(self, model_path=None, device=None,
                 confidence_threshold=0.60, heavy_threshold=0.50):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        model_path = Path(model_path or MODELS_DIR / "best_model.pt")
        ckpt = torch.load(model_path, map_location=self.device, weights_only=False)
        cfg = ckpt["config"]

        self.classes = cfg["classes"]
        self.model = TollNet(n_classes=len(self.classes)).to(self.device)
        self.model.load_state_dict(ckpt["model_state_dict"])
        self.model.eval()

        self.transform = transforms.Compose([
            transforms.Resize((cfg["img_size"], cfg["img_size"])),
            transforms.ToTensor(),
            transforms.Normalize(cfg["mean"], cfg["std"]),
        ])
        self.confidence_threshold = confidence_threshold
        self.heavy_threshold = heavy_threshold
        self.heavy_idx = [i for i, c in enumerate(self.classes)
                          if CATEGORY[c] in HEAVY_CATEGORIES]

    @torch.no_grad()
    def predict(self, image) -> Prediction:
        if not isinstance(image, Image.Image):
            image = Image.open(image)
        image = image.convert("RGB")

        t0 = time.perf_counter()
        x = self.transform(image).unsqueeze(0).to(self.device)        # send data to the model
        probs = F.softmax(self.model(x), dim=1)[0].cpu()               # receive prediction
        inference_ms = (time.perf_counter() - t0) * 1000

        top_p, top_i = probs.topk(3)
        best = self.classes[top_i[0]]
        heavy_p = float(probs[self.heavy_idx].sum())
        category = CATEGORY[best]

        return Prediction(
            class_name=best,
            short_name=SHORT_NAME.get(best, best),
            confidence=float(top_p[0]),
            top3=[(self.classes[i], float(p)) for p, i in zip(top_p, top_i)],
            category=category,
            category_name=CATEGORY_NAME[category],
            fee=FEE_EUR[category],
            lane="HEAVY" if heavy_p >= self.heavy_threshold else "NORMAL",
            heavy_probability=heavy_p,
            needs_manual_check=float(top_p[0]) < self.confidence_threshold,
            inference_ms=inference_ms,
        )


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python ai\\toll_predictor.py <image path>")
    p = TollPredictor()
    r = p.predict(sys.argv[1])
    print(r.summary())
    print("Top 3:", ", ".join(f"{SHORT_NAME[c]} {v*100:.1f}%" for c, v in r.top3))
    print(f"Inference time: {r.inference_ms:.1f} ms on {p.device}")
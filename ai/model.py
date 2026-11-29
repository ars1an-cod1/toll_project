"""
Step 3 - Model configuration
Toll booth project: TollNet, a custom CNN for 7 vehicle classes

Assignment items covered here:
  - Featurizer blocks ...... stem + residual + inception + dense blocks
  - Classification blocks .. global average pooling + dropout + linear
  - Batch normalization .... after every convolution
  - Residual blocks ........ ResidualBlock (x + F(x))
  - Inception modules ...... InceptionModule (1x1, 3x3, 5x5, pool in parallel)
  - Dense block ............ DenseBlock (each layer sees all previous outputs)
  - DropOut ................ in the classifier

Run directly to print a summary:  python ai\\model.py
"""

import os
from pathlib import Path

import torch
import torch.nn as nn


# ---------------- Building blocks ----------------
def conv_bn_relu(in_ch, out_ch, k=3, stride=1):
    return nn.Sequential(
        nn.Conv2d(in_ch, out_ch, k, stride=stride, padding=k // 2, bias=False),
        nn.BatchNorm2d(out_ch),
        nn.ReLU(inplace=True),
    )


class ResidualBlock(nn.Module):
    """out = ReLU( F(x) + shortcut(x) )  - the shortcut keeps gradients flowing."""

    def __init__(self, in_ch, out_ch, stride=2):
        super().__init__()
        self.body = nn.Sequential(
            nn.Conv2d(in_ch, out_ch, 3, stride=stride, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_ch, out_ch, 3, stride=1, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
        )
        if stride != 1 or in_ch != out_ch:
            self.shortcut = nn.Sequential(
                nn.Conv2d(in_ch, out_ch, 1, stride=stride, bias=False),
                nn.BatchNorm2d(out_ch),
            )
        else:
            self.shortcut = nn.Identity()
        self.relu = nn.ReLU(inplace=True)

    def forward(self, x):
        return self.relu(self.body(x) + self.shortcut(x))


class InceptionModule(nn.Module):
    """Looks at the image with several filter sizes at once, then concatenates."""

    def __init__(self, in_ch):
        super().__init__()
        self.b1 = conv_bn_relu(in_ch, 32, k=1)
        self.b3 = nn.Sequential(conv_bn_relu(in_ch, 24, k=1), conv_bn_relu(24, 64, k=3))
        self.b5 = nn.Sequential(conv_bn_relu(in_ch, 16, k=1), conv_bn_relu(16, 32, k=5))
        self.bp = nn.Sequential(nn.MaxPool2d(3, stride=1, padding=1),
                                conv_bn_relu(in_ch, 32, k=1))
        self.out_channels = 32 + 64 + 32 + 32

    def forward(self, x):
        return torch.cat([self.b1(x), self.b3(x), self.b5(x), self.bp(x)], dim=1)


class DenseLayer(nn.Module):
    def __init__(self, in_ch, growth):
        super().__init__()
        self.layer = nn.Sequential(
            nn.BatchNorm2d(in_ch),
            nn.ReLU(inplace=True),
            nn.Conv2d(in_ch, growth, 3, padding=1, bias=False),
        )

    def forward(self, x):
        return torch.cat([x, self.layer(x)], dim=1)


class DenseBlock(nn.Module):
    """Every layer receives the outputs of all previous layers (feature reuse)."""

    def __init__(self, in_ch, growth=32, n_layers=4):
        super().__init__()
        layers, ch = [], in_ch
        for _ in range(n_layers):
            layers.append(DenseLayer(ch, growth))
            ch += growth
        self.block = nn.Sequential(*layers)
        self.out_channels = ch

    def forward(self, x):
        return self.block(x)


# ---------------- Full network ----------------
class TollNet(nn.Module):
    def __init__(self, n_classes=7, dropout=0.3):
        super().__init__()
        inception = InceptionModule(128)
        dense = DenseBlock(inception.out_channels, growth=32, n_layers=4)

        self.featurizer = nn.Sequential(
            conv_bn_relu(3, 32, k=3, stride=2),        # stem      -> 32 x 64 x 64
            ResidualBlock(32, 64, stride=2),           # residual  -> 64 x 32 x 32
            ResidualBlock(64, 128, stride=2),          # residual  -> 128 x 16 x 16
            inception,                                 # inception -> 160 x 16 x 16
            nn.MaxPool2d(2),                           #           -> 160 x 8 x 8
            dense,                                     # dense     -> 288 x 8 x 8
            nn.BatchNorm2d(dense.out_channels),
            nn.ReLU(inplace=True),
            nn.Conv2d(dense.out_channels, 256, 1, bias=False),  # transition -> 256 x 8 x 8
            nn.BatchNorm2d(256),
            nn.ReLU(inplace=True),
        )
        self.classifier = nn.Sequential(
            nn.AdaptiveAvgPool2d(1),                   # 256 x 1 x 1
            nn.Flatten(),                              # 256
            nn.Dropout(dropout),
            nn.Linear(256, n_classes),                 # 7 scores (logits)
        )
        self._init_weights()

    def _init_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Conv2d):
                nn.init.kaiming_normal_(m.weight, mode="fan_out", nonlinearity="relu")
            elif isinstance(m, nn.BatchNorm2d):
                nn.init.ones_(m.weight)
                nn.init.zeros_(m.bias)
            elif isinstance(m, nn.Linear):
                nn.init.normal_(m.weight, 0, 0.01)
                nn.init.zeros_(m.bias)

    def forward(self, x):
        return self.classifier(self.featurizer(x))


def count_parameters(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


if __name__ == "__main__":
    project = Path(os.environ.get("TOLL_PROJECT", r"C:\toll_project"))
    reports = project / "reports"
    reports.mkdir(parents=True, exist_ok=True)

    model = TollNet()
    x = torch.randn(2, 3, 128, 128)

    lines = ["Layer-by-layer output shapes (batch of 2 images):"]
    out = x
    names = ["stem", "residual 1", "residual 2", "inception", "max pool", "dense block",
             "bn", "relu", "transition conv", "bn", "relu"]
    for name, layer in zip(names, model.featurizer):
        out = layer(out)
        lines.append(f"  {name:<16} -> {tuple(out.shape)}")
    out = model.classifier(out)
    lines.append(f"  {'classifier':<16} -> {tuple(out.shape)}")
    lines.append(f"\nTrainable parameters: {count_parameters(model):,}")

    text = "\n".join(lines)
    print(text)
    (reports / "model_summary.txt").write_text(text + "\n\n" + str(model))
    print(f"\nFull architecture saved to {reports / 'model_summary.txt'}")
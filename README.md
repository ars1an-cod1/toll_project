# AI Toll Booth - Basics of Computer Control (Individual project, variant 2)

A highway toll booth that recognises the vehicle type with a CNN, charges the
right fee, opens the barrier and shows everything in a PyQt6 SCADA.

```
camera -> TollNet CNN (7 vehicle classes) -> toll category + fee + lane
       -> toll controller (software PLC state machine) -> barrier, light, display
       -> SCADA windows
```

## Results (test set, 2,347 images never seen in training)

| Metric | Value |
|---|---|
| Vehicle class accuracy | 91.56 % |
| Macro F1 / macro AUC | 0.932 / 0.992 |
| Toll category accuracy | 94.55 % |
| Heavy vehicles missed (threshold 0.5) | 0 |
| Revenue under-charged | 54 EUR of 8,243 EUR |

## Folder structure

```
ai/
  01_explore_data.py   dataset exploration (class counts, image sizes)
  data_prep.py         split 70/15/15, resize, augmentation, normalisation, sampler
  model.py             TollNet: residual + inception + dense blocks, BN, dropout
  lr_finder.py         learning-rate range test
  train.py             training with AdamW + OneCycleLR, checkpoints, --resume
  evaluate.py          confusion matrix, ROC/AUC, threshold, feature maps, revenue
  toll_config.py       vehicle class -> toll category -> fee -> lane
  toll_predictor.py    loads the model, returns class / confidence / fee / lane
  toll_controller.py   software PLC (state machine, inputs, outputs, statistics)
  integration_demo.py  terminal demo: test images driven through the booth
scada/
  scada_app.py         start the SCADA
  engine.py            100 ms PLC scan, vehicle simulation, alarms
  widgets.py           LED, KPI card, animated toll lane
  pages.py             the 7 SCADA windows
models/                splits, statistics, metrics (model weights *.pt not in git)
reports/               all figures for the presentation
```

## How to run (Windows, from the project folder)

```
python ai\01_explore_data.py
python ai\data_prep.py
python ai\lr_finder.py
python ai\train.py              (python ai\train.py --resume to continue)
python ai\evaluate.py
python ai\integration_demo.py --n 15
python scada\scada_app.py
```

The dataset (Kaggle "Vehicle Images Dataset") goes into `data\` with one folder
per class. It is not stored in git.

## SCADA windows

1. Main window - mode AUTO / MANUAL, start / stop, E-STOP, KPIs, last vehicle
2. Process 1: Toll lane - animated barrier (motion element), loops, light, booth display
3. Process 2: AI camera - camera image, top-3 probabilities, operator check
4. Statistics - vehicles per class, revenue per category, confidence, inference time
5. PLC simulation - inputs I0.x / outputs Q0.x with LEDs, state machine, force inputs
6. Alarms & event log (additional) - alarm list with acknowledge, CSV export
7. AI model report (additional) - test metrics, per-class table, confusion matrix

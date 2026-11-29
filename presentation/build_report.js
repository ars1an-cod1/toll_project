const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType,
  ShadingType, HeadingLevel, AlignmentType, LevelFormat, PageBreak, Footer, PageNumber,
  TableOfContents, BorderStyle,
} = require("docx");
const sizes = require("./sizes.json");

const R = "/tmp/assets/rgb/";
const A = "/tmp/assets/";
const OUT = "/home/claude/toll_project/presentation/AI_Toll_Booth_Project_Description.docx";
const CONTENT_W = 9026; // A4 width 11906 - 2 x 1440 margins (DXA)

let fig = 0;
const p = (text, opts = {}) => new Paragraph({ spacing: { after: 120 }, ...opts,
  children: Array.isArray(text) ? text : [new TextRun(text)] });
const r = (text, o = {}) => new TextRun({ text, ...o });
const bold = (text) => new TextRun({ text, bold: true });
const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [r(t)] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [r(t)] });
const bullet = (runs) => new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 60 },
  children: Array.isArray(runs) ? runs : [r(runs)] });

function image(file, widthIn, caption) {
  const [w, h] = sizes[file];
  const wpx = widthIn * 96;
  fig += 1;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file),
        transformation: { width: wpx, height: wpx * h / w },
        altText: { title: caption, description: caption, name: `Figure ${fig}` } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
      children: [r(`Figure ${fig}. ${caption}`, { italics: true, size: 18, color: "4B5563" })] }),
  ];
}

function table(header, rows, widths) {
  const total = widths.reduce((a, b) => a + b, 0);
  const cell = (text, i, head, shade) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA },
    shading: { type: ShadingType.CLEAR, color: "auto", fill: head ? "1F2328" : (shade ? "F1F3F5" : "FFFFFF") },
    margins: { top: 50, bottom: 50, left: 90, right: 90 },
    children: [new Paragraph({ children: [r(String(text), { bold: head, color: head ? "FFFFFF" : "1F2328", size: 20 })] })],
  });
  const border = { style: BorderStyle.SINGLE, size: 2, color: "D0D5DB" };
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths,
    borders: { top: border, bottom: border, left: border, right: border, insideHorizontal: border, insideVertical: border },
    rows: [new TableRow({ tableHeader: true, children: header.map((t, i) => cell(t, i, true)) }),
      ...rows.map((row, k) => new TableRow({ children: row.map((t, i) => cell(t, i, false, k % 2 === 0)) }))],
  });
}
const gap = () => new Paragraph({ spacing: { after: 120 }, children: [] });

const body = [
  // ---------- title block ----------
  new Paragraph({ heading: HeadingLevel.TITLE, children: [r("AI Toll Booth")] }),
  p([r("Individual project (second variant) - Python production project with AI and SCADA", { size: 26, color: "4B5563" })]),
  p([bold("Student: "), r("Mehmet Arslan Vatan")]),
  p([bold("Course: "), r("Basics of Computer Control (Datorvadības pamati), Riga Technical University")]),
  p([bold("Date: "), r("December 2026")]),
  p([bold("Deliverables: "), r("this document, presentation (AI_Toll_Booth_Presentation.pptx), demo video, program (project folder: ai\\, scada\\, models\\, reports\\).")]),
  new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }),
  new Paragraph({ children: [new PageBreak()] }),

  // ---------- 1 ----------
  h1("1. Project description"),
  p("The project is an automatic highway toll booth. A camera takes a picture of the vehicle that stops at the barrier. A convolutional neural network (TollNet) recognises the vehicle type, the toll category and fee are derived from it, and a software PLC controls the barrier, the traffic light and the booth display. A PyQt6 SCADA application visualises and controls the whole process."),
  ...image(A + "lane_crop.png", 5.6, "Toll lane in the SCADA (real run): camera pole, truck on the entry loop, barrier, booth display with traffic light, exit loop."),

  h2("1a. Input signals"),
  table(["Address", "Signal", "Type", "Source", "Meaning"], [
    ["I0.0", "Entry induction loop", "BOOL", "road sensor", "vehicle at the stop line"],
    ["I0.1", "Payment confirmed", "BOOL (pulse)", "card terminal", "fee has been paid"],
    ["I0.2", "Exit induction loop", "BOOL", "road sensor", "vehicle under / after the barrier"],
    ["I0.3", "Emergency stop", "BOOL", "push button", "stop all motion"],
    ["IW2", "Camera image", "RGB image 128×128", "camera", "input of the AI model"],
    ["HMI", "Operator class", "STRING", "SCADA", "manual correction when the AI is unsure"],
  ], [900, 2000, 1700, 1500, 2926]),
  p("The controller reacts to signal edges: the rising edge of the entry loop starts the classification, the rising edge of the payment pulse opens the barrier and the falling edge of the exit loop (vehicle has left) closes it.", { spacing: { before: 120, after: 120 } }),

  h2("1b. Output signals"),
  table(["Address", "Signal", "Type", "Values"], [
    ["Q0.0", "Barrier motor UP", "BOOL", "on while opening"],
    ["Q0.1", "Barrier motor DOWN", "BOOL", "on while closing"],
    ["Q0.2", "Traffic light RED", "BOOL", "default state, stop"],
    ["Q0.3", "Traffic light GREEN", "BOOL", "barrier fully open, vehicle may pass"],
    ["Q0.4", "Heavy-lane signal", "BOOL", "Truck / Big Truck detected"],
    ["Q0.5", "Alarm horn", "BOOL", "emergency stop active"],
    ["QW4", "Barrier position", "REAL, degrees", "0 = closed … 90 = open"],
    ["HMI", "Booth display", "STRING", "vehicle type · toll category · fee"],
  ], [900, 2400, 1700, 4026]),

  h2("1c. Motion elements"),
  bullet([bold("Barrier arm: "), r("turns from 0° (closed) to 90° (open) at 60°/s, i.e. 1.5 s for a full movement. The position is updated in every scan: angle += 60°/s × 0.1 s while a motor output is on.")]),
  bullet([bold("Limit switches: "), r("the motor stops at 90° and at 0°; the state machine only changes state there.")]),
  bullet([bold("Safety reopen: "), r("if the exit loop becomes active while the barrier is closing, the barrier opens again.")]),
  bullet([bold("Emergency stop: "), r("motor STOP immediately, traffic light red, alarm on; after release the barrier closes.")]),
  bullet([bold("Vehicle: "), r("simulated in the SCADA - drives to the stop line, waits, and drives through after the barrier is open.")]),

  h2("1d. Task"),
  p("Recognise every vehicle, charge the fee of its toll category, send heavy vehicles to the heavy lane and let the vehicle pass safely. The controller is a state machine executed every 100 ms like a PLC scan cycle:"),
  table(["State", "Outputs", "Transition"], [
    ["IDLE", "light red, barrier closed", "entry loop ↑ → CLASSIFYING"],
    ["CLASSIFYING", "camera image → AI model", "confidence ≥ 60% → AWAITING PAYMENT, else MANUAL CHECK"],
    ["MANUAL CHECK", "display: operator check", "operator confirms the class → AWAITING PAYMENT"],
    ["AWAITING PAYMENT", "display: type, category, fee; lane signal", "payment ↑ → BARRIER OPENING"],
    ["BARRIER OPENING", "motor UP", "angle = 90° → VEHICLE PASSING"],
    ["VEHICLE PASSING", "light green", "exit loop ↓ → BARRIER CLOSING"],
    ["BARRIER CLOSING", "motor DOWN, light red", "angle = 0° → IDLE (exit loop active → reopen)"],
    ["EMERGENCY STOP", "motor STOP, alarm", "from any state; release → closing / IDLE"],
  ], [2100, 3100, 3826]),

  h2("1e. Construction"),
  p("One toll lane with: a camera on a pole above the stop line, an entry induction loop at the stop line, a barrier with an electric motor, a booth with a display and a traffic light, and an exit induction loop after the barrier (Figure 1). The software runs on one PC: AI model (PyTorch, GPU), software PLC and SCADA (PyQt6). With the OPC UA option the PLC logic moves to a SIMATIC S7-1500."),

  h2("1f. Business rules"),
  table(["AI class", "Toll category", "Fee", "Lane"], [
    ["City Car, Sedan", "Cat 1 - Car", "2 EUR", "normal"],
    ["Sport Utility Vehicle, Multi Purpose Vehicle", "Cat 2 - Large car", "3 EUR", "normal"],
    ["Van", "Cat 3 - Light commercial", "5 EUR", "normal"],
    ["Truck", "Cat 4 - Truck", "8 EUR", "heavy"],
    ["Big Truck", "Cat 5 - Heavy truck", "12 EUR", "heavy"],
  ], [3700, 2700, 1200, 1426]),
  p("Two thresholds turn the model output into decisions: a confidence threshold of 60% (below it the operator confirms the class) and a heavy-vehicle threshold of 50% on P(Truck) + P(Big Truck). The rules are kept in one file (toll_config.py) used by the evaluation, the PLC logic and the SCADA.", { spacing: { before: 120, after: 120 } }),
  new Paragraph({ children: [new PageBreak()] }),

  // ---------- 2 ----------
  h1("2. Artificial intelligence"),
  h2("2.1 Dataset"),
  p("Kaggle “Vehicle Images Dataset” (lyensoetanto): 15,645 images from highway cameras in 7 classes, well above the required 1,000 objects. The classes are imbalanced (ratio 8.1 between the largest and the smallest class). Image sizes are small: about 108 × 99 px on average (minimum 45 px)."),
  table(["Class", "Images", "Share"], [
    ["City Car", "4,657", "29.8%"], ["Multi Purpose Vehicle", "2,649", "16.9%"], ["Sedan", "2,619", "16.7%"],
    ["Van", "2,167", "13.9%"], ["Sport Utility Vehicle", "1,826", "11.7%"], ["Truck", "1,150", "7.4%"],
    ["Big Truck", "577", "3.7%"], ["Total", "15,645", "100%"],
  ], [4500, 2263, 2263]),
  ...image(R + "sample_grid.png", 3.6, "Five example images of each class."),

  h2("2.2 Data preparation"),
  bullet([bold("Index splitter: "), r("stratified split 70 / 15 / 15 → 10,951 train, 2,347 validation, 2,347 test images (saved in models/splits.json, identical in every run).")]),
  bullet([bold("Image resizer: "), r("all images to 128 × 128 px.")]),
  bullet([bold("Data augmentation (train only): "), r("RandomResizedCrop (scale 0.8-1.0), horizontal flip, rotation ±10°, colour jitter (brightness, contrast, saturation 0.3).")]),
  bullet([bold("Tensor transforms: "), r("PIL image → 3 × 128 × 128 float tensor.")]),
  bullet([bold("Standardization / normalizer: "), r("per-channel mean ≈ 0.52 and std ≈ 0.19, computed on the training set only to avoid data leakage.")]),
  bullet([bold("Imbalanced classes: "), r("WeightedRandomSampler - each image is drawn with probability 1 / (size of its class). Class weights for the loss are implemented as an alternative.")]),
  ...image(R + "augmentation_examples.png", 5.6, "One training image and seven augmented versions."),
  ...image(R + "sampler_balance.png", 5.6, "Images per class seen in one epoch without and with the weighted sampler (Big Truck ≈400 → ≈1,550)."),

  h2("2.3 Model configuration"),
  p("TollNet is a custom CNN that contains every block type from the assignment list (647,031 trainable parameters):"),
  table(["Block", "Layers", "Output shape"], [
    ["Stem", "Conv 3×3 stride 2 + BatchNorm + ReLU", "32 × 64 × 64"],
    ["Residual block 1", "2 × (Conv + BN), shortcut 1×1 conv", "64 × 32 × 32"],
    ["Residual block 2", "2 × (Conv + BN), shortcut 1×1 conv", "128 × 16 × 16"],
    ["Inception module", "parallel 1×1, 3×3, 5×5 and pool branches", "160 × 16 × 16"],
    ["Max pool", "2 × 2", "160 × 8 × 8"],
    ["Dense block", "4 layers (BN-ReLU-Conv), growth 32", "288 × 8 × 8"],
    ["Transition", "BN + ReLU + Conv 1×1", "256 × 8 × 8"],
    ["Classifier", "global average pooling, Dropout 0.3, Linear", "7"],
  ], [2300, 4300, 2426]),
  gap(),
  table(["Setting", "Choice"], [
    ["Loss function", "CrossEntropyLoss with label smoothing 0.05"],
    ["Optimizer", "AdamW (adaptive learning rate per weight)"],
    ["Regularizing", "weight decay 1e-4, dropout 0.3, batch normalization, data augmentation"],
    ["Finding LR", "LR range test 1e-7 → 1 (150 steps) → max LR 4.2e-3 (steepest descent)"],
    ["Learning rate scheduler", "OneCycleLR (warm-up to max LR in 30% of steps, then annealing)"],
    ["Batch size", "64"],
    ["Weight initialization", "Kaiming normal for convolutions"],
  ], [2800, 6226]),
  ...image(R + "lr_finder.png", 5.2, "LR range test: the loss falls fastest around 4.2 × 10⁻³."),

  h2("2.4 Model training"),
  p("25 epochs on an NVIDIA GPU with mixed precision, about 43 s per epoch. After every epoch a checkpoint is saved with model.state_dict(), optimizer.state_dict(), scheduler and scaler state, the loss / accuracy history, the epoch number and the configuration (classes, mean/std, image size, max LR). The model with the lowest validation loss is stored separately (best_model.pt); “python ai\\train.py --resume” continues an interrupted run."),
  ...image(R + "training_curves.png", 6.2, "Training and validation loss and accuracy."),
  p("Result: 95.6% train and 91.8% validation accuracy. Both curves fall together (small gap, little overfitting). The spike at epoch 8 is the peak of the OneCycle learning rate; the model recovered while the learning rate decreased."),

  h2("2.5 Model evaluation"),
  p("Evaluated once on the 2,347 test images that were never used in training or model selection."),
  table(["Metric", "Value"], [
    ["Test accuracy", "91.56%"], ["Test loss (cross-entropy)", "0.263"], ["Macro F1", "0.932"],
    ["Macro AUC (one-vs-rest ROC)", "0.992"], ["Toll-category accuracy", "94.55%"],
  ], [5000, 4026]),
  gap(),
  table(["Class", "Precision", "Recall (TPR)", "FPR", "F1", "AUC", "Support"], [
    ["Big Truck", "0.966", "0.977", "0.001", "0.971", "0.994", "87"],
    ["City Car", "0.892", "0.890", "0.045", "0.891", "0.981", "698"],
    ["MPV", "0.837", "0.867", "0.034", "0.852", "0.982", "398"],
    ["Sedan", "0.951", "0.883", "0.009", "0.916", "0.994", "393"],
    ["SUV", "0.915", "0.949", "0.012", "0.932", "0.996", "274"],
    ["Truck", "0.983", "0.983", "0.001", "0.983", "1.000", "172"],
    ["Van", "0.976", "0.991", "0.004", "0.983", "1.000", "325"],
  ], [1600, 1200, 1300, 1000, 1000, 1000, 1926]),
  p("TP, FP, FN and TN of every class are saved in reports/evaluation/metrics_per_class.csv (Recall = TPR = TP / (TP + FN), FPR = FP / (FP + TN)).", { spacing: { before: 120, after: 120 } }),
  ...image(R + "evaluation/confusion_matrix.png", 4.4, "Normalised confusion matrix of the test set."),
  p("Almost all errors are between City Car, MPV and Sedan, which look similar from the camera. City Car and Sedan are in the same toll category, so the toll-category accuracy (94.55%) is higher than the class accuracy. Heavy vehicles are confused only with each other (5 Truck ↔ Big Truck swaps) and both go to the heavy lane."),
  ...image(R + "evaluation/roc_curves.png", 4.0, "One-vs-rest ROC curves with AUC for each class."),
  p([bold("Classification threshold. "), r("For the heavy-lane decision the threshold on P(Truck) + P(Big Truck) was swept from 0.05 to 0.95. Between 0.3 and 0.6 the recall is 1.000 (no heavy vehicle missed) with precision 0.996; 0.5 was chosen. Missing a truck costs more than sending a car to the heavy lane.")]),
  ...image(R + "evaluation/threshold_heavy_vehicle.png", 4.8, "Precision and recall of the heavy-vehicle decision versus the threshold."),
  p([bold("Revenue impact on the test set: "), r("correct revenue 8,243 EUR, charged 8,292 EUR; under-charged 54 EUR (0.65%), over-charged 103 EUR.")]),
  p([bold("Visualizing filters, feature maps and classifier layers. "), r("The first-layer filters learn colour and edge detectors. The feature maps of a big truck show edges (grille, windscreen) in the stem, parts (headlights, cabin) in the residual blocks and an abstract location map in the dense block. The classifier weights and a PCA projection of the 256 features are saved in reports/evaluation/classifier_layer.png.")]),
  ...image(R + "evaluation/feature_maps.png", 6.0, "Most active feature maps of one test image (Big Truck) at five stages of the network."),

  h2("2.6 Trained model integration"),
  p("The trained model is integrated into the toll-booth software through one class:"),
  bullet([bold("TollPredictor (toll_predictor.py): "), r("loads best_model.pt, resizes and normalises the camera image (send data to the model), returns class, confidence, top-3, toll category, fee, lane and inference time (receive the prediction).")]),
  bullet([bold("TollController (toll_controller.py): "), r("the software PLC uses the prediction to take actions: shows the fee, sets the lane signal, waits for payment, opens and closes the barrier; low confidence leads to MANUAL CHECK.")]),
  bullet([bold("integration_demo.py: "), r("drives random test images through the whole booth. Example run: 13 of 15 vehicles classified correctly, average confidence 89.5%, about 19 ms per decision on the GPU.")]),
  new Paragraph({ children: [new PageBreak()] }),

  // ---------- 3 ----------
  h1("3. SCADA visualization"),
  p("PyQt6 application (scada\\scada_app.py). A QTimer runs the controller every 100 ms (PLC scan). In AUTO mode vehicles from the test set arrive, pay and leave by themselves; in MANUAL mode the operator presses “New vehicle” and “Pay”."),
  table(["Window", "Content", "Points"], [
    ["1 Main window", "mode AUTO / MANUAL, start, stop, E-STOP, KPIs (state, vehicles, revenue, live AI accuracy, alarms), animated lane, last vehicle", "15"],
    ["2 Process: toll lane", "animated barrier (motion element), induction loops, camera, traffic light, booth display, lane signal", "35 (with 3)"],
    ["3 Process: AI camera", "camera image, top-3 probabilities, heavy-vehicle probability, decision, operator check", ""],
    ["4 Statistics", "vehicles per class, revenue per category, confidence histogram, inference time; KPI cards", "20"],
    ["5 PLC simulation", "inputs I0.x and outputs Q0.x with LEDs, active state, scan time, force buttons", "20"],
    ["6 Alarms & event log", "alarm list with severity and acknowledge, event log, CSV export", "additional"],
    ["7 AI model report", "test metrics, per-class table, confusion matrix, training curves", "additional"],
  ], [2300, 5426, 1300]),
  ...image(R + "scada/1_main_truck.png", 6.2, "Main window during a real run: a truck is recognised (8 EUR, heavy lane) and the booth waits for payment."),
  ...image(A + "plc_crop.png", 6.2, "PLC simulation window: input LEDs, active state BARRIER OPENING, output Q0.0 motor up, barrier position."),
  ...image(A + "model_crop.png", 6.2, "Additional window: AI model report with the test metrics."),

  // ---------- 4 ----------
  h1("4. OPC UA communication (optional)"),
  p("Planned for the laboratory S7-1500. The SCADA becomes an OPC UA client (Python, asyncua) and connects to the OPC UA server of the S7-1500 (opc.tcp://<PLC IP>:4840). The PLC tags use the same addresses as in section 1: the PLC sends sensor and motor states, Python writes the AI decision (toll category, heavy-lane flag). TIA Portal V14 SP1 is installed in a virtual machine; the real test requires the S7-1500 hardware in the lab."),

  // ---------- 5 ----------
  h1("5. Program files and how to run"),
  table(["Path", "Content"], [
    ["ai\\data_prep.py", "split, resize, augmentation, normalisation, sampler"],
    ["ai\\model.py", "TollNet architecture"],
    ["ai\\lr_finder.py, ai\\train.py", "LR range test, training with checkpoints"],
    ["ai\\evaluate.py", "test metrics and all evaluation figures"],
    ["ai\\toll_config.py, toll_predictor.py, toll_controller.py", "business rules, model integration, software PLC"],
    ["scada\\", "SCADA application (engine, widgets, pages)"],
    ["models\\", "best_model.pt, splits, statistics, metrics"],
    ["reports\\", "all figures"],
  ], [4200, 4826]),
  gap(),
  p([bold("Run: "), r("pip install -r requirements.txt, put the dataset into data\\ (one folder per class), then python scada\\scada_app.py. Training from scratch: python ai\\data_prep.py, ai\\lr_finder.py, ai\\train.py, ai\\evaluate.py.")]),
  p([bold("Conclusion: "), r("the model reaches 91.6% accuracy and 0.992 macro AUC on unseen images, misses no heavy vehicle and loses only 0.65% revenue. The full chain - camera, CNN, software PLC, barrier and SCADA - works in real time. Next steps: OPC UA with the S7-1500, more images of the rare truck classes and tuning the operator threshold.")]),
];

const doc = new Document({
  creator: "Mehmet Arslan Vatan",
  title: "AI Toll Booth - Project description",
  styles: {
    default: { document: { run: { font: "Calibri", size: 22 } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", run: { font: "Arial", size: 48, bold: true, color: "1F2328" },
        paragraph: { spacing: { before: 0, after: 120 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: "Arial", size: 32, bold: true, color: "1F2328" },
        paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: "Arial", size: 26, bold: true, color: "B7791F" },
        paragraph: { spacing: { before: 220, after: 100 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•",
    alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }] },
  features: { updateFields: true },
  sections: [{
    properties: { page: { margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
      children: [r("AI Toll Booth · Mehmet Arslan Vatan · page ", { size: 18, color: "8B95A1" }),
        new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "8B95A1" })] })] }) },
    children: body,
  }],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("written", OUT); });

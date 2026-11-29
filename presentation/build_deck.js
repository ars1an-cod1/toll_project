const pptxgen = require("pptxgenjs");
const { applyTheme } = require("/root/.claude/skills/synced/6f637ea2-c359-4bd1-a014-5fe191079168_09ab15bd-78aa-463a-bc64-24d00ff6d73d/pptx/scripts/apply_theme.js");
const sizes = require("./sizes.json");

const R = "/tmp/assets/rgb/";
const A = "/tmp/assets/";
const OUT = "/home/claude/toll_project/presentation/AI_Toll_Booth_Presentation.pptx";

const THEME = {
  name: "Toll Booth",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1F2328", lt1: "FFFFFF", dk2: "4B5563", lt2: "F1F3F5",
    accent1: "F5A524", accent2: "1F8A5B", accent3: "D64545", accent4: "2F6FB0",
    accent5: "8B95A1", accent6: "6D4FB3", hlink: "2F6FB0", folHlink: "6D4FB3",
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625
pres.author = "Mehmet Arslan Vatan";
pres.title = "AI Toll Booth";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ---------------- layouts ----------------
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.5, w: 5.4, h: 1.4,
        fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 3.0, w: 5.4, h: 1.2,
        fontSize: 16, color: C.accent1, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "SECTION",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 1.6, y: 2.0, w: 7.8, h: 0.9,
        fontSize: 36, bold: true, color: C.background1, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 1.6, y: 2.9, w: 7.8, h: 0.6,
        fontSize: 16, color: C.accent5, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.5, 0.45, 0.5],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 9.0, h: 0.6,
        fontSize: 26, bold: true, color: C.text1, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "AI Toll Booth  ·  Basics of Computer Control", options: {
        x: 0.5, y: 5.28, w: 6, h: 0.25, fontSize: 9, color: C.accent5, margin: 0 } } },
  ],
  slideNumber: { x: 9.0, y: 5.28, w: 0.5, h: 0.25, fontSize: 9, color: "8B95A1", align: "right" },
});

// ---------------- helpers ----------------
function fit(file, x, y, w, h, align = "center") {
  const s = sizes[file];
  const r = Math.min(w / s[0], h / s[1]);
  const iw = s[0] * r, ih = s[1] * r;
  const ix = align === "left" ? x : x + (w - iw) / 2;
  return { path: file, x: ix, y: y + (h - ih) / 2, w: iw, h: ih };
}
function img(slide, file, x, y, w, h, opts = {}) {
  const f = fit(file, x, y, w, h, opts.align);
  slide.addImage({ ...f, objectName: opts.name || "Image", altText: opts.alt || "" });
  return f;
}
function badge(slide, x, y, label, d = 0.36, color = C.accent1) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color }, line: { color, width: 0 },
    objectName: "Badge" });
  slide.addText(label, { x, y, w: d, h: d, fontSize: d > 0.4 ? 14 : 11, bold: true, color: C.text1,
    align: "center", valign: "middle", margin: 0, isTextBox: true });
}
function card(slide, x, y, w, h, fill = C.background2) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08,
    fill: { color: fill }, line: { color: fill, width: 0 }, objectName: "Card" });
}
function stat(slide, x, y, w, value, label, color = C.text1, size = 30) {
  slide.addText(value, { x, y, w, h: 0.6, fontSize: size, bold: true, color, margin: 0,
    fontFace: "Arial", isTextBox: true });
  slide.addText(label, { x, y: y + 0.6, w, h: 0.45, fontSize: 11, color: C.text2, margin: 0,
    valign: "top", isTextBox: true });
}
function bullets(slide, items, x, y, w, h, size = 14) {
  const runs = items.map((t, i) => {
    const parts = Array.isArray(t) ? t : [{ text: t }];
    return parts.map((p, k) => ({ text: p.text, options: { ...(p.options || {}), bullet: k === 0,
      breakLine: k === parts.length - 1 && i < items.length - 1, paraSpaceAfter: 6 } }));
  }).flat();
  slide.addText(runs, { x, y, w, h, fontSize: size, color: C.text1, valign: "top", margin: 0,
    isTextBox: true });
}
function b(text) { return { text, options: { bold: true } }; }
function arrow(slide, x1, y1, x2, y2, color = C.accent5) {
  slide.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2),
    w: Math.abs(x2 - x1) || 0.001, h: Math.abs(y2 - y1) || 0.001,
    flipH: x2 < x1, flipV: y2 < y1,
    line: { color, width: 1.5, endArrowType: "triangle" }, objectName: "Arrow" });
}
function box(slide, x, y, w, h, title, sub, fill = C.background2, tcolor = C.text1) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.06,
    fill: { color: fill }, line: { color: fill, width: 0 }, objectName: "Box" });
  const runs = [{ text: title, options: { bold: true, fontSize: 12, color: tcolor, breakLine: !!sub } }];
  if (sub) runs.push({ text: sub, options: { fontSize: 10, color: tcolor } });
  slide.addText(runs, { x: x + 0.05, y, w: w - 0.1, h, align: "center", valign: "middle",
    margin: 0, isTextBox: true });
}
const HDR = { bold: true, color: "FFFFFF", fill: { color: "1F2328" }, fontSize: 11 };
function tbl(slide, header, rows, x, y, w, colW, fs = 11) {
  const data = [header.map(h => ({ text: h, options: HDR })),
    ...rows.map((r, i) => r.map(c => ({ text: String(c), options: { fontSize: fs, color: "1F2328",
      fill: { color: i % 2 ? "FFFFFF" : "F1F3F5" } } })))];
  slide.addTable(data, { x, y, w, colW, border: { type: "none" }, margin: [3, 6, 3, 6],
    rowH: 0.3, fontFace: "Calibri", objectName: "Table" });
}
function content(section, title) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}
function section(title, sub, num) {
  pres.addSection({ title });
  const s = pres.addSlide({ masterName: "SECTION", sectionTitle: title });
  s.addText(title, { placeholder: "title" });
  s.addText(sub, { placeholder: "body" });
  badge(s, 0.75, 2.12, num, 0.62);
  return s;
}

// =====================================================================
// 1. Title
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Introduction" });
s.addText("AI Toll Booth", { placeholder: "title" });
s.addText([
  { text: "Vehicle-type recognition with a CNN, a software PLC and SCADA", options: { breakLine: true } },
  { text: "Mehmet Arslan Vatan  ·  Individual project, variant 2 (Python)", options: { color: "FFFFFF", fontSize: 13, breakLine: true } },
  { text: "Basics of Computer Control  ·  RTU  ·  December 2026", options: { color: "8B95A1", fontSize: 12 } },
], { placeholder: "body" });
s.addImage({ ...fit(A + "truck.png", 6.3, 1.2, 3.2, 3.2), rounding: false, objectName: "Hero image",
  altText: "Truck recognised by the AI at the toll booth" });
s.addNotes("Hello. My project is an AI toll booth: a camera recognises the vehicle type with a neural network, a software PLC charges the right fee and controls the barrier, and a SCADA system shows everything live.");

// 2. Overview
s = content("Introduction", "The system at a glance");
const flow = [["Camera", "entry loop"], ["TollNet CNN", "7 vehicle classes"], ["Software PLC", "state machine"],
  ["Actuators", "barrier, light, display"], ["SCADA", "7 windows (PyQt6)"]];
flow.forEach(([t, sub], i) => {
  const x = 0.5 + i * 1.86;
  box(s, x, 1.15, 1.56, 0.9, t, sub, i === 1 ? C.accent1 : C.background2);
  if (i < 4) arrow(s, x + 1.58, 1.6, x + 1.84, 1.6);
});
stat(s, 0.6, 2.75, 2.8, "91.6%", "vehicle-type accuracy on 2,347 unseen test images", C.accent2, 36);
stat(s, 3.6, 2.75, 2.8, "0", "heavy vehicles sent to the wrong lane (threshold 0.5)", C.accent2, 36);
stat(s, 6.6, 2.75, 2.8, "≈19 ms", "AI decision time per vehicle on the GPU", C.accent2, 36);
s.addText("Why AI? The toll depends on the vehicle type. Today this needs extra sensors (axle counters, height bars) or a human. One camera and a CNN can make the decision, with an operator only for unsure cases.",
  { x: 0.6, y: 4.2, w: 8.8, h: 0.8, fontSize: 13, color: C.text2, margin: 0, isTextBox: true });
s.addNotes("The pipeline has five parts. The camera image goes to my CNN called TollNet. Its answer goes to a software PLC, which drives the barrier, the traffic light and the booth display. The SCADA visualises all of it. Key numbers: 91.6 percent accuracy, zero heavy vehicles missed, about 19 milliseconds per decision.");

// =====================================================================
// Section 1 - Project description
section("Project description", "a. inputs  ·  b. outputs  ·  c. motion  ·  d. task  ·  e. construction  ·  f. business rules", "1");

// Construction
s = content("Project description", "e. Construction of the toll lane");
const lane = img(s, A + "lane_crop.png", 0.5, 1.0, 5.9, 4.1, { align: "left", name: "Lane view",
  alt: "Side view of the toll lane in the SCADA: camera, truck on the entry loop, barrier, booth with display and traffic light" });
const sx = lane.w / sizes[A + "lane_crop.png"][0];
const marks = [[427, 95, "1"], [497, 640, "2"], [645, 445, "3"], [933, 300, "4"], [1012, 222, "5"], [883, 640, "6"]];
marks.forEach(([px, py, n]) => badge(s, lane.x + px * sx - 0.15, lane.y + py * sx - 0.15, n, 0.3));
const parts = [["1  Camera pole", "takes the picture for the AI"], ["2  Entry induction loop", "detects a vehicle at the stop line"],
  ["3  Barrier with motor", "opens 0° → 90°"], ["4  Booth display", "vehicle type and fee"],
  ["5  Traffic light", "red / green"], ["6  Exit induction loop", "vehicle has passed"]];
parts.forEach(([t, d], i) => {
  s.addText([{ text: t, options: { bold: true, breakLine: true } }, { text: d, options: { color: "4B5563", fontSize: 11 } }],
    { x: 6.65, y: 1.0 + i * 0.68, w: 2.9, h: 0.62, fontSize: 13, color: C.text1, margin: 0, valign: "top", isTextBox: true });
});
s.addNotes("This is the construction: one lane, seen from the side. A camera on a pole above the stop line, an induction loop in the road at the stop line, a barrier with a motor, the booth with a display and a traffic light, and a second loop after the barrier.");

// Inputs
s = content("Project description", "a. Input signals");
tbl(s, ["Address", "Signal", "Type", "Source", "Meaning"], [
  ["I0.0", "Entry induction loop", "BOOL", "road sensor", "vehicle at the stop line"],
  ["I0.1", "Payment confirmed", "BOOL (pulse)", "card terminal", "fee has been paid"],
  ["I0.2", "Exit induction loop", "BOOL", "road sensor", "vehicle under / after the barrier"],
  ["I0.3", "Emergency stop", "BOOL", "push button", "stop all motion"],
  ["IW2", "Camera image", "image 128×128 RGB", "camera", "input for the AI model"],
  ["HMI", "Operator class", "STRING", "SCADA", "correction when AI is unsure"],
], 0.5, 1.05, 9.0, [0.8, 2.0, 1.6, 1.5, 3.1], 12);
card(s, 0.5, 3.75, 9.0, 1.2);
badge(s, 0.7, 3.95, "i", 0.36);
s.addText([b("Edge detection: "), { text: "the PLC reacts to the rising edge of the entry loop and the payment pulse, and to the falling edge of the exit loop (vehicle has left). The same addresses are used in the SCADA PLC window and for the OPC UA mapping." }],
  { x: 1.25, y: 3.9, w: 8.05, h: 0.95, fontSize: 13, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addNotes("Inputs: two induction loops, the payment pulse, the emergency stop, the camera image and, from the SCADA, the operator correction. The controller works on signal edges, like a real PLC.");

// Outputs
s = content("Project description", "b. Output signals");
tbl(s, ["Address", "Signal", "Type", "Values"], [
  ["Q0.0", "Barrier motor UP", "BOOL", "on while opening"],
  ["Q0.1", "Barrier motor DOWN", "BOOL", "on while closing"],
  ["Q0.2", "Traffic light RED", "BOOL", "default, stop"],
  ["Q0.3", "Traffic light GREEN", "BOOL", "barrier fully open"],
  ["Q0.4", "Heavy-lane signal", "BOOL", "truck / big truck"],
  ["Q0.5", "Alarm horn", "BOOL", "emergency stop"],
  ["QW4", "Barrier position", "REAL, degrees", "0 = closed … 90 = open"],
  ["HMI", "Booth display", "STRING", "type · category · fee"],
], 0.5, 1.05, 9.0, [0.9, 2.6, 2.0, 3.5], 12);
card(s, 0.5, 4.0, 9.0, 1.0);
badge(s, 0.7, 4.17, "i", 0.36);
s.addText([b("Written only by the state machine. "), { text: "The barrier position QW4 is updated every scan: angle += 60°/s × 0.1 s while a motor output is on, and the limit values 0° and 90° stop the motor." }],
  { x: 1.25, y: 4.1, w: 8.05, h: 0.8, fontSize: 13, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addNotes("Outputs: the motor up and down, the two traffic-light lamps, the heavy-lane signal, the alarm and the barrier position as an analog value. The SCADA PLC window shows exactly these signals with LEDs.");

// Motion
s = content("Project description", "c. Motion elements");
stat(s, 0.6, 1.15, 2.6, "0° → 90°", "barrier arm travel", C.text1, 32);
stat(s, 3.5, 1.15, 2.6, "60°/s", "motor speed in the model", C.text1, 32);
stat(s, 6.4, 1.15, 2.9, "1.5 s", "full opening or closing", C.text1, 32);
const motion = [
  ["Limit switches", "the motor stops at 90° (open) and 0° (closed); the PLC only changes state there"],
  ["Safety reopen", "if the exit loop is active while closing, the barrier opens again"],
  ["Emergency stop", "motor STOP immediately, light red, alarm on; after release the barrier closes"],
  ["Vehicle", "simulated: drives to the stop line, waits, drives through after the barrier is open"],
];
motion.forEach(([t, d], i) => {
  const y = 2.6 + i * 0.62;
  badge(s, 0.6, y + 0.03, String(i + 1), 0.34);
  s.addText([{ text: t + ":  ", options: { bold: true } }, { text: d }],
    { x: 1.1, y, w: 8.4, h: 0.55, fontSize: 14, color: C.text1, margin: 0, valign: "middle", isTextBox: true });
});
s.addNotes("The main motion element is the barrier arm. It turns from 0 to 90 degrees at 60 degrees per second, so 1.5 seconds. Limit switches stop the motor, there is a safety reopen if something is under the barrier, and the emergency stop freezes everything.");

// Task - state machine
s = content("Project description", "d. Task: the toll booth state machine");
const st = [["IDLE", "light red"], ["CLASSIFYING", "camera → AI"], ["AWAITING PAYMENT", "show type + fee"],
  ["BARRIER OPENING", "motor UP"], ["VEHICLE PASSING", "light green"], ["BARRIER CLOSING", "motor DOWN"]];
const pos = [[0.5, 1.15], [3.55, 1.15], [6.6, 1.15], [6.6, 2.75], [3.55, 2.75], [0.5, 2.75]];
st.forEach(([t, d], i) => box(s, pos[i][0], pos[i][1], 2.9, 0.8, t, d, i === 1 ? C.accent1 : C.background2));
arrow(s, 3.4, 1.55, 3.55, 1.55); arrow(s, 6.45, 1.55, 6.6, 1.55);
arrow(s, 8.05, 1.95, 8.05, 2.75); arrow(s, 6.6, 3.15, 6.45, 3.15); arrow(s, 3.55, 3.15, 3.4, 3.15);
arrow(s, 1.95, 2.75, 1.95, 1.95);
box(s, 3.55, 1.98, 2.9, 0.62, "MANUAL CHECK", "AI confidence < 60% → operator", C.background1, C.text1);
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 3.55, y: 1.98, w: 2.9, h: 0.62, rectRadius: 0.06,
  fill: { type: "none" }, line: { color: C.accent1, width: 1.5, dashType: "dash" }, objectName: "Manual frame" });
s.addText([b("Triggers: "), { text: "entry loop ↑ starts classification · payment ↑ opens the barrier · exit loop ↓ closes it · E-STOP from any state stops the motor." }],
  { x: 0.5, y: 3.85, w: 9.0, h: 0.5, fontSize: 13, color: C.text1, margin: 0, isTextBox: true });
s.addText([b("Task: "), { text: "recognise every vehicle, charge the fee of its toll category, send heavy vehicles to the heavy lane and let the vehicle pass safely, scanning every 100 ms like a PLC." }],
  { x: 0.5, y: 4.4, w: 9.0, h: 0.6, fontSize: 13, color: C.text1, margin: 0, isTextBox: true });
s.addNotes("The task is a state machine that runs every 100 milliseconds, like a PLC scan. Idle, classify with the AI, wait for payment, open, let the vehicle pass, close. If the AI is less than 60 percent sure, an operator confirms the class first.");

// Business rules
s = content("Project description", "f. Business rules: from vehicle class to fee");
tbl(s, ["AI class", "Toll category", "Fee", "Lane"], [
  ["City Car, Sedan", "Cat 1 - Car", "2 EUR", "normal"],
  ["SUV, MPV", "Cat 2 - Large car", "3 EUR", "normal"],
  ["Van", "Cat 3 - Light commercial", "5 EUR", "normal"],
  ["Truck", "Cat 4 - Truck", "8 EUR", "heavy"],
  ["Big Truck", "Cat 5 - Heavy truck", "12 EUR", "heavy"],
], 0.5, 1.05, 5.6, [1.7, 2.1, 0.8, 1.0], 13);
card(s, 6.4, 1.05, 3.1, 1.1);
s.addText([b("Confidence threshold 60%"), { text: "\nbelow it the operator confirms the class", options: { color: "4B5563", fontSize: 12 } }],
  { x: 6.6, y: 1.15, w: 2.8, h: 0.95, fontSize: 15, color: C.text1, margin: 0, valign: "top", isTextBox: true });
card(s, 6.4, 2.35, 3.1, 1.1);
s.addText([b("Heavy threshold 50%"), { text: "\nP(Truck) + P(Big Truck) ≥ 0.5 → heavy lane", options: { color: "4B5563", fontSize: 12 } }],
  { x: 6.6, y: 2.45, w: 2.8, h: 0.95, fontSize: 15, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addText("Rules live in one file (toll_config.py) shared by the AI evaluation, the PLC logic and the SCADA.",
  { x: 0.5, y: 3.0, w: 5.6, h: 0.6, fontSize: 12, color: C.text2, margin: 0, isTextBox: true });
s.addNotes("Seven AI classes map to five toll categories. City car and sedan pay the same, so mixing them up costs nothing. Two thresholds turn the AI output into decisions: 60 percent confidence for automatic processing and 50 percent heavy-vehicle probability for the heavy lane.");

// =====================================================================
// Section 2 - AI
section("Artificial intelligence", "dataset · preparation · model · training · evaluation · integration", "2");

// Dataset
s = content("Artificial intelligence", "Dataset: 15,645 highway-camera images, 7 classes");
s.addChart(pres.charts.BAR, [{ name: "Images", labels: ["City Car", "MPV", "Sedan", "Van", "SUV", "Truck", "Big Truck"],
  values: [4657, 2649, 2619, 2167, 1826, 1150, 577] }], {
  x: 0.4, y: 1.0, w: 5.6, h: 3.4, barDir: "bar", chartColors: ["F5A524"],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelColor: "1F2328",
  catAxisLabelColor: "4B5563", valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
  catAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", catAxisLabelFontSize: 11,
  catAxisOrientation: "maxMin", showLegend: false, showTitle: false, objectName: "Class chart" });
s.addText([b("Source: "), { text: "Kaggle “Vehicle Images Dataset” (lyensoetanto). " }, b("Imbalance 8.1×: "),
  { text: "City Car 4,657 vs Big Truck 577 - handled in data preparation." }],
  { x: 0.5, y: 4.45, w: 5.5, h: 0.7, fontSize: 12, color: C.text1, margin: 0, isTextBox: true });
img(s, R + "sample_grid.png", 6.2, 0.95, 3.3, 4.25, { name: "Sample grid", alt: "Five example images for each of the seven classes" });
s.addNotes("The dataset has 15,645 images from highway cameras in 7 classes, 15 times the required 1000. It is imbalanced: there are eight times more city cars than big trucks, and the expensive classes are the rare ones.");

// Data preparation
s = content("Artificial intelligence", "Data preparation");
const prep = [["Index splitter", "stratified 70 / 15 / 15 → 10,951 / 2,347 / 2,347"],
  ["Image resizer", "all images to 128 × 128 px"],
  ["Data augmentation", "train only: random crop, flip, ±10° rotation, colour jitter"],
  ["Tensor transforms", "PIL image → 3 × 128 × 128 tensor"],
  ["Standardization", "mean / std from the TRAIN set only (≈0.52 / 0.19)"],
  ["Imbalanced classes", "WeightedRandomSampler (next slide)"]];
prep.forEach(([t, d], i) => {
  const y = 1.0 + i * 0.66;
  badge(s, 0.5, y + 0.05, String(i + 1), 0.34);
  s.addText([{ text: t, options: { bold: true, breakLine: true } }, { text: d, options: { fontSize: 11, color: "4B5563" } }],
    { x: 1.0, y, w: 3.9, h: 0.62, fontSize: 13, color: C.text1, margin: 0, valign: "top", isTextBox: true });
});
img(s, R + "augmentation_examples.png", 5.1, 1.0, 4.4, 3.9, { name: "Augmentation", alt: "One training image and seven augmented versions" });
s.addNotes("Six preparation steps. The split is stratified so every class keeps the same share in train, validation and test. Augmentation is only applied to training images; validation and test stay untouched. Normalisation statistics come from the training set only, to avoid data leakage.");

// Imbalance
s = content("Artificial intelligence", "Handling imbalanced classes");
img(s, R + "sampler_balance.png", 0.4, 1.0, 6.0, 3.0, { align: "left", name: "Sampler chart", alt: "Images per class seen in one epoch with and without the weighted sampler" });
stat(s, 6.7, 1.05, 2.8, "~400 → ~1,550", "Big Truck images seen per epoch", C.accent2, 24);
stat(s, 6.7, 2.25, 2.8, "3,260 → ~1,575", "City Car images per epoch", C.accent3, 24);
s.addText("Each image is drawn with probability 1 / (size of its class), so every class is seen about equally often. Class weights for the loss are also implemented as an alternative (--balance weights).",
  { x: 0.5, y: 4.2, w: 9.0, h: 0.8, fontSize: 13, color: C.text1, margin: 0, isTextBox: true });
s.addNotes("Without balancing the model would mostly see city cars and could get a high score by ignoring big trucks. The weighted sampler draws rare classes more often, so each class is seen about 1,550 times per epoch.");

// Model configuration
s = content("Artificial intelligence", "Model configuration: TollNet, a custom CNN");
const arch = [["Input", "3×128×128"], ["Stem", "Conv+BN+ReLU"], ["Residual ×2", "64 → 128 ch"], ["Inception", "1×1, 3×3, 5×5, pool"],
  ["Dense block", "4 layers, growth 32"], ["Classifier", "GAP · Dropout · Linear"], ["Output", "7 classes"]];
arch.forEach(([t, d], i) => {
  const y = 0.98 + i * 0.6;
  const fill = i === 0 || i === 6 ? C.background2 : (i === 5 ? C.accent2 : C.accent1);
  box(s, 0.5, y, 3.0, 0.5, t, d, fill, i === 5 ? C.background1 : C.text1);
});
tbl(s, ["Item", "Choice"], [
  ["Featurizer blocks", "stem, residual, inception, dense"],
  ["Batch normalization", "after every convolution"],
  ["Classification block", "global avg pool + linear"],
  ["DropOut", "0.3"],
  ["Loss", "CrossEntropy, label smoothing 0.05"],
  ["Optimizer", "AdamW"],
  ["Regularizing", "weight decay 1e-4, dropout, augmentation"],
  ["Batch size", "64"],
  ["Parameters", "647,031"],
], 3.9, 0.98, 5.6, [2.2, 3.4], 12);
s.addNotes("I designed my own CNN so it contains every block from the assignment list: a stem with batch normalisation, two residual blocks, an inception module, a dense block, and a classifier with dropout. It is small, 647 thousand parameters, so it trains in about 18 minutes.");

// LR finder
s = content("Artificial intelligence", "Finding the learning rate");
img(s, R + "lr_finder.png", 0.4, 1.0, 5.9, 3.4, { align: "left", name: "LR finder", alt: "Loss versus learning rate on a log scale with the chosen point marked" });
stat(s, 6.6, 1.05, 2.9, "4.2 × 10⁻³", "chosen max learning rate (steepest descent)", C.accent2, 28);
bullets(s, [[b("LR range test: "), { text: "LR grows from 10⁻⁷ to 1 in 150 steps" }],
  [b("Scheduler: "), { text: "OneCycleLR - warm-up to max LR, then anneal to ~0" }],
  [b("Adaptive LR: "), { text: "AdamW adapts the step for each weight" }]], 6.6, 2.4, 2.9, 2.4, 12);
s.addNotes("Instead of guessing the learning rate I ran a range test. The loss falls fastest around 4 times 10 to the minus 3, so that is the maximum learning rate for the OneCycle scheduler.");

// Training
s = content("Artificial intelligence", "Model training");
img(s, R + "training_curves.png", 0.4, 1.0, 9.2, 2.6, { name: "Training curves", alt: "Training and validation loss and accuracy over 25 epochs" });
stat(s, 0.6, 3.75, 2.0, "25", "epochs, ~43 s each on GPU", C.text1, 26);
stat(s, 2.8, 3.75, 2.0, "91.8%", "validation accuracy", C.accent2, 26);
s.addText([b("Checkpoint every epoch: "), { text: "model.state_dict(), optimizer.state_dict(), scheduler, losses, epoch, config. Best model kept separately; --resume continues. Epoch 8 spike = peak learning rate; the model recovered as the LR decreased." }],
  { x: 5.0, y: 3.7, w: 4.5, h: 1.3, fontSize: 12, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addNotes("Both curves fall together, so the model learns and does not memorise. The gap is about 4 percent. The spike at epoch 8 is where OneCycle reaches the highest learning rate. Every epoch saves a full checkpoint, so training can be resumed.");

// Evaluation
s = content("Artificial intelligence", "Model evaluation on the test set");
img(s, R + "evaluation/confusion_matrix.png", 0.4, 0.95, 4.9, 4.2, { align: "left", name: "Confusion matrix", alt: "Normalised confusion matrix of the test set" });
stat(s, 5.7, 1.0, 1.8, "91.56%", "test accuracy", C.accent2, 26);
stat(s, 7.7, 1.0, 1.8, "0.992", "macro AUC", C.accent2, 26);
stat(s, 5.7, 2.15, 1.8, "0.932", "macro F1", C.text1, 26);
stat(s, 7.7, 2.15, 1.8, "0.263", "test loss", C.text1, 26);
s.addText([b("Where are the mistakes? "), { text: "almost all between City Car, MPV and Sedan - similar shapes. Heavy vehicles: only 5 Truck ↔ Big Truck swaps, both go to the heavy lane." }],
  { x: 5.7, y: 3.4, w: 3.8, h: 1.5, fontSize: 13, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addNotes("On 2,347 test images the model reaches 91.6 percent, almost the same as validation, so it generalises. The confusion matrix shows the errors are between similar small cars, not between cars and trucks.");

// Per-class
s = content("Artificial intelligence", "TP / FP / FN, precision, recall, ROC and AUC");
tbl(s, ["Class", "Precision", "Recall", "FPR", "F1", "AUC"], [
  ["Big Truck", "0.966", "0.977", "0.001", "0.971", "0.994"],
  ["City Car", "0.892", "0.890", "0.045", "0.891", "0.981"],
  ["MPV", "0.837", "0.867", "0.034", "0.852", "0.982"],
  ["Sedan", "0.951", "0.883", "0.009", "0.916", "0.994"],
  ["SUV", "0.915", "0.949", "0.012", "0.932", "0.996"],
  ["Truck", "0.983", "0.983", "0.001", "0.983", "1.000"],
  ["Van", "0.976", "0.991", "0.004", "0.983", "1.000"],
], 0.5, 1.0, 5.2, [1.2, 0.85, 0.8, 0.75, 0.75, 0.85], 12);
s.addText("TP, FP, FN, TN per class are saved in metrics_per_class.csv. Recall = TPR = TP / (TP + FN), FPR = FP / (FP + TN).",
  { x: 0.5, y: 3.6, w: 5.2, h: 0.7, fontSize: 11, color: C.text2, margin: 0, isTextBox: true });
img(s, R + "evaluation/roc_curves.png", 5.9, 0.95, 3.6, 4.2, { name: "ROC curves", alt: "One-vs-rest ROC curves for the seven classes" });
s.addNotes("Per class: the heavy classes and vans are almost perfect, F1 about 0.98. MPV is the hardest class with F1 0.85. The ROC curves are close to the top-left corner; all AUC values are above 0.98.");

// Threshold + revenue
s = content("Artificial intelligence", "Classification threshold and revenue impact");
img(s, R + "evaluation/threshold_heavy_vehicle.png", 0.4, 1.0, 5.3, 3.3, { align: "left", name: "Threshold chart", alt: "Precision and recall of the heavy-vehicle decision versus the threshold" });
s.addText("Threshold 0.3 - 0.6: recall 1.000 (no heavy vehicle missed), precision 0.996. Chosen: 0.5. Missing a truck costs more than a false alarm.",
  { x: 0.5, y: 4.35, w: 5.2, h: 0.75, fontSize: 12, color: C.text1, margin: 0, isTextBox: true });
stat(s, 6.0, 1.05, 3.5, "94.55%", "toll-category accuracy (vs 91.56% class accuracy)", C.accent2, 28);
stat(s, 6.0, 2.25, 3.5, "8,292 / 8,243 EUR", "charged vs correct revenue on the test set", C.text1, 22);
stat(s, 6.0, 3.4, 3.5, "54 EUR", "under-charged (0.65%), the real loss", C.accent3, 26);
s.addNotes("For the lane decision I tuned the threshold on the heavy-vehicle probability. From 0.3 to 0.6 no truck is missed. I also measured the business effect: category accuracy is higher than class accuracy, and only 54 euro of 8,243 are under-charged.");

// Feature maps
s = content("Artificial intelligence", "Inside the network: filters and feature maps");
img(s, R + "evaluation/feature_maps.png", 0.4, 0.95, 6.0, 4.25, { align: "left", name: "Feature maps", alt: "Most active feature maps of a big truck image at five stages of the network" });
img(s, R + "evaluation/filters_first_layer.png", 6.6, 0.95, 2.9, 1.7, { name: "Filters", alt: "32 learned 3 by 3 filters of the first convolution" });
bullets(s, [[b("Stem: "), { text: "edges - grille, windscreen" }], [b("Residual: "), { text: "parts - lights, cabin" }],
  [b("Inception: "), { text: "larger shapes" }], [b("Dense 8×8: "), { text: "where the truck is" }]], 6.6, 2.85, 2.9, 2.2, 12);
s.addNotes("Here I visualise what the network sees for one big truck. The first layers find edges, the middle layers combine them into parts like headlights and the cabin, and the last block is an abstract map of where the truck is.");

// Integration
s = content("Artificial intelligence", "Trained model integration");
const integ = [["Camera image", "PIL image"], ["TollPredictor", "resize · normalise · CNN"], ["Prediction", "class, confidence, fee, lane"],
  ["TollController", "software PLC"], ["Actions", "display, barrier, lane"]];
integ.forEach(([t, d], i) => {
  const x = 0.5 + i * 1.86;
  box(s, x, 1.05, 1.56, 0.85, t, d, i === 1 ? C.accent1 : C.background2);
  if (i < 4) arrow(s, x + 1.58, 1.47, x + 1.84, 1.47);
});
s.addText([{ text: "result = predictor.predict(image)", options: { breakLine: true } },
  { text: "→ Truck 98.3% | Cat 4 | 8.00 EUR | HEAVY" }],
  { x: 0.5, y: 2.15, w: 5.6, h: 0.75, fontSize: 11, fontFace: "Courier New", color: C.text1, margin: 6,
    fill: { color: C.background2 }, isTextBox: true });
stat(s, 6.3, 2.1, 1.6, "13 / 15", "correct in the demo run", C.accent2, 24);
stat(s, 8.0, 2.1, 1.6, "~19 ms", "per decision (GPU)", C.text1, 24);
bullets(s, [[b("Send data → receive prediction → act: "), { text: "the PLC shows the fee, waits for payment and opens the barrier" }],
  [b("Safety net: "), { text: "confidence < 60% → MANUAL CHECK by the operator in the SCADA" }],
  [b("Demo: "), { text: "integration_demo.py drives test images through the whole booth" }]], 0.5, 3.25, 9.0, 1.9, 13);
s.addNotes("Integration: the software sends the camera image to the model through one class, TollPredictor, receives the prediction and the controller acts on it. In the demo run 13 of 15 vehicles were classified correctly, each decision in about 19 milliseconds.");

// =====================================================================
// Section 3 - SCADA
section("SCADA visualization", "PyQt6 application · 100 ms PLC scan · AUTO and MANUAL mode", "3");

s = content("SCADA visualization", "Main window and toll-lane process window");
img(s, R + "scada/1_main_truck.png", 0.4, 0.95, 6.3, 3.6, { align: "left", name: "Main window", alt: "SCADA main window with a truck waiting at the barrier" });
bullets(s, [[b("Mode: "), { text: "AUTO / MANUAL, start, stop" }], [b("E-STOP "), { text: "button, always visible" }],
  [b("KPIs: "), { text: "state, vehicles, revenue, live AI accuracy, alarms" }],
  [b("Animated lane: "), { text: "vehicle, loops, camera cone, barrier, light, display" }],
  [b("Last vehicle "), { text: "with AI result" }]], 6.9, 1.0, 2.6, 3.6, 12);
s.addText("Real run: the truck is recognised (Truck, 8 EUR), the heavy-lane signal is on and the booth waits for payment.",
  { x: 0.5, y: 4.65, w: 9.0, h: 0.5, fontSize: 12, color: C.text2, margin: 0, isTextBox: true });
s.addNotes("This is the main window during a real run. A truck stands on the entry loop, the AI recognised it, the display shows 8 euro and the heavy lane is signalled. The barrier is the animated motion element.");

s = content("SCADA visualization", "PLC simulation window");
img(s, A + "plc_crop.png", 0.4, 0.95, 9.2, 3.25, { name: "PLC window", alt: "PLC window: input LEDs, active state BARRIER OPENING, output LEDs and barrier position" });
bullets(s, [[b("Inputs and outputs "), { text: "with PLC addresses and live LEDs" }],
  [b("Program: "), { text: "active state of the state machine, scan time (100 ms cycle)" }],
  [b("Force buttons: "), { text: "set an input by hand, like forcing a tag in TIA Portal" }]], 0.5, 4.3, 9.0, 0.9, 12);
s.addNotes("The PLC simulation window shows the I/O image like in TIA Portal: inputs, outputs and the active step. Here the barrier is opening, so Q0.0 motor up is on and the position is 30 degrees. Inputs can be forced by hand to test the logic.");

s = content("SCADA visualization", "Additional windows: AI model report, alarms");
img(s, A + "model_crop.png", 0.4, 0.95, 6.6, 4.25, { align: "left", name: "Model report", alt: "AI model report window with test metrics, per-class table, confusion matrix and training curves" });
bullets(s, [[b("All 7 windows: "), { text: "main · toll lane · AI camera · statistics · PLC · alarms & log · model report" }],
  [b("Alarms & event log: "), { text: "severity, acknowledge, CSV export" }],
  [b("Statistics: "), { text: "vehicles per class, revenue per category, confidence, inference time" }]], 7.2, 1.0, 2.3, 4.1, 12);
s.addNotes("Two additional windows go beyond the requirements: alarms with an event log, and this AI model report, which shows the test metrics inside the SCADA.");

// =====================================================================
// OPC UA + conclusion
pres.addSection({ title: "Conclusion" });
s = content("Conclusion", "OPC UA option: real S7-1500 (planned in the lab)");
box(s, 0.5, 1.2, 2.6, 1.1, "Python SCADA + AI", "OPC UA client (asyncua)", C.accent1);
box(s, 3.7, 1.2, 2.6, 1.1, "OPC UA", "opc.tcp://<PLC IP>:4840", C.background2);
box(s, 6.9, 1.2, 2.6, 1.1, "SIMATIC S7-1500", "OPC UA server, TIA V14", C.text1, C.background1);
arrow(s, 3.1, 1.75, 3.7, 1.75); arrow(s, 6.3, 1.75, 6.9, 1.75);
bullets(s, [[b("Same tags: "), { text: "I0.0 … I0.3 and Q0.0 … Q0.5, QW4 are mapped 1:1 to PLC tags" }],
  [b("Python writes "), { text: "the AI decision (category, lane) and reads sensors / motor state" }],
  [b("Prepared: "), { text: "TIA Portal V14 VM is running; the S7-1500 hardware is needed for the real test" }]], 0.5, 2.6, 5.0, 2.5, 13);
tbl(s, ["PLC tag", "Address", "Direction"], [
  ["Entry_Loop", "I0.0", "PLC → Python"], ["Payment_OK", "I0.1", "PLC → Python"],
  ["Motor_Up", "Q0.0", "PLC → Python"], ["Barrier_Pos", "QW4", "PLC → Python"],
  ["AI_Category", "DB1.DBW0", "Python → PLC"], ["AI_Heavy_Lane", "DB1.DBX2.0", "Python → PLC"],
], 5.8, 2.6, 3.7, [1.4, 1.1, 1.2], 11);
s.addNotes("The OPC UA option needs a real S7-1500. The plan: the SCADA becomes an OPC UA client and exchanges the same I/O tags with the PLC. TIA Portal is installed; the final test needs the lab hardware.");

s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Conclusion" });
s.addText("Results", { placeholder: "title" });
s.addText([
  { text: "91.6% accuracy · 0.992 AUC · 0 heavy vehicles missed", options: { breakLine: true } },
  { text: "Full chain works live: camera → CNN → software PLC → barrier → SCADA", options: { color: "FFFFFF", fontSize: 13, breakLine: true } },
  { text: "Next: OPC UA with the S7-1500, more truck images, tune the 60% threshold", options: { color: "8B95A1", fontSize: 12 } },
], { placeholder: "body" });
s.addImage({ ...fit(A + "truck.png", 6.3, 1.2, 3.2, 3.2), objectName: "Closing image", altText: "Truck at the toll booth" });
s.addNotes("To sum up: the model is accurate where it matters, the whole chain runs live, and the next steps are the OPC UA test, more images of rare trucks and tuning the operator threshold. Thank you, I am happy to show a live demo.");

pres.writeFile({ fileName: OUT }).then(async () => {
  await applyTheme(OUT, THEME);
  console.log("written", OUT);
});

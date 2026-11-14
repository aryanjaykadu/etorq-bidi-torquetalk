const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

const OUT = process.argv[2];

const THEME = {
  name: "E-TORQ BiDi",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1A2433", lt1: "FFFFFF", dk2: "0E1B2C", lt2: "EEF3F8",
    accent1: "00A3A1", // teal  - Cool-Base / EV
    accent2: "FFC20E", // yellow - tie-bars / brand accent
    accent3: "E4572E", // orange-red - breaker / regen
    accent4: "2E7BD6", // blue - silica cap
    accent5: "8A96A8", // grey - plies / ICE
    accent6: "17884C", // green - KPI gains / launch
    hlink: "2E7BD6", folHlink: "6D5BD0",
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Eurogrip E-TORQ BiDi - Round 1 Executive Summary";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "EXEC_SUMMARY",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.4, y: 0.2, w: 8.4, h: 0.62, fontSize: 34, bold: true, color: C.background1, margin: 0, valign: "middle", align: "left" }, text: "" } },
    { placeholder: { options: { name: "subtitle", type: "body", x: 0.4, y: 0.84, w: 8.6, h: 0.36, fontSize: 16, color: C.background2, margin: 0, valign: "top" }, text: "" } },
    { placeholder: { options: { name: "meta", type: "body", x: 9.0, y: 0.28, w: 3.93, h: 0.8, fontSize: 12, color: C.background2, align: "right", margin: 0, valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "tagline", type: "body", x: 0.4, y: 6.98, w: 12.53, h: 0.38, fontSize: 16, italic: true, bold: true, color: C.accent2, align: "center", margin: 0, valign: "middle" }, text: "" } },
  ],
});

pres.addSection({ title: "Round 1 Executive Summary" });
const s = pres.addSlide({ masterName: "EXEC_SUMMARY", sectionTitle: "Round 1 Executive Summary" });

s.addText([
  { text: "EUROGRIP E-TORQ " },
  { text: "BiDi™", options: { color: C.accent2 } },
], { placeholder: "title" });
s.addText("The first 2W tyre engineered for bidirectional EV torque: launch + regen", { placeholder: "subtitle", bullet: false });
s.addText("Case Study 2 · Hero SKU 90/90-12 rear · scales 10–17″", { placeholder: "meta", bullet: false });
s.addText("Grip both ways. Quieter. Cooler. Built today.", { placeholder: "tagline", bullet: false });

// ---------- card helper ----------
const CARD_Y = 1.32, CARD_H = 5.56;
function card(name, x, w) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { objectName: name, x, y: CARD_Y, w, h: CARD_H, rectRadius: 0.08, fill: { color: C.background1 }, line: { color: C.background1 } });
}
function header(name, text, x, y, w) {
  s.addText(text, { objectName: name, isTextBox: true, x, y, w, h: 0.32, fontSize: 14, bold: true, color: C.text2, charSpacing: 0.5, margin: 0, valign: "middle" });
}
function circleNum(name, label, x, y, d, fill, fontSize, fontColor) {
  s.addText(label, { objectName: name, shape: pres.shapes.OVAL, x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, color: fontColor || C.background1, fontSize, bold: true, align: "center", valign: "middle", margin: 0 });
}

const X1 = 0.4, W1 = 3.4, X2 = 4.0, W2 = 5.25, X3 = 9.45, W3 = 3.48, PAD = 0.18;

// ================= COLUMN 1 : EV PHYSICS =================
card("Card - EV physics", X1, W1);
header("Header - EV physics", "EV PHYSICS DIAGNOSIS", X1 + PAD, CARD_Y + 0.14, W1 - 2 * PAD);

const labels = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"];
s.addChart(pres.charts.LINE, [
  { name: "EV: launch + regen", labels, values: [0, 100, 92, 85, 78, 20, -55, -45, 0, 100, 85, -50] },
  { name: "ICE: CVT ramp", labels, values: [0, 25, 45, 60, 68, 70, 50, 10, -8, 20, 45, 58] },
], {
  objectName: "Chart - wheel torque EV vs ICE",
  x: X1 + 0.08, y: CARD_Y + 0.66, w: W1 - 0.16, h: 1.28,
  chartColors: [THEME.colors.accent3, THEME.colors.accent5],
  lineSize: 2.5, lineDataSymbol: "none",
  valAxisMinVal: -70, valAxisMaxVal: 110,
  showTitle: false,
  showLegend: true, legendPos: "b", legendFontSize: 10, legendFontFace: "+mn-lt", legendColor: THEME.colors.dk1,
  catAxisHidden: true, valAxisHidden: true,
  catAxisLineShow: true, catAxisLineColor: THEME.colors.accent5,
  valGridLine: { style: "none" }, catGridLine: { style: "none" },
});

s.addText("Wheel torque over time (illustrative)", { objectName: "Torque chart caption", isTextBox: true, x: X1 + PAD, y: CARD_Y + 0.48, w: W1 - 2 * PAD, h: 0.2, fontSize: 10, color: C.text1, align: "center", margin: 0, valign: "middle" });

const physics = [
  ["0-rpm torque + 2–4 regen events/km", " → bidirectional shear, heel-toe wear"],
  ["+10–20 kg rear-biased battery/hub-motor mass", " → load-index stress"],
  ["No engine masking", " → tyre noise dominates"],
  ["Hysteresis cycles + hub-motor heat", " → hot crown and beads"],
  ["Tyres ≈ 30–40%", " of urban tractive energy"],
];
let py = CARD_Y + 1.98;
const rowH = [0.74, 0.74, 0.5, 0.5, 0.5];
physics.forEach((p, i) => {
  circleNum(`Physics marker ${i + 1}`, String(i + 1), X1 + PAD, py + 0.04, 0.26, C.accent3, 11);
  s.addText([
    { text: p[0], options: { bold: true } },
    { text: p[1] },
  ], { objectName: `Physics point ${i + 1}`, isTextBox: true, x: X1 + PAD + 0.36, y: py, w: W1 - 2 * PAD - 0.36, h: rowH[i], fontSize: 14, color: C.text1, margin: 0, valign: "top" });
  py += rowH[i] + 0.09;
});

// ================= COLUMN 2 : 3 PILLARS =================
card("Card - architecture", X2, W2);
header("Header - architecture", "3-PILLAR ARCHITECTURE", X2 + PAD, CARD_Y + 0.14, W2 - 2 * PAD);

const pillars = [
  ["1", C.accent4, C.background1, "CoolCore Dual-Compound", "f-SSBR/NR/BR 45/35/20 + 55 phr HDS silica + TESPT cap; low-hysteresis NR/BR base"],
  ["2", C.accent2, C.text2, "BiDi Block Tread", "Tie-bars + 0.8 mm double chamfers equalise drive/regen stiffness; 3-pitch 0.85:1.00:1.15; closed shoulders"],
  ["3", C.accent3, C.background1, "LoadLock Carcass", "2× nylon-6,6 1400 dtex + aramid-hybrid breaker → LI 54→58 REINF"],
];
let ppy = CARD_Y + 0.54;
const detailH = [0.5, 0.72, 0.5];
pillars.forEach((p, i) => {
  circleNum(`Pillar marker ${p[0]}`, p[0], X2 + PAD, ppy + 0.02, 0.4, p[1], 16, p[2]);
  s.addText(p[3], { objectName: `Pillar ${p[0]} name`, isTextBox: true, x: X2 + PAD + 0.52, y: ppy, w: W2 - 2 * PAD - 0.52, h: 0.28, fontSize: 15, bold: true, color: C.text2, margin: 0, valign: "middle" });
  s.addText(p[4], { objectName: `Pillar ${p[0]} detail`, isTextBox: true, x: X2 + PAD + 0.52, y: ppy + 0.29, w: W2 - 2 * PAD - 0.52, h: detailH[i], fontSize: 14, color: C.text1, margin: 0, valign: "top" });
  ppy += 0.29 + detailH[i] + 0.08;
});

// ---- diagram panel ----
const DY = ppy + 0.02, DH = CARD_Y + CARD_H - 0.12 - DY;
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { objectName: "Diagram panel", x: X2 + 0.12, y: DY, w: W2 - 0.24, h: DH, rectRadius: 0.06, fill: { color: C.background2 }, line: { color: C.background2 } });

// crown section (concentric block arcs)
const R0 = 1.05, cx = X2 + 0.3 + R0 * 0.906 + 0.15, cy = DY + 0.34 + R0;
s.addText("Crown section · solid centre torque rib", { objectName: "Crown caption", isTextBox: true, x: X2 + 0.24, y: DY + 0.05, w: 2.6, h: 0.24, fontSize: 10, bold: true, color: C.text2, margin: 0, valign: "middle" });
const layers = [
  { n: "Silica cap", r: R0, t: 0.18, c: C.accent4 },
  { n: "Cool-Base", r: R0 - 0.18, t: 0.1, c: C.accent1 },
  { n: "Aramid-hybrid breaker", r: R0 - 0.29, t: 0.035, c: C.accent3 },
  { n: "Nylon 6,6 ply 1", r: R0 - 0.335, t: 0.03, c: C.accent5 },
  { n: "Nylon 6,6 ply 2", r: R0 - 0.375, t: 0.03, c: C.accent5 },
  { n: "Innerliner", r: R0 - 0.415, t: 0.028, c: C.text2 },
];
layers.forEach((L) => {
  s.addShape(pres.shapes.BLOCK_ARC, {
    objectName: `Layer - ${L.n}`, x: cx - L.r, y: cy - L.r, w: 2 * L.r, h: 2 * L.r,
    angleRange: [205, 335], arcThicknessRatio: L.t / L.r,
    fill: { color: L.c }, line: { color: L.c, width: 0 },
  });
});
// shoulder grooves (centre rib left solid)
[218, 234, 250, 290, 306, 322].forEach((deg, i) => {
  const rad = (deg * Math.PI) / 180, rr = R0 - 0.055, gw = 0.05, gh = 0.12;
  s.addShape(pres.shapes.RECTANGLE, {
    objectName: `Shoulder groove ${i + 1}`, x: cx + rr * Math.cos(rad) - gw / 2, y: cy + rr * Math.sin(rad) - gh / 2, w: gw, h: gh,
    rotate: deg - 270, fill: { color: C.background2 }, line: { color: C.background2, width: 0 },
  });
});
// conductive chimney through the cap at crown centre
s.addShape(pres.shapes.RECTANGLE, { objectName: "Conductive chimney", x: cx - 0.015, y: cy - R0, w: 0.03, h: 0.18, fill: { color: C.text2 }, line: { color: C.text2, width: 0 } });

// legend (two columns x three rows)
const legend = [
  { t: "Silica cap ①", c: C.accent4, col: 0, row: 0 },
  { t: "Cool-Base ①", c: C.accent1, col: 0, row: 1 },
  { t: "Aramid breaker ③", c: C.accent3, col: 0, row: 2 },
  { t: "2× nylon 6,6 ply ③", c: C.accent5, col: 1, row: 0 },
  { t: "Conductive chimney", c: C.text2, col: 1, row: 1 },
];
legend.forEach((it, i) => {
  const lx = X2 + 0.24 + it.col * 1.3, ly = DY + 1.24 + it.row * 0.22;
  s.addShape(pres.shapes.RECTANGLE, { objectName: `Legend swatch ${i + 1}`, x: lx, y: ly + 0.05, w: 0.12, h: 0.12, fill: { color: it.c }, line: { color: it.c, width: 0 } });
  s.addText(it.t, { objectName: `Legend label ${i + 1}`, isTextBox: true, x: lx + 0.17, y: ly, w: it.col ? 1.25 : 1.1, h: 0.22, fontSize: 10, color: C.text1, margin: 0, valign: "middle" });
});

// BiDi block top view
const BX = X2 + 3.0, BW = 2.0;
s.addText("BiDi Block · top view", { objectName: "Block caption", isTextBox: true, x: BX, y: DY + 0.05, w: BW + 0.1, h: 0.24, fontSize: 10, bold: true, color: C.text2, margin: 0, valign: "middle" });
s.addText("LAUNCH", { objectName: "Launch arrow", shape: pres.shapes.RIGHT_ARROW, x: BX, y: DY + 0.33, w: BW, h: 0.28, fill: { color: C.accent6 }, line: { color: C.accent6 }, color: C.background1, fontSize: 10, bold: true, align: "center", valign: "middle", margin: 0 });
const bw = 0.5, gap = 0.25, by = DY + 0.68, bh = 0.46;
for (let i = 0; i < 3; i++) {
  const bx = BX + i * (bw + gap);
  s.addShape(pres.shapes.RECTANGLE, { objectName: `Tread block ${i + 1}`, x: bx, y: by, w: bw, h: bh, fill: { color: C.text2 }, line: { color: C.text2, width: 0 } });
  s.addShape(pres.shapes.RECTANGLE, { objectName: `Chamfer lead ${i + 1}`, x: bx, y: by, w: 0.07, h: bh, fill: { color: C.accent5 }, line: { color: C.accent5, width: 0 } });
  s.addShape(pres.shapes.RECTANGLE, { objectName: `Chamfer trail ${i + 1}`, x: bx + bw - 0.07, y: by, w: 0.07, h: bh, fill: { color: C.accent5 }, line: { color: C.accent5, width: 0 } });
  if (i < 2) s.addShape(pres.shapes.RECTANGLE, { objectName: `Tie-bar ${i + 1}`, x: bx + bw, y: by + bh / 2 - 0.08, w: gap, h: 0.16, fill: { color: C.accent2 }, line: { color: C.accent2, width: 0 } });
}
s.addText("REGEN", { objectName: "Regen arrow", shape: pres.shapes.LEFT_ARROW, x: BX, y: by + bh + 0.07, w: BW, h: 0.28, fill: { color: C.accent3 }, line: { color: C.accent3 }, color: C.background1, fontSize: 10, bold: true, align: "center", valign: "middle", margin: 0 });
s.addText([
  { text: "K", options: { bold: true } }, { text: "regen", options: { bold: true, subscript: true } },
  { text: " / K", options: { bold: true } }, { text: "drive", options: { bold: true, subscript: true } },
  { text: ":  ICE 0.75 → BiDi 0.97", options: { bold: true } },
], { objectName: "Stiffness ratio stat", isTextBox: true, x: BX - 0.05, y: by + bh + 0.39, w: BW + 0.2, h: 0.26, fontSize: 11, color: C.text2, margin: 0, valign: "middle" });
s.addText("Yellow = tie-bars · grey = chamfers", { objectName: "Block legend", isTextBox: true, x: BX - 0.05, y: by + bh + 0.67, w: BW + 0.2, h: 0.22, fontSize: 10, color: C.text1, margin: 0, valign: "middle" });

// ================= COLUMN 3 : BUILT TODAY + KPIs =================
card("Card - manufacturability", X3, W3);
header("Header - manufacturability", "BUILT TODAY · GLOBAL-READY", X3 + PAD, CARD_Y + 0.14, W3 - 2 * PAD);

const steps = ["Mix", "Extrude", "Calender", "Build", "Cure"];
steps.forEach((st, i) => {
  const sx = X3 + 0.2 + i * 0.64;
  circleNum(`Process step ${st}`, "✓", sx + 0.09, CARD_Y + 0.54, 0.46, C.accent1, 16);
  s.addText(st, { objectName: `Process label ${st}`, isTextBox: true, x: sx - 0.02, y: CARD_Y + 1.02, w: 0.68, h: 0.22, fontSize: 10, color: C.text1, align: "center", margin: 0, valign: "middle" });
});

s.addText([
  { text: "Existing Banbury, duplex extruder, calender, TBM, presses: new molds only", options: { bullet: { indent: 12 }, breakLine: true } },
  { text: "Ex-factory ₹920 (+12%) · MRP ₹1,650–1,850", options: { bullet: { indent: 12 }, breakLine: true, bold: true } },
  { text: "ECE R75 · FMVSS 119 · IS 15627 · ISO 18164/28580", options: { bullet: { indent: 12 } } },
], { objectName: "Manufacturing and compliance points", isTextBox: true, x: X3 + PAD, y: CARD_Y + 1.32, w: W3 - 2 * PAD, h: 1.74, fontSize: 14, color: C.text1, margin: 0, valign: "top", paraSpaceAfter: 4 });

s.addText("IMPACT vs ICE TYRE", { objectName: "KPI header", isTextBox: true, x: X3 + PAD, y: CARD_Y + 3.1, w: W3 - 2 * PAD, h: 0.26, fontSize: 12, bold: true, color: C.text2, charSpacing: 0.5, margin: 0, valign: "middle" });
const kpis = [
  ["−18% RR", "→ EV range +6%"],
  ["−2 dB(A)", "Coast-by noise"],
  ["−8%", "Wet braking distance"],
  ["−10 °C", "Crown temperature"],
  ["+20%", "Tread life (EV duty)"],
  ["+11%", "Load (LI 54→58)"],
];
const tw = (W3 - 2 * PAD - 0.1) / 2, th = 0.64;
kpis.forEach((k, i) => {
  const col = i % 2, row = Math.floor(i / 2);
  const tx = X3 + PAD + col * (tw + 0.1), ty = CARD_Y + 3.4 + row * (th + 0.06);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { objectName: `KPI tile ${i + 1}`, x: tx, y: ty, w: tw, h: th, rectRadius: 0.06, fill: { color: C.background2 }, line: { color: C.background2 } });
  s.addText(k[0], { objectName: `KPI value ${i + 1}`, isTextBox: true, x: tx + 0.1, y: ty + 0.04, w: tw - 0.15, h: 0.32, fontSize: 18, bold: true, color: C.accent6, margin: 0, valign: "middle" });
  s.addText(k[1], { objectName: `KPI label ${i + 1}`, isTextBox: true, x: tx + 0.1, y: ty + 0.36, w: tw - 0.12, h: 0.26, fontSize: 10, color: C.text1, margin: 0, valign: "top" });
});

// speaker notes = the 2-minute script
s.addNotes(fs.readFileSync(path.join(__dirname, "script.txt"), "utf8"));

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();

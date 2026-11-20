// Eurogrip Equa: Round 1 one-slide summary, engineering style.
// White page, one navy, one orange accent, thin rules; the figure is generated from our FEA geometry (tools/slide_figure.py).
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");
const A = (p) => path.join(__dirname, p);
const OUTFILE = process.argv[2] || "Eurogrip_Equa_Slide.pptx";

const THEME = {
  name: "Equa Engineering", headFontFace: "Segoe UI Semibold", bodyFontFace: "Segoe UI",
  colors: { dk1: "1F2328", lt1: "FFFFFF", dk2: "6B7280", lt2: "F3F4F6", accent1: "12355B", accent2: "D9480F",
            accent3: "3B3F45", accent4: "9CA3AF", accent5: "E5E7EB", accent6: "F7F8FA", hlink: "12355B", folHlink: "6B7280" },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Eurogrip Equa: Round 1 summary";
const C = pres.SchemeColor;
const INK = C.text1, GREY = C.text2, NAVY = C.accent1, ORANGE = C.accent2, RULE = C.accent5, PANEL = C.accent6;
const img = (p) => "image/png;base64," + fs.readFileSync(A(p)).toString("base64");

pres.defineSlideMaster({
  title: "ENG",
  background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "eyebrow", type: "body", x: 0.45, y: 0.3, w: 8, h: 0.24, fontSize: 9.5, bold: true, color: GREY, charSpacing: 1.5, margin: 0, valign: "middle", align: "left" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.45, y: 0.52, w: 8.5, h: 0.6, fontSize: 30, color: NAVY, margin: 0, valign: "middle", align: "left" }, text: "" } },
    { placeholder: { options: { name: "subtitle", type: "body", x: 0.45, y: 1.1, w: 9.4, h: 0.34, fontSize: 14, color: INK, margin: 0, valign: "middle", align: "left" }, text: "" } },
  ],
});
pres.addSection({ title: "Round 1" });
const s = pres.addSlide({ masterName: "ENG", sectionTitle: "Round 1" });
s.addText("TORQ CHALLENGE 4.0, CASE STUDY 2", { placeholder: "eyebrow" });
s.addText("Eurogrip Equa", { placeholder: "title" });
s.addText("An EV tyre the scooter's own motor can read: identity, wear, grip. No electronics inside.", { placeholder: "subtitle" });

const T = (text, o) => s.addText(text, { isTextBox: true, margin: 0, valign: "top", fontFace: "Segoe UI", ...o });
const rule = (x, y, w, h, color = RULE) => s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color }, line: { color, width: 0 } });
const head = (n, t, x, y, w) => {
  T([{ text: n + "  ", options: { color: ORANGE, bold: true } }, { text: t, options: { color: NAVY, bold: true } }],
    { x, y, w, h: 0.26, fontSize: 11, charSpacing: 1.2, valign: "middle" });
  rule(x, y + 0.32, w, 0.012, NAVY);
};
const badge = (x, y, n, color) => {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.24, h: 0.24, fill: { color }, line: { color, width: 0 } });
  T(String(n), { x, y, w: 0.24, h: 0.24, fontSize: 9, bold: true, color: "FFFFFF", align: "center", valign: "middle" });
};

// spec line, top right
T([{ text: "90/90-12  58J  tubeless\n", options: { bold: true, color: INK } }, { text: "rear tyre, 2.0 bar", options: { color: GREY } }],
  { x: 9.9, y: 0.58, w: 2.98, h: 0.5, fontSize: 10.5, align: "right" });
rule(0.45, 1.6, 12.43, 0.02, NAVY);

// ---------------- 01 problem
{
  const x = 0.45, w = 2.95, y = 1.82;
  head("01", "THE PROBLEM", x, y, w);
  const items = [["Two-way torque", "launch and regen"], ["Wet-paint regen", "locks the rear"],
                 ["Hub-motor heat", "rim near 75 °C"], ["Battery mass", "needs LI 58"]];
  let yy = y + 0.5;
  for (const [b, d] of items) {
    rule(x, yy + 0.07, 0.06, 0.32, ORANGE);
    T([{ text: b + "\n", options: { bold: true, color: INK } }, { text: d, options: { color: GREY } }], { x: x + 0.18, y: yy, w: w - 0.18, h: 0.6, fontSize: 12.5 });
    yy += 0.92;
  }
}
s.addShape(pres.shapes.LINE, { x: 3.62, y: 1.85, w: 0, h: 4.25, line: { color: "E5E7EB", width: 0.75 } });

// ---------------- 02 what we designed
{
  const x = 3.85, w = 5.75, y = 1.82;
  head("02", "WHAT WE DESIGNED", x, y, w);
  const fw = w, fh = fw * 2.55 / 6.2;
  s.addImage({ data: img("slide_assets/tech_figure.png"), x, y: y + 0.42, w: fw, h: fh, altText: "Tyre cross-section and unrolled tread with the Signature code" });
  const feats = [[1, NAVY, "CoolCore", "silica, half rice husk"], [2, NAVY, "Balance Tread", "equal grip both ways"],
                 [3, ORANGE, "Spine", "aramid breaker"], [4, NAVY, "Signature", "tread code: ID and wear"]];
  feats.forEach(([n, c, name, d], i) => {
    const cx = x + (i % 2) * (w / 2), cy = y + 0.48 + fh + Math.floor(i / 2) * 0.34;
    badge(cx, cy + 0.02, n, c);
    T([{ text: name + "  ", options: { bold: true, color: INK } }, { text: d, options: { color: GREY } }], { x: cx + 0.32, y: cy, w: w / 2 - 0.35, h: 0.28, fontSize: 10.5, valign: "middle" });
  });
  // Equa Sense flow (software on the scooter's motor controller)
  const fy = y + 0.48 + fh + 0.72;
  s.addShape(pres.shapes.RECTANGLE, { x, y: fy, w, h: 0.86, fill: { color: PANEL }, line: { color: "E5E7EB", width: 0.75 } });
  T([{ text: "Equa Sense", options: { bold: true, color: NAVY } }, { text: "   software on the motor controller", options: { color: GREY } }],
    { x: x + 0.15, y: fy + 0.07, w: w - 0.3, h: 0.24, fontSize: 10.5, valign: "middle" });
  T([{ text: "Signature  ", options: { bold: true, color: INK } }, { text: "reads tyre ID, wear, fakes", options: { color: INK } }],
    { x: x + 0.15, y: fy + 0.33, w: w - 0.3, h: 0.24, fontSize: 10.5, valign: "middle" });
  T([{ text: "Feel  ", options: { bold: true, color: INK } }, { text: "measures grip before braking, then caps regen", options: { color: INK } }],
    { x: x + 0.15, y: fy + 0.58, w: w - 0.3, h: 0.24, fontSize: 10.5, valign: "middle" });
}
s.addShape(pres.shapes.LINE, { x: 9.78, y: 1.85, w: 0, h: 4.25, line: { color: "E5E7EB", width: 0.75 } });

// ---------------- 03 results
{
  const x = 9.98, w = 2.9, y = 1.82;
  head("03", "RESULTS", x, y, w);
  const rows = [["Rolling resistance", "−18 %", "FEA, up to −33 %"], ["Crown temperature", "−7 °C", "ANSYS thermal"],
                ["Load index", "54 → 58", "ANSYS load case"], ["Wet-regen slip", "7.7 → 2.0 %", "vehicle simulation"],
                ["Wrong tyre IDs", "0", "decoder test"], ["Ex-factory cost", "₹930", "+13 %, existing plant"]];
  let yy = y + 0.48;
  rows.forEach(([m, v, e], i) => {
    T(m, { x, y: yy, w: 1.45, h: 0.3, fontSize: 10.5, color: INK, valign: "middle" });
    T(v, { x: x + 1.45, y: yy - 0.02, w: w - 1.45, h: 0.34, fontSize: 15, bold: true, color: i === 3 ? ORANGE : NAVY, align: "right", valign: "middle" });
    T(e, { x, y: yy + 0.31, w, h: 0.22, fontSize: 8.5, color: GREY, valign: "middle" });
    if (i < rows.length - 1) rule(x, yy + 0.6, w, 0.008);
    yy += 0.68;
  });
}

// ---------------- 04 delivered / plant / next (bottom band)
{
  const y = 6.36, h = 0.74;
  s.addShape(pres.shapes.RECTANGLE, { x: 0.45, y, w: 12.43, h, fill: { color: PANEL }, line: { color: "E5E7EB", width: 0.75 } });
  const cols = [
    [0.62, 5.2, "04  DELIVERED", "Full-tyre ANSYS FEA, verified firmware, rig and Signature Clip designs, Equa app"],
    [6.0, 3.55, "PLANT AND STANDARDS", "Existing lines, new molds only\nECE R75, FMVSS 119, IS 15627"],
    [9.75, 3.0, "NEXT", "Build Equa Lab, test compounds, pilot mold"],
  ];
  cols.forEach(([x, w, hd, body]) => {
    T([{ text: hd + "\n", options: { bold: true, color: hd.startsWith("04") ? NAVY : NAVY, charSpacing: 1 } }, { text: body, options: { color: INK } }],
      { x, y: y + 0.1, w, h: h - 0.15, fontSize: 10.5, valign: "top" });
  });
}

s.addNotes(fs.readFileSync(A("Video_Script_Equa.txt"), "utf8"));
(async () => {
  await pres.writeFile({ fileName: OUTFILE });
  console.log("wrote", OUTFILE);
})();

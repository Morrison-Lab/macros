// Typeset every symbol in data/symbols-all.csv with mathjax-full and exit 1
// if MathJax rejects any (macros#407). No browser: mathjax-full runs in node.
// Usage: node tools/check_symbols_mathjax.js macros.json symbols.json [failures.json]
// The two JSON files come from tools/check_symbols_mathjax.py.
// With a third path, tools/check_consumer_math.py reads the rejections there
// as {index: message}, and only a control that does not fail exits 1. An
// entry of symbols.json is then a [TeX, is display] pair.
const fs = require("fs");
const { mathjax } = require("mathjax-full/js/mathjax.js");
const { TeX } = require("mathjax-full/js/input/tex.js");
const { SVG } = require("mathjax-full/js/output/svg.js");
const { liteAdaptor } = require("mathjax-full/js/adaptors/liteAdaptor.js");
const { RegisterHTMLHandler } = require("mathjax-full/js/handlers/html.js");
const { STATE } = require("mathjax-full/js/core/MathItem.js");
const { AllPackages } = require("mathjax-full/js/input/tex/AllPackages.js");

const macros = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const symbols = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const report = process.argv[4];
const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
// MathJax prints an undefined macro as text unless noundefined is off, and
// the format error handler below makes every error throw.
const packages = AllPackages.filter((p) => p !== "noundefined" && p !== "autoload");
const tex = new TeX({
  packages,
  macros,
  formatError: (jax, err) => {
    throw err;
  },
});
const doc = mathjax.document("", {
  InputJax: tex,
  OutputJax: new SVG({ fontCache: "none" }),
});

// Controls that must fail, so a run that rejects nothing cannot pass by
// failing to detect anything.
const controls = ["\\definitelyundefinedmacro{a}", "\\frac{a}"];
const bad = [];
for (const c of controls) {
  try {
    doc.convert(c, { display: false });
    bad.push(["CONTROL DID NOT FAIL", c]);
  } catch (e) {
    // expected
  }
}
const failures = {};
symbols.forEach((entry, i) => {
  const [s, display] = Array.isArray(entry) ? entry : [entry, false];
  try {
    // Stopping before the output step is enough to find a TeX error.
    doc.convert(s, report ? { display, end: STATE.CONVERT } : { display });
  } catch (e) {
    const message = String(e.message).slice(0, 120);
    if (report) failures[i] = message;
    else bad.push([s, message]);
  }
});
if (report) fs.writeFileSync(report, JSON.stringify(failures));
console.log(`typeset ${symbols.length} symbols; ${bad.length} failures`);
for (const [s, msg] of bad) console.log(`  ${s}: ${msg}`);
process.exit(bad.length ? 1 : 0);

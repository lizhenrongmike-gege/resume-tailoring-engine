const assert = require("assert");

const branchTemplate = require("../scripts/resume_template");
const rootTemplate = require("../../../scripts/resume_template");
const { profile } = branchTemplate;

assert.strictEqual(
  branchTemplate.profile,
  rootTemplate.profile,
  "batch-context-architecture must use the root resume_template.js profile",
);
assert.strictEqual(
  branchTemplate.buildDocument,
  rootTemplate.buildDocument,
  "batch-context-architecture must render DOCX files through the root resume_template.js buildDocument",
);
assert.strictEqual(
  branchTemplate.estimatePageFill,
  rootTemplate.estimatePageFill,
  "batch-context-architecture must use the root resume_template.js page-fill estimator",
);

for (const [name, spacing] of Object.entries(profile.spacing)) {
  assert.strictEqual(
    spacing.line,
    240,
    `${name} line spacing should be 240 twips for Word single spacing`,
  );
}

console.log("resume_template spacing uses Word single-spacing (240)");

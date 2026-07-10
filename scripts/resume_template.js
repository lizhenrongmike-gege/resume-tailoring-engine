"use strict";

// Batch-context architecture uses the root-level formatter as the single
// rendering source of truth. Keep this shim small so formatting changes are
// made only in ../../scripts/resume_template.js at the main workspace root.
module.exports = require("../../../scripts/resume_template");

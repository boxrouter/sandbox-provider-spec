// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

// The generator reads the package's single-file OpenAPI document, openapi.yaml, and writes types only: no runtime code.
// `OUTPUT_DIR` lets `npm run check-generated` write to a temporary directory.
export default {
  input: "../../openapi.yaml",
  output: {
    path: process.env.OUTPUT_DIR ?? "src/generated",
    clean: false,
    indexFile: false,
    fileName: { name: "openapi", suffix: null },
    // The package's own files carry an SPDX header in their first lines.
    // REUSE-IgnoreStart
    header: [
      "// SPDX-FileCopyrightText: BoxRouter, Inc.",
      "// SPDX-License-Identifier: Apache-2.0",
      "// This file is generated from openapi.yaml: run `npm run generate`, never edit it.",
    ],
    // REUSE-IgnoreEnd
  },
  plugins: [{ name: "@hey-api/typescript", exportFromIndex: false }],
};

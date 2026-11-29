// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

// Regenerate the types into a temporary directory and fail when they differ from the committed file.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const temporary = mkdtempSync(join(tmpdir(), "sps-generated-"));
try {
  execFileSync("npx", ["--no-install", "openapi-ts", "-f", "openapi-ts.config.mjs"], {
    cwd: root,
    env: { ...process.env, OUTPUT_DIR: temporary },
    stdio: ["ignore", "ignore", "inherit"],
  });
  const fresh = readFileSync(join(temporary, "openapi.ts"), "utf8");
  const committed = readFileSync(join(root, "src/generated/openapi.ts"), "utf8");
  if (fresh !== committed) {
    console.error("src/generated/openapi.ts is out of date: run `npm run generate` and commit it.");
    process.exitCode = 1;
  } else {
    console.log("src/generated/openapi.ts is up to date.");
  }
} finally {
  rmSync(temporary, { recursive: true, force: true });
}

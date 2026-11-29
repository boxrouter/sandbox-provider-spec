// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

// Build the release tarball and check what it holds. The version is the spec's own (`pyproject.toml`),
// so the package is stamped on a copy and the checkout keeps `0.0.0`.
// Usage: npm run pack-release -- <output directory>
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const read = (path) => readFileSync(join(root, path), "utf8");

assert.ok(process.argv[2], "name an output directory");
const output = resolve(process.argv[2]);
const version = /^version = "([^"]+)"$/m.exec(read("../../pyproject.toml"))?.[1];
const manifest = JSON.parse(read("package.json"));

// Every public release is alpha: version 0.x, labelled in the description and at the top of the README.
assert.match(version ?? "", /^0\.\d+\.\d+$/, "a public release is 0.x");
assert.match(manifest.description, /\balpha\b/i, "the description says alpha");
assert.match(read("README.md").slice(0, 600), /^> \*\*Alpha\.\*\*/m, "the README opens with the alpha note");
// The README is the package's page on the registry, so a release must say how to install it from there.
assert.ok(read("README.md").includes(`\nnpm install ${manifest.name}\n`), "the README gives the registry install command");

const stage = mkdtempSync(join(tmpdir(), "sps-release-"));
try {
  rmSync(join(root, "dist"), { recursive: true, force: true });
  execFileSync("npm", ["run", "--silent", "build"], { cwd: root, stdio: "inherit" });
  cpSync(join(root, "dist"), join(stage, "dist"), { recursive: true });
  cpSync(join(root, "README.md"), join(stage, "README.md"));
  cpSync(join(root, "../../LICENSE"), join(stage, "LICENSE"));
  writeFileSync(join(stage, "package.json"), `${JSON.stringify({ ...manifest, version }, null, 2)}\n`);
  mkdirSync(output, { recursive: true });
  const packing = execFileSync("npm", ["pack", "--json", "--pack-destination", output], {
    cwd: stage,
    encoding: "utf8",
  });
  const [packed] = JSON.parse(packing);
  const files = packed.files.map((file) => file.path).sort();
  const allowed = /^(package\.json|README\.md|LICENSE|dist\/.+\.(js|d\.ts))$/;
  assert.deepEqual(files.filter((file) => !allowed.test(file)), [], "a file outside the allowlist");
  for (const file of ["LICENSE", "README.md", "dist/index.js", "dist/index.d.ts"]) {
    assert.ok(files.includes(file), `${file} is missing`);
  }
  console.log(files.join("\n"));
  console.log(`packed ${manifest.name}@${version} (${packed.integrity})`);
  console.log(join(output, packed.filename));
} finally {
  rmSync(stage, { recursive: true, force: true });
}

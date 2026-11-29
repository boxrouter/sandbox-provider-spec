// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

// A provider of a later 1.x minor may answer with a word that this version does not define (README,
// "Compatibility"), and the client passes it through. So this step, which `openapi-ts` runs on what
// it generated, opens every union that names a string: `'a' | 'b' | (string & {})` keeps the known
// words for completion and makes a `switch` handle others.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import ts from "typescript";

const OPEN = " | (string & {})";
const directory = process.argv[2];

for (const name of readdirSync(directory).filter((entry) => entry.endsWith(".ts"))) {
  const path = join(directory, name);
  let text = readFileSync(path, "utf8");
  const ends = [];
  const visit = (node) => {
    if (
      ts.isUnionTypeNode(node) &&
      node.types.some((type) => ts.isLiteralTypeNode(type) && ts.isStringLiteral(type.literal))
    ) {
      ends.push(node.end);
    }
    ts.forEachChild(node, visit);
  };
  visit(ts.createSourceFile(name, text, ts.ScriptTarget.Latest));
  for (const end of ends.sort((a, b) => b - a)) text = text.slice(0, end) + OPEN + text.slice(end);
  writeFileSync(path, text);
}

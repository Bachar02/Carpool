// Generates src/api/generated/schema.ts from ../contracts/openapi.yaml with openapi-typescript.
//
//   npm run gen:api               write the file
//   npm run gen:api -- --check    (alias: npm run gen:api:check) exit 1 if the committed file
//                                 differs from a fresh generation; writes nothing
//
// The generated file is never edited by hand. Line endings are normalized to LF before comparing,
// so a CRLF checkout on Windows does not cause a false drift report.
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import openapiTS, { astToString } from 'openapi-typescript';

const contractUrl = new URL('../../contracts/openapi.yaml', import.meta.url);
const outputUrl = new URL('../src/api/generated/schema.ts', import.meta.url);
const checkOnly = process.argv.slice(2).includes('--check');

const HEADER = `/**
 * GENERATED FILE - DO NOT EDIT.
 * Source: contracts/openapi.yaml (via openapi-typescript).
 * Regenerate with \`npm run gen:api\`; \`npm run gen:api -- --check\` detects drift.
 */

`;

/** @param {string} text */
const normalize = (text) => text.replace(/\r\n/g, '\n');

// defaultNonNullable: false keeps request fields with a `default` optional (e.g. additional_expenses,
// which fixture e26 omits). The contract has no defaults on response fields.
const ast = await openapiTS(contractUrl, { defaultNonNullable: false });
const generated = HEADER + normalize(astToString(ast));
const outputPath = fileURLToPath(outputUrl);

if (checkOnly) {
  /** @type {string | undefined} */
  let committed;
  try {
    committed = normalize(await readFile(outputUrl, 'utf8'));
  } catch {
    committed = undefined;
  }
  if (committed !== generated) {
    console.error(
      `gen:api check FAILED: ${outputPath} is missing or differs from contracts/openapi.yaml. ` +
        'Run `npm run gen:api` and commit the result.',
    );
    process.exit(1);
  }
  console.log(`gen:api check OK: ${outputPath} is up to date.`);
} else {
  await mkdir(new URL('.', outputUrl), { recursive: true });
  await writeFile(outputUrl, generated, 'utf8');
  console.log(`gen:api wrote ${outputPath}`);
}

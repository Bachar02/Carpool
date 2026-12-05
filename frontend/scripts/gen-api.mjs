// Generates src/api/generated/{schema,lookups,predictions}.ts from ../contracts/*.yaml with openapi-typescript.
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

const checkOnly = process.argv.slice(2).includes('--check');
const TARGETS = [
  { contract: 'openapi.yaml', output: 'schema.ts' },
  { contract: 'lookups.openapi.yaml', output: 'lookups.ts' },
  { contract: 'predictions.openapi.yaml', output: 'predictions.ts' },
];

/** @param {string} contract */
const header = (contract) => `/**
 * GENERATED FILE - DO NOT EDIT.
 * Source: contracts/${contract} (via openapi-typescript).
 * Regenerate with \`npm run gen:api\`; \`npm run gen:api -- --check\` detects drift.
 */

`;

/** @param {string} text */
const normalize = (text) => text.replace(/\r\n/g, '\n');

for (const target of TARGETS) {
  const contractUrl = new URL(`../../contracts/${target.contract}`, import.meta.url);
  const outputUrl = new URL(`../src/api/generated/${target.output}`, import.meta.url);
  const outputPath = fileURLToPath(outputUrl);
  // defaultNonNullable: false keeps request fields with a `default` optional (e.g.
  // additional_expenses, which fixture e26 omits). The contracts have no defaults on responses.
  const ast = await openapiTS(contractUrl, { defaultNonNullable: false });
  const generated = header(target.contract) + normalize(astToString(ast));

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
        `gen:api check FAILED: ${outputPath} is missing or differs from ` +
          `contracts/${target.contract}. Run \`npm run gen:api\` and commit the result.`,
      );
      process.exitCode = 1;
    } else {
      console.log(`gen:api check OK: ${outputPath} is up to date.`);
    }
  } else {
    await mkdir(new URL('.', outputUrl), { recursive: true });
    await writeFile(outputUrl, generated, 'utf8');
    console.log(`gen:api wrote ${outputPath}`);
  }
}

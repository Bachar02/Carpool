// Scans the production build output for traces of the fixture-backed mock API (review Q-91).
// Run after `npm run build` (part of `npm run check`). Exits 1 if any marker is found.
//
//   node scripts/check-dist.mjs [distDir]
import { readdir, readFile } from 'node:fs/promises';
import { join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

/** Strings that only the mock module or the contract fixtures contain. */
export const MOCK_MARKERS = [
  'MOCK:',
  'MOCK validation failure',
  'mockEvaluationApi',
  'contracts/fixtures',
  'mock_router',
  'expected_currencies_subset',
  '"synthetic"',
  'synthetic:',
];

/** @param {string} dir @returns {Promise<string[]>} */
async function listFiles(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const nested = await Promise.all(
    entries.map((entry) => {
      const path = join(dir, entry.name);
      return entry.isDirectory() ? listFiles(path) : Promise.resolve([path]);
    }),
  );
  return nested.flat();
}

/**
 * @param {string} distDir
 * @returns {Promise<{ file: string; marker: string }[]>}
 */
export async function findMockMarkers(distDir) {
  const findings = [];
  for (const file of await listFiles(distDir)) {
    const text = await readFile(file, 'utf8');
    for (const marker of MOCK_MARKERS) {
      if (text.includes(marker)) findings.push({ file: relative(distDir, file), marker });
    }
  }
  return findings;
}

const isMain =
  process.argv[1] !== undefined && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  const distDir = resolve(process.argv[2] ?? fileURLToPath(new URL('../dist', import.meta.url)));
  let findings;
  try {
    findings = await findMockMarkers(distDir);
  } catch (error) {
    console.error(
      `check-dist FAILED: cannot read ${distDir} (run \`npm run build\` first).`,
      error,
    );
    process.exit(1);
  }
  if (findings.length > 0) {
    for (const { file, marker } of findings) console.error(`  ${file}: contains "${marker}"`);
    console.error('check-dist FAILED: mock/fixture data found in the build output.');
    process.exit(1);
  }
  console.log(`check-dist OK: no mock or fixture markers in ${distDir}.`);
}

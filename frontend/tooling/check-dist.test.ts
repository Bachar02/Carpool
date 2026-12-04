// @vitest-environment node
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { findMockMarkers } from '../scripts/check-dist.mjs';

const dirs: string[] = [];
function distWith(files: Record<string, string>): string {
  const dir = mkdtempSync(join(tmpdir(), 'check-dist-'));
  dirs.push(dir);
  for (const [name, content] of Object.entries(files)) {
    mkdirSync(join(dir, name, '..'), { recursive: true });
    writeFileSync(join(dir, name), content);
  }
  return dir;
}
afterEach(() => {
  for (const dir of dirs.splice(0)) rmSync(dir, { recursive: true, force: true });
});

describe('check-dist (Q-91)', () => {
  it('accepts a clean bundle', async () => {
    const dir = distWith({ 'index.html': '<div id="root"></div>', 'assets/a.js': 'fetch("/api")' });
    expect(await findMockMarkers(dir)).toEqual([]);
  });

  it('flags mock and fixture markers', async () => {
    const dir = distWith({
      'assets/mockEvaluationApi-x.js': 'const t="MOCK: no contract fixture";',
      'assets/b.js': '{"id":"E1","synthetic":true,"provider_id":"mock_router"}',
    });
    const markers = (await findMockMarkers(dir)).map((finding) => finding.marker);
    expect(markers).toEqual(expect.arrayContaining(['MOCK:', '"synthetic"', 'mock_router']));
  });
});

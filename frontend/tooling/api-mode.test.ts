// @vitest-environment node
import { fileURLToPath } from 'node:url';
import { build } from 'vite';
import { afterEach, describe, expect, it } from 'vitest';
import { resolveApiMode } from './api-mode';

const configFile = fileURLToPath(new URL('../vite.config.ts', import.meta.url));
const BUILD_MODES = ['production', 'staging', 'mock', 'development', 'test'];

describe('resolveApiMode (Q-91)', () => {
  it('defaults to http, and to mock only for `--mode mock` while serving', () => {
    expect(resolveApiMode({ requested: undefined, mode: 'development', command: 'serve' })).toBe(
      'http',
    );
    expect(resolveApiMode({ requested: undefined, mode: 'mock', command: 'serve' })).toBe('mock');
    expect(resolveApiMode({ requested: 'mock', mode: 'test', command: 'serve' })).toBe('mock');
  });

  it.each(BUILD_MODES)('rejects mock for a build in mode "%s"', (mode) => {
    expect(() => resolveApiMode({ requested: 'mock', mode, command: 'build' })).toThrow(
      /not allowed in any build/,
    );
  });

  it('rejects the implicit mock of `vite build --mode mock`', () => {
    expect(() => resolveApiMode({ requested: undefined, mode: 'mock', command: 'build' })).toThrow(
      /not allowed in any build/,
    );
  });

  it('allows http builds and rejects unknown values', () => {
    expect(resolveApiMode({ requested: 'http', mode: 'staging', command: 'build' })).toBe('http');
    expect(() =>
      resolveApiMode({ requested: 'fake', mode: 'production', command: 'serve' }),
    ).toThrow(/must be one of http, mock/);
  });
});

describe('vite build with VITE_API_MODE=mock (real Vite config)', () => {
  const previous = process.env['VITE_API_MODE'];
  afterEach(() => {
    if (previous === undefined) delete process.env['VITE_API_MODE'];
    else process.env['VITE_API_MODE'] = previous;
  });

  it.each(BUILD_MODES)('fails in mode "%s" before writing anything', async (mode) => {
    process.env['VITE_API_MODE'] = 'mock';
    await expect(
      build({ configFile, mode, logLevel: 'silent', build: { write: false } }),
    ).rejects.toThrow(/not allowed in any build/);
  });
});

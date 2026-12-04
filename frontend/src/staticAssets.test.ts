// Security/privacy checks on the static entry points (ADR-0005, ADR-0007).
import { readFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const root = process.cwd();
const indexHtml = readFileSync(resolve(root, 'index.html'), 'utf8');

describe('index.html', () => {
  it('has no inline scripts (CSP script-src self)', () => {
    const scripts = [...indexHtml.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)];
    expect(scripts.length).toBeGreaterThan(0);
    for (const [, attributes = '', body = ''] of scripts) {
      expect(attributes).toMatch(/\bsrc="\/[^"]+"/);
      expect(body.trim()).toBe('');
    }
    expect(indexHtml).not.toMatch(/\son[a-z]+\s*=/i);
    expect(indexHtml).not.toMatch(/<style\b/i);
    expect(indexHtml).not.toMatch(/\sstyle\s*=/i);
  });

  it('loads no third-party resources (no CDNs, fonts or analytics)', () => {
    const withoutComments = indexHtml.replace(/<!--[\s\S]*?-->/g, '');
    expect(withoutComments).not.toMatch(/(?:https?:)?\/\/[a-z0-9.-]+\.[a-z]{2,}/i);
  });

  it('declares lang, dir, the manifest and a viewport', () => {
    expect(indexHtml).toMatch(/<html lang="en" dir="ltr">/);
    expect(indexHtml).toMatch(/<link rel="manifest" href="\/manifest.webmanifest" \/>/);
    expect(indexHtml).toMatch(/name="viewport"/);
  });
});

describe('manifest.webmanifest', () => {
  const manifest = JSON.parse(
    readFileSync(resolve(root, 'public/manifest.webmanifest'), 'utf8'),
  ) as {
    name: string;
    short_name: string;
    start_url: string;
    display: string;
    icons: { src: string; sizes: string; type: string; purpose: string }[];
  };

  it('has the fields required for an installable PWA', () => {
    expect(manifest.name).toBeTruthy();
    expect(manifest.short_name).toBeTruthy();
    expect(manifest.start_url).toBe('/');
    expect(manifest.display).toBe('standalone');
    expect(manifest.icons.length).toBeGreaterThan(0);
  });

  it('references existing, clearly named placeholder icons', () => {
    for (const icon of manifest.icons) {
      expect(icon.src).toMatch(/^\/icons\/placeholder-/);
      expect(existsSync(resolve(root, 'public', icon.src.slice(1)))).toBe(true);
    }
  });
});

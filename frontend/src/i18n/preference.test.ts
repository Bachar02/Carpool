import { describe, expect, it, vi } from 'vitest';
import { LOCALE_STORAGE_KEY, initialLocale, rememberLocale } from './preference';

const store = (value: string | null) => ({ getItem: () => value });

describe('language preference', () => {
  it('takes the URL parameter, then the saved choice, then the browser languages', () => {
    expect(initialLocale('?lang=ar', store('fr'), ['en'])).toBe('ar');
    expect(initialLocale('?lang=xx', store('fr'), ['en'])).toBe('fr');
    expect(initialLocale('', store(null), ['fr-TN', 'en'])).toBe('fr');
    expect(initialLocale('', store('de'), ['ar-TN'])).toBe('ar');
    expect(initialLocale('', null, ['de-DE'])).toBe('en');
  });

  it('survives blocked storage', () => {
    const blocked = {
      getItem: () => {
        throw new Error('SecurityError');
      },
      setItem: () => {
        throw new Error('SecurityError');
      },
    };
    expect(initialLocale('', blocked, ['fr'])).toBe('fr');
    expect(() => {
      rememberLocale('ar', blocked, { href: 'http://x.test/' }, () => undefined);
    }).not.toThrow();
  });

  it('saves the choice and updates a lang parameter already in the URL only', () => {
    const setItem = vi.fn();
    const replace = vi.fn();
    rememberLocale('ar', { setItem }, { href: 'http://x.test/?lang=fr&a=1' }, replace);
    expect(setItem).toHaveBeenCalledWith(LOCALE_STORAGE_KEY, 'ar');
    expect(replace).toHaveBeenCalledWith('http://x.test/?lang=ar&a=1');
    replace.mockClear();
    rememberLocale('fr', { setItem }, { href: 'http://x.test/' }, replace);
    expect(replace).not.toHaveBeenCalled();
  });
});

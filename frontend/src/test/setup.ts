import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach, vi } from 'vitest';

// No test needs WebGL or the network: the lazy map is replaced by a stub everywhere
// (RouteMap.test.tsx restores the real component against a stubbed MapLibre).
vi.mock('../features/journey/RouteMap', () => ({ default: () => null }));

afterEach(() => {
  cleanup();
});

import { describe, expect, it, vi } from 'vitest';
import { ROUTES } from '../../test/lookups';
import { renderWithIntl } from '../../test/render';
import RouteMap from './RouteMap';

const created = vi.hoisted(() => ({
  maps: [] as { options: Record<string, unknown>; controls: [string, string | undefined][] }[],
}));

vi.unmock('./RouteMap');
vi.mock('maplibre-gl', () => {
  class FakeMap {
    controls: [string, string | undefined][] = [];
    constructor(readonly options: Record<string, unknown>) {
      created.maps.push(this);
    }
    addControl(control: { kind: string }, position?: string) {
      this.controls.push([control.kind, position]);
      return this;
    }
    on() {
      return this;
    }
    remove() {
      return undefined;
    }
  }
  class Bounds {
    extend() {
      return this;
    }
  }
  return {
    Map: FakeMap,
    LngLatBounds: Bounds,
    Marker: class {
      addTo() {
        return this;
      }
    },
    NavigationControl: class {
      kind = 'navigation';
    },
    AttributionControl: class {
      kind = 'attribution';
    },
    setWorkerUrl: () => undefined,
  };
});
vi.mock('maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url', () => ({ default: '/worker.js' }));

describe('RouteMap reading direction', () => {
  it.each([
    ['en', 'top-right', 'bottom-right'],
    ['ar', 'top-left', 'bottom-left'],
  ])('%s: controls on the inline-end side, with catalogue strings', (locale, nav, credits) => {
    created.maps.length = 0;
    renderWithIntl(<RouteMap routes={ROUTES} selectedId="r1" />, locale);
    const map = created.maps.at(-1);
    expect(map?.controls).toEqual([
      ['navigation', nav],
      ['attribution', credits],
    ]);
    expect(map?.options['attributionControl']).toBe(false);
    const strings = map?.options['locale'] as Record<string, string>;
    expect(Object.keys(strings)).toContain('NavigationControl.ZoomIn');
    expect(Object.values(strings).every((text) => text.length > 0)).toBe(true);
  });
});

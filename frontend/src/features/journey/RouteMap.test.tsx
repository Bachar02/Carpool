import { screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ROUTES } from '../../test/lookups';
import { renderWithIntl } from '../../test/render';
import RouteMap from './RouteMap';

vi.unmock('./RouteMap');
vi.mock('maplibre-gl', () => {
  function Unavailable() {
    throw new Error('no WebGL');
  }
  class Bounds {
    extend() {
      return this;
    }
  }
  return {
    Map: Unavailable,
    LngLatBounds: Bounds,
    Marker: Unavailable,
    NavigationControl: Unavailable,
    AttributionControl: Unavailable,
    setWorkerUrl: () => undefined,
  };
});
vi.mock('maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url', () => ({ default: '/worker.js' }));

describe('RouteMap without WebGL', () => {
  it('says the map cannot be shown instead of crashing', async () => {
    renderWithIntl(<RouteMap routes={ROUTES} selectedId="r1" />);
    expect(await screen.findByRole('status')).toHaveTextContent('The map can’t be shown');
  });
});

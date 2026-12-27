// Loaded lazily (React.lazy in RouteStep): MapLibre and its CSS are downloaded only once there is
// a route to draw. Tiles and style come from OpenFreeMap, fetched by the browser (ADR-0010 §4).
import {
  AttributionControl,
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  setWorkerUrl,
} from 'maplibre-gl';
import type { GeoJSONSource } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
// The worker is bundled as a same-origin asset; MapLibre cannot locate it after bundling.
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { useEffect, useMemo, useRef, useState } from 'react';
import { FormattedMessage, useIntl } from 'react-intl';
import type { Route } from '../../api/lookups';
import { getTextDirection } from '../../i18n/locales';

export const MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty';
const SOURCE_ID = 'routes';

function lineData(routes: readonly Route[], selectedId: string) {
  return {
    type: 'FeatureCollection' as const,
    features: routes.map((route) => ({
      type: 'Feature' as const,
      properties: { id: route.id, selected: route.id === selectedId },
      geometry: { type: 'LineString' as const, coordinates: route.geometry },
    })),
  };
}

function boundsOf(routes: readonly Route[]): LngLatBounds {
  const bounds = new LngLatBounds();
  for (const route of routes) {
    for (const [lon, lat] of route.geometry) {
      if (lon !== undefined && lat !== undefined) bounds.extend([lon, lat]);
    }
  }
  return bounds;
}

function addMarker(map: MapLibreMap, point: number[] | undefined, className: string) {
  const [lon, lat] = point ?? [];
  if (lon === undefined || lat === undefined) return;
  const element = document.createElement('div');
  element.className = `map-pin ${className}`;
  new Marker({ element }).setLngLat([lon, lat]).addTo(map);
}

export default function RouteMap({
  routes,
  selectedId,
}: {
  routes: readonly Route[];
  selectedId: string;
}) {
  const intl = useIntl();
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const selectedRef = useRef(selectedId);
  const [failed, setFailed] = useState(false);
  const label = intl.formatMessage({ id: 'map.label' });
  const rtl = getTextDirection(intl.locale) === 'rtl';
  // MapLibre's own UI strings, from the catalogue. A change of language rebuilds the map.
  const mapLocale = useMemo(
    () => ({
      'NavigationControl.ZoomIn': intl.formatMessage({ id: 'map.control.zoomIn' }),
      'NavigationControl.ZoomOut': intl.formatMessage({ id: 'map.control.zoomOut' }),
      'AttributionControl.ToggleAttribution': intl.formatMessage({ id: 'map.control.attribution' }),
      'AttributionControl.MapFeedback': intl.formatMessage({ id: 'map.control.feedback' }),
      'Map.Title': label,
      'Marker.Title': intl.formatMessage({ id: 'map.control.marker' }),
      'CooperativeGesturesHandler.WindowsHelpText': intl.formatMessage({
        id: 'map.gesture.windows',
      }),
      'CooperativeGesturesHandler.MacHelpText': intl.formatMessage({ id: 'map.gesture.mac' }),
      'CooperativeGesturesHandler.MobileHelpText': intl.formatMessage({ id: 'map.gesture.mobile' }),
    }),
    [intl, label],
  );

  useEffect(() => {
    const container = containerRef.current;
    if (container === null) return;
    let map: MapLibreMap;
    try {
      setWorkerUrl(workerUrl);
      map = new MapLibreMap({
        container,
        style: MAP_STYLE_URL,
        bounds: boundsOf(routes),
        // More room below: the credit takes up to two lines there on a narrow screen.
        fitBoundsOptions: { padding: { top: 40, right: 40, bottom: 72, left: 40 } },
        // Placed explicitly below so that it follows the reading direction.
        attributionControl: false,
        locale: mapLocale,
        // One finger scrolls the page; two fingers move the map.
        cooperativeGestures: true,
        dragRotate: false,
        pitchWithRotate: false,
      });
    } catch {
      // No WebGL (or the library failed): the route cards carry the same information.
      queueMicrotask(() => {
        setFailed(true);
      });
      return;
    }
    let loaded = false;
    // Controls sit on the inline-end side: right in left-to-right pages, left in right-to-left.
    map.addControl(new NavigationControl({ showCompass: false }), rtl ? 'top-left' : 'top-right');
    map.addControl(
      new AttributionControl({ compact: false }),
      rtl ? 'bottom-left' : 'bottom-right',
    );
    map.on('error', () => {
      // A missing tile after loading is not fatal; failing to load the style is.
      if (!loaded) setFailed(true);
    });
    map.on('load', () => {
      loaded = true;
      mapRef.current = map;
      map.addSource(SOURCE_ID, { type: 'geojson', data: lineData(routes, selectedRef.current) });
      const layout = { 'line-cap': 'round', 'line-join': 'round' } as const;
      map.addLayer({
        id: 'route-other',
        type: 'line',
        source: SOURCE_ID,
        filter: ['!', ['get', 'selected']],
        layout,
        paint: { 'line-color': '#6b7480', 'line-width': 4, 'line-opacity': 0.75 },
      });
      map.addLayer({
        id: 'route-casing',
        type: 'line',
        source: SOURCE_ID,
        filter: ['get', 'selected'],
        layout,
        paint: { 'line-color': '#ffffff', 'line-width': 9 },
      });
      map.addLayer({
        id: 'route-selected',
        type: 'line',
        source: SOURCE_ID,
        filter: ['get', 'selected'],
        layout,
        paint: { 'line-color': '#0b57b0', 'line-width': 5 },
      });
      addMarker(map, routes[0]?.geometry[0], 'map-pin--origin');
      addMarker(map, routes[0]?.geometry.at(-1), 'map-pin--destination');
    });
    return () => {
      mapRef.current = null;
      map.remove();
    };
  }, [routes, rtl, mapLocale]);

  useEffect(() => {
    selectedRef.current = selectedId;
    const source = mapRef.current?.getSource<GeoJSONSource>(SOURCE_ID);
    void source?.setData(lineData(routes, selectedId));
  }, [routes, selectedId]);

  return (
    <div className="map">
      {failed ? (
        <p className="map__fallback" role="status">
          <FormattedMessage id="map.unavailable" />
        </p>
      ) : null}
      {/* No role here: MapLibre makes its canvas the labelled region ('Map.Title' above). */}
      <div ref={containerRef} className="map__canvas" hidden={failed} />
    </div>
  );
}

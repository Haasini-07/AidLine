import { useEffect, useRef, useState } from 'react';
import mapboxgl from 'mapbox-gl';
import 'mapbox-gl/dist/mapbox-gl.css';
import type { AccessConstraint, Incident, ControlCentre } from '../types';

type Props = {
  incidents?: Incident[];
  constraints?: AccessConstraint[];
  centres?: ControlCentre[];
  routeGeometry?: [number, number][];
  focus?: { lat: number; lon: number } | null;
  compact?: boolean;
  className?: string;
};

export default function OperationsMap({ incidents = [], constraints = [], centres = [], routeGeometry, focus, compact = false, className = '' }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const markersRef = useRef<mapboxgl.Marker[]>([]);
  const [initError, setInitError] = useState('');
  const token = String(import.meta.env.VITE_MAPBOX_TOKEN || '').trim();
  // Browser Mapbox GL tokens are public tokens and normally begin with pk.
  // A Mapillary token (MLY|...) or MapTiler key is NOT interchangeable.
  const tokenValid = token.startsWith('pk.');

  useEffect(() => {
    if (!host.current || !tokenValid || initError) return;
    try {
      mapboxgl.accessToken = token;
      const points: [number, number][] = [
        ...incidents.filter(i => i.latitude != null && i.longitude != null).map(i => [i.longitude!, i.latitude!] as [number, number]),
        ...constraints.filter(c => c.latitude != null && c.longitude != null).map(c => [c.longitude!, c.latitude!] as [number, number]),
      ];
      const center: [number, number] = focus ? [focus.lon, focus.lat] : (points[0] || [80.2707, 13.0827]);
      const map = new mapboxgl.Map({ container: host.current, style: 'mapbox://styles/mapbox/light-v11', center, zoom: focus ? 13.5 : 10.5, attributionControl: false });
      map.addControl(new mapboxgl.NavigationControl({ showCompass: false }), 'top-right');
      mapRef.current = map;

      const add = (lon: number, lat: number, kind: string, title: string, body: string) => {
        const el = document.createElement('button');
        el.className = `aid-map-marker ${kind}`;
        el.setAttribute('aria-label', title);
        const marker = new mapboxgl.Marker({ element: el })
          .setLngLat([lon, lat])
          .setPopup(new mapboxgl.Popup({ offset: 18, closeButton: false }).setHTML(`<div class="aid-map-popup"><b>${esc(title)}</b><span>${esc(body)}</span></div>`))
          .addTo(map);
        markersRef.current.push(marker);
      };
      incidents.forEach(i => { if (i.latitude != null && i.longitude != null) add(i.longitude, i.latitude, 'incident', i.id, `${i.emergency_type} · ${i.status.replaceAll('_', ' ')}`); });
      constraints.forEach(c => { if (c.latitude != null && c.longitude != null) add(c.longitude, c.latitude, c.status.toLowerCase(), c.road, `${c.status} · ${c.evidence_state}`); });
      centres.forEach(c => { if (c.latitude != null && c.longitude != null) add(c.longitude, c.latitude, 'centre', c.id, `${c.status} · load ${c.load}`); });

      map.on('load', () => {
        if (routeGeometry && routeGeometry.length > 1 && !map.getSource('aid-route')) {
          map.addSource('aid-route', { type: 'geojson', data: { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: routeGeometry.map(([lat, lon]) => [lon, lat]) } } });
          map.addLayer({ id: 'aid-route-line', type: 'line', source: 'aid-route', paint: { 'line-color': '#0B7773', 'line-width': 4, 'line-opacity': 0.85 } });
        }
      });

      return () => { markersRef.current.forEach(m => m.remove()); markersRef.current = []; map.remove(); mapRef.current = null; };
    } catch (e) {
      setInitError(e instanceof Error ? e.message : 'Map initialization failed');
    }
  }, [token, tokenValid, initError, JSON.stringify(incidents), JSON.stringify(constraints), JSON.stringify(centres), JSON.stringify(routeGeometry), focus?.lat, focus?.lon]);

  if (!token) return <MapFallback compact={compact} className={className} message="Add VITE_MAPBOX_TOKEN to frontend/.env. The emergency workflow still works without maps." />;
  if (!tokenValid) return <MapFallback compact={compact} className={className} message="VITE_MAPBOX_TOKEN is not a Mapbox public browser token. Use a Mapbox token beginning with pk. — do not paste a Mapillary MLY| token or MapTiler key here." />;
  if (initError) return <MapFallback compact={compact} className={className} message={`Map could not start (${initError}). Incident, victim and responder updates remain available.`} />;
  return <div className={`operationsMap ${compact ? 'compact' : ''} ${className}`} ref={host} />;
}

function MapFallback({ compact, className, message }: { compact: boolean; className: string; message: string }) {
  return <div className={`mapFallback ${compact ? 'compact' : ''} ${className}`}><div><b>Operational map unavailable</b><span>{message}</span></div></div>;
}

function esc(s: string) { return s.replace(/[&<>'"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[c]!)); }

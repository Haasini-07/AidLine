export type GeocodeSuggestion = {
  id: string;
  placeName: string;
  text: string;
  lat: number;
  lon: number;
  context?: string;
};

/** Mapbox Geocoding v6 autocomplete. Deliberately waits for 3+ characters
 * in the UI so every keystroke does not become a billed API request. */
export async function searchPlaces(query: string, opts?: { proximity?: [number, number] }): Promise<GeocodeSuggestion[]> {
  const token = import.meta.env.VITE_MAPBOX_TOKEN as string | undefined;
  const q = query.trim();
  if (!token?.trim().startsWith('pk.') || q.length < 3) return [];
  const params = new URLSearchParams({
    access_token: token,
    q,
    autocomplete: 'true',
    limit: '6',
    country: 'IN',
    language: 'en',
    format: 'v5',
  });
  if (opts?.proximity) params.set('proximity', `${opts.proximity[1]},${opts.proximity[0]}`);
  try {
    const res = await fetch(`https://api.mapbox.com/search/geocode/v6/forward?${params}`);
    if (!res.ok) return [];
    const data = await res.json();
    return (data.features || []).map((f: any) => ({
      id: f.id || `${f.center?.[0]}:${f.center?.[1]}:${f.place_name}`,
      placeName: f.place_name || f.properties?.full_address || f.properties?.name || '',
      text: f.text || f.properties?.name || f.place_name || '',
      lon: Number(f.center?.[0] ?? f.geometry?.coordinates?.[0]),
      lat: Number(f.center?.[1] ?? f.geometry?.coordinates?.[1]),
      context: (f.context || []).map((c: any) => c.text).filter(Boolean).join(', '),
    })).filter((x: GeocodeSuggestion) => Number.isFinite(x.lat) && Number.isFinite(x.lon) && x.placeName);
  } catch {
    return [];
  }
}

export async function reverseGeocode(lat: number, lon: number): Promise<string | null> {
  const token = import.meta.env.VITE_MAPBOX_TOKEN as string | undefined;
  if (!token?.trim().startsWith('pk.')) return null;
  const params = new URLSearchParams({
    access_token: token,
    longitude: String(lon),
    latitude: String(lat),
    limit: '1',
    country: 'IN',
    language: 'en',
    format: 'v5',
  });
  try {
    const res = await fetch(`https://api.mapbox.com/search/geocode/v6/reverse?${params}`);
    if (!res.ok) return null;
    const data = await res.json();
    return data.features?.[0]?.place_name || data.features?.[0]?.properties?.full_address || null;
  } catch {
    return null;
  }
}

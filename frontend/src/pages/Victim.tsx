import { useCallback, useEffect, useRef, useState } from 'react';
import { Camera, MapPin, Mic, MicOff, Phone, Send, ShieldCheck, MessageCircle, Volume2, X, Search } from 'lucide-react';
import { api, WS } from '../services/api';
import { reverseGeocode, searchPlaces, type GeocodeSuggestion } from '../services/geocoding';
import type { Incident } from '../types';
import OperationsMap from '../components/OperationsMap';
import { useI18n } from '../i18n';

const steps = ['CONTROL_ROOM_RECEIVED', 'TEAM_ASSIGNED', 'MISSION_ACKNOWLEDGED', 'EN_ROUTE', 'ARRIVED', 'RESCUED'];

const fileToData = (f: File) => new Promise<string>((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = no; r.readAsDataURL(f); });

function SuggestionList({ items, onPick }: { items: GeocodeSuggestion[]; onPick: (x: GeocodeSuggestion) => void }) {
  if (!items.length) return null;
  return <div className="locationSuggestions">
    {items.map(x => <button key={x.id} type="button" onClick={() => onPick(x)}>
      <MapPin size={15} /><span><b>{x.text}</b><small>{x.placeName}</small></span>
    </button>)}
  </div>;
}

export default function Victim() {
  const { t, speechLang } = useI18n();
  const statusLabels: Record<string, string> = {
    CONTROL_ROOM_RECEIVED: t('controlRoomReceived'), TEAM_ASSIGNED: t('teamAssigned'), MISSION_ACKNOWLEDGED: t('teamConfirmed'),
    EN_ROUTE: t('onWay'), ARRIVED: t('teamArrived'), RESCUED: t('rescueComplete'),
  };
  const [doorNo, setDoorNo] = useState('');
  const [location, setLocation] = useState('');
  const [locationChosen, setLocationChosen] = useState(false);
  const [locationSuggestions, setLocationSuggestions] = useState<GeocodeSuggestion[]>([]);
  const [coords, setCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [people, setPeople] = useState(1);
  const [desc, setDesc] = useState('');
  const [type, setType] = useState('Flood');
  const [incident, setIncident] = useState<Incident | null>(() => JSON.parse(localStorage.getItem('victimIncident') || 'null'));
  const [msg, setMsg] = useState(t('readyNeed'));
  const [connection, setConnection] = useState<'LIVE' | 'RECONNECTING'>('RECONNECTING');
  const [evidence, setEvidence] = useState<string | null>(null);
  const [evidenceId, setEvidenceId] = useState<string | null>(null);
  const [voice, setVoice] = useState(false);
  const [voiceText, setVoiceText] = useState('');
  const [hazardOpen, setHazardOpen] = useState(false);
  const [hRoad, setHRoad] = useState('');
  const [hRoadChosen, setHRoadChosen] = useState(false);
  const [hSuggestions, setHSuggestions] = useState<GeocodeSuggestion[]>([]);
  const [hCoords, setHCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [hArea, setHArea] = useState('');
  const [hNote, setHNote] = useState('');
  const [hStatus, setHStatus] = useState('BLOCKED');
  const [hEvidence, setHEvidence] = useState<string | null>(null);
  const [hazardSending, setHazardSending] = useState(false);
  const [bridge, setBridge] = useState<any[]>([]);
  const [bridgeText, setBridgeText] = useState('');
  const idRef = useRef(incident?.id); idRef.current = incident?.id;

  const refresh = useCallback(async () => {
    const id = idRef.current; if (!id) return;
    try {
      const s = await api<any>('/api/state');
      const i = s.incidents.find((x: Incident) => x.id === id);
      if (i) { setIncident(i); localStorage.setItem('victimIncident', JSON.stringify(i)); setConnection('LIVE'); }
    } catch { setConnection('RECONNECTING'); return; }
    try { setBridge(await api<any[]>(`/api/incidents/${id}/bridge`)); } catch { /* non-critical */ }
  }, []);

  useEffect(() => {
    let w: WebSocket | undefined, t: number | undefined, stop = false;
    const connect = () => {
      if (stop) return; w = new WebSocket(WS + '/ws');
      w.onopen = () => { setConnection('LIVE'); refresh(); };
      w.onmessage = refresh; w.onerror = () => w?.close();
      w.onclose = () => { if (!stop) { setConnection('RECONNECTING'); t = window.setTimeout(connect, 1600); } };
    };
    connect(); const poll = window.setInterval(refresh, 3000);
    return () => { stop = true; if (t) clearTimeout(t); window.clearInterval(poll); w?.close(); };
  }, [refresh]);

  useEffect(() => {
    if (locationChosen || location.trim().length < 3) { setLocationSuggestions([]); return; }
    const timer = window.setTimeout(async () => {
      const items = await searchPlaces(location, coords ? { proximity: [coords.lat, coords.lon] } : undefined);
      setLocationSuggestions(items);
    }, 350);
    return () => window.clearTimeout(timer);
  }, [location, locationChosen]);

  useEffect(() => {
    if (!hazardOpen || hRoadChosen || hRoad.trim().length < 3) { setHSuggestions([]); return; }
    const timer = window.setTimeout(async () => {
      const items = await searchPlaces(hRoad, hCoords ? { proximity: [hCoords.lat, hCoords.lon] } : coords ? { proximity: [coords.lat, coords.lon] } : undefined);
      setHSuggestions(items);
    }, 350);
    return () => window.clearTimeout(timer);
  }, [hRoad, hRoadChosen, hazardOpen]);

  async function locate() {
    navigator.geolocation?.getCurrentPosition(async p => {
      const c = { lat: p.coords.latitude, lon: p.coords.longitude };
      setCoords(c);
      const named = await reverseGeocode(c.lat, c.lon);
      setLocation(named || `${c.lat.toFixed(5)}, ${c.lon.toFixed(5)}`);
      setLocationChosen(true);
    }, () => setMsg(t('locationUnavailable')), { enableHighAccuracy: true, timeout: 8000 });
  }

  async function chooseEvidence(f?: File, road = false) {
    if (!f) return; const data = await fileToData(f); if (road) setHEvidence(data); else setEvidence(data);
  }

  async function upload(data: string, kind: 'SOS' | 'ROAD_HAZARD', iid?: string, context = '') {
    return api<any>('/api/evidence', { method: 'POST', body: JSON.stringify({ data_url: data, kind, incident_id: iid || null, source: 'CITIZEN', context }) });
  }

  async function send() {
    const localId = crypto.randomUUID(); setMsg(t('recording'));
    let finalCoords = coords;
    const fullLocation = [doorNo.trim(), location.trim()].filter(Boolean).join(', ') || 'Location not provided';
    if (!finalCoords && location.trim().length >= 3) {
      const found = await searchPlaces(fullLocation);
      if (found[0]) finalCoords = { lat: found[0].lat, lon: found[0].lon };
    }
    try {
      const i = await api<Incident>('/api/incidents', { method: 'POST', body: JSON.stringify({
        emergency_type: type, location: fullLocation, people_count: people, description: desc,
        latitude: finalCoords?.lat ?? null, longitude: finalCoords?.lon ?? null, client_event_id: localId,
      }) });
      if (evidence) {
        setMsg('SOS received. Groq Vision is checking the photo for Control…');
        const e = await upload(evidence, 'SOS', i.id, `${type}. ${desc}. Location: ${fullLocation}`); setEvidenceId(e.id);
      }
      setIncident(i); localStorage.setItem('victimIncident', JSON.stringify(i));
      setMsg(t('controlReceived')); setConnection('LIVE');
    } catch { setMsg(t('deliveryUnconfirmed')); setConnection('RECONNECTING'); }
  }

  async function locateHazard() {
    navigator.geolocation?.getCurrentPosition(async p => {
      const c = { lat: p.coords.latitude, lon: p.coords.longitude }; setHCoords(c);
      const named = await reverseGeocode(c.lat, c.lon);
      if (named) { setHRoad(named); setHRoadChosen(true); }
    });
  }

  async function reportHazard() {
    if (!hRoad.trim() || hazardSending) return;
    setHazardSending(true);
    try {
      let finalHCoords = hCoords;
      if (!finalHCoords) {
        const found = await searchPlaces(`${hRoad} ${hArea}`.trim(), coords ? { proximity: [coords.lat, coords.lon] } : undefined);
        if (found[0]) finalHCoords = { lat: found[0].lat, lon: found[0].lon };
      }
      let eid = null;
      if (hEvidence) {
        setMsg('Uploading road evidence and asking Groq Vision to summarize it…');
        const e = await upload(hEvidence, 'ROAD_HAZARD', undefined, `${hStatus} road report. ${hRoad}. ${hArea}. ${hNote}`); eid = e.id;
      }
      await api('/api/access-constraints', { method: 'POST', body: JSON.stringify({
        road: hRoad, area: hArea, status: hStatus, note: hNote, reported_by: 'Public report', evidence_id: eid,
        latitude: finalHCoords?.lat ?? coords?.lat ?? null, longitude: finalHCoords?.lon ?? coords?.lon ?? null,
      }) });
      setHazardOpen(false); setMsg(t('roadShared'));
      setHRoad(''); setHArea(''); setHNote(''); setHEvidence(null); setHCoords(null); setHRoadChosen(false);
    } catch (e) { setMsg(e instanceof Error ? e.message : 'Road report could not be shared.'); }
    finally { setHazardSending(false); }
  }

  async function sendBridge() {
    if (!incident || !bridgeText.trim()) return;
    await api(`/api/incidents/${incident.id}/bridge`, { method: 'POST', body: JSON.stringify({ text: bridgeText }) });
    setBridgeText(''); refresh();
  }

  function speakStatus() {
    const text = incident ? `${t('incident')} ${incident.id}. ${t('status')}: ${statusLabels[incident.status] || incident.status}. ${incident.assigned_responder ? `${t('responder')} ${incident.assigned_responder}.` : ''}` : t('noActive');
    const utterance = new SpeechSynthesisUtterance(text); utterance.lang = speechLang; speechSynthesis.cancel(); speechSynthesis.speak(utterance);
  }

  function startVoice() {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) { setVoiceText('Voice recognition is not supported in this browser.'); return; }
    const r = new SR(); r.lang = speechLang; r.interimResults = false;
    r.onstart = () => setVoice(true); r.onend = () => setVoice(false);
    r.onresult = (e: any) => {
      const t = e.results[0][0].transcript; setVoiceText(t); setDesc(d => d ? `${d} ${t}` : t);
      const low = t.toLowerCase();
      for (const x of ['flood', 'fire', 'accident', 'medical emergency', 'building collapse']) if (low.includes(x)) setType(x.replace(/\b\w/g, c => c.toUpperCase()));
      api<any>('/api/llm/extract', { method: 'POST', body: JSON.stringify({ text: t }) }).then(x => {
        const s = x?.suggested || {}; if (s.emergency_type && s.emergency_type !== 'Other') setType(s.emergency_type);
        if (Number.isInteger(s.people_count) && s.people_count > 0) setPeople(s.people_count);
        if (s.hazard && !desc.toLowerCase().includes(String(s.hazard).toLowerCase())) setVoiceText(`${t} · AI noted: ${s.hazard}`);
      }).catch(() => {});
    }; r.start();
  }

  function newRequest() {
    localStorage.removeItem('victimIncident'); setIncident(null); setBridge([]); setMsg(t('readyNeed'));
    setDesc(''); setDoorNo(''); setLocation(''); setLocationChosen(false); setCoords(null); setEvidence(null); setEvidenceId(null);
  }

  const current = incident ? steps.indexOf(incident.status) : -1;

  return <main className="citizenShell">
    <section className="citizenIntro"><div><span className="kicker">{t('citizenEmergencyLink')}</span><h1>{t('heroTitle1')}<br /><em>{t('heroTitle2')}</em></h1><p>{t('heroBody')}</p></div><div className={'liveChip ' + (connection === 'LIVE' ? 'ok' : 'wait')}><i />{connection === 'LIVE' ? t('networkConnected') : t('reconnecting')}</div></section>
    <div className="citizenLayout">
      <section className="sosPanel"><div className="panelIndex">01 / {t('requestHelp')}</div>
        <div className="fieldPair"><label>{t('emergency')}<select value={type} onChange={e => setType(e.target.value)}>{[['Flood','flood'], ['Fire','fire'], ['Building Collapse','collapse'], ['Accident','accident'], ['Medical Emergency','medical'], ['Other','other']].map(([value,key]) => <option key={value} value={value}>{t(key)}</option>)}</select></label><label>{t('people')}<input type="number" min="1" value={people} onChange={e => setPeople(+e.target.value)} /></label></div>
        <div className="addressGrid">
          <label>{t('doorFlat')}<input value={doorNo} onChange={e => setDoorNo(e.target.value)} placeholder="12B / Flat 304" /></label>
          <label className="locationLookup">{t('streetRoadArea')}<div className="inputAction"><div className="autocompleteInput"><Search size={16} /><input value={location} onChange={e => { setLocation(e.target.value); setLocationChosen(false); setCoords(null); }} placeholder="Start typing OMR, Velachery…" /><SuggestionList items={locationSuggestions} onPick={x => { setLocation(x.placeName); setCoords({ lat: x.lat, lon: x.lon }); setLocationChosen(true); setLocationSuggestions([]); }} /></div><button type="button" onClick={locate}><MapPin size={17} />{t('locate')}</button></div></label>
        </div>
        {coords && <div className="citizenMapPreview"><OperationsMap focus={coords} compact /><span>{t('exactPoint')}</span></div>}
        <label>{t('whatHappening')}<textarea value={desc} onChange={e => setDesc(e.target.value)} placeholder={t('whatHappeningPlaceholder')} /></label>
        <div className="assistRow"><button className={'assist ' + (voice ? 'listening' : '')} onClick={startVoice}>{voice ? <MicOff size={18} /> : <Mic size={18} />}<span><b>{voice ? t('listening') : t('speakInstead')}</b><small>{voiceText || t('handsFree')}</small></span></button><label className="assist upload"><Camera size={18} /><span><b>{t('addEvidence')}</b><small>{evidence ? t('photoReady') : t('takePhoto')}</small></span><input hidden type="file" accept="image/*" capture="environment" onChange={e => chooseEvidence(e.target.files?.[0])} /></label></div>
        {evidence && <div className="evidencePreview"><img src={evidence} /><div><ShieldCheck size={16} /><b>{t('evidenceReady')}</b><span>{t('evidenceExplain')}</span></div><button onClick={() => setEvidence(null)}><X size={16} /></button></div>}
        <button className="sosButton" onClick={send}><span className="sosPulse" /><b>{t('sendSOS')}</b><small>{t('sosNote')}</small></button>
        <div className="fallbackRow"><a href={`tel:${import.meta.env.VITE_EMERGENCY_PHONE || 112}`}><Phone size={16} />{t('call112')}</a><button onClick={() => setHazardOpen(true)}><Camera size={16} />{t('reportRoad')}</button></div>
      </section>

      <aside className="journeyPanel"><div className="panelIndex">02 / {t('liveResponse')}</div>{incident ? <><div className="incidentTop"><div><small>{t('incident')}</small><b>{incident.id}</b></div><span>{incident.truth_state}</span></div><div className="journey">{steps.map((s, i) => <div className={'journeyStep ' + (i < current ? 'done' : i === current ? 'now' : '')} key={s}><i>{i < current ? '✓' : i + 1}</i><div><b>{statusLabels[s]}</b>{i === current && <small>{t('currentVerified')}</small>}</div></div>)}</div><button className="readStatus" onClick={speakStatus}><Volume2 size={17} />{t('readStatus')}</button>{incident.assigned_responder && <div className="bridge"><div className="bridgeTitle"><MessageCircle size={18} /><div><b>{t('rescueBridge')}</b><small>{t('connectedTo')} {incident.assigned_responder}</small></div></div><div className="bridgeFeed">{bridge.length ? bridge.slice(-4).map(m => <div className={'bubble ' + m.sender_role.toLowerCase()} key={m.id}><b>{m.sender_role === 'CITIZEN' ? 'You' : m.sender_id || m.sender_role}</b><span>{m.text}</span></div>) : <p>{t('noMessages')}</p>}</div><div className="bridgeInput"><input value={bridgeText} onChange={e => setBridgeText(e.target.value)} placeholder={t('bridgePlaceholder')} /><button onClick={sendBridge}><Send size={17} /></button></div></div>}{incident.status === 'RESCUED' && <button className="newRequest" onClick={newRequest}>{t('newRequest')}</button>}</> : <div className="waitingVisual"><span className="radar"><i /><i /><i /></span><b>{t('noActive')}</b><p>{t('noActiveBody')}</p></div>}<p className="statusNote">{msg}</p></aside>
    </div>

    {hazardOpen && <div className="modalBackdrop" onClick={() => setHazardOpen(false)}><section className="hazardModal" onClick={e => e.stopPropagation()}><button className="modalClose" onClick={() => setHazardOpen(false)}><X /></button><span className="kicker">{t('fieldEvidence')}</span><h2>{t('roadPhotoTitle')}</h2><p>{t('roadPhotoBody')}</p><button className="hazardLocate" onClick={locateHazard}><MapPin size={16} />{t('useCurrentLocation')}</button>{hCoords && <OperationsMap focus={hCoords} compact />}
      <label className="locationLookup">{t('roadStreetLandmark')}<div className="autocompleteInput"><Search size={16} /><input value={hRoad} onChange={e => { setHRoad(e.target.value); setHRoadChosen(false); setHCoords(null); }} placeholder="Start typing a street or landmark" /><SuggestionList items={hSuggestions} onPick={x => { setHRoad(x.text || x.placeName); setHArea(x.context || x.placeName); setHCoords({ lat: x.lat, lon: x.lon }); setHRoadChosen(true); setHSuggestions([]); }} /></div></label>
      <div className="fieldPair"><label>{t('area')}<input value={hArea} onChange={e => setHArea(e.target.value)} placeholder="Perungudi" /></label><label>{t('condition')}<select value={hStatus} onChange={e => setHStatus(e.target.value)}><option value="BLOCKED">{t('blocked')}</option><option value="LIMITED">{t('limited')}</option><option value="OPEN">{t('passable')}</option></select></label></div>
      <label>{t('whatSee')}<textarea value={hNote} onChange={e => setHNote(e.target.value)} placeholder={t('roadNotePlaceholder')} /></label>
      <label className="cameraDrop"><Camera size={24} /><b>{hEvidence ? t('roadPhotoReady') : t('takeRoadPhoto')}</b><small>{t('aiShown')}</small><input hidden type="file" accept="image/*" capture="environment" onChange={e => chooseEvidence(e.target.files?.[0], true)} /></label>{hEvidence && <img className="roadPreview" src={hEvidence} />}
      <button className="primaryTeal" disabled={hazardSending || !hRoad.trim()} onClick={reportHazard}>{hazardSending ? t('analyzingSharing') : t('shareFieldReport')}</button>
    </section></div>}
  </main>;
}

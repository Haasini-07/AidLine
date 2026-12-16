import { useEffect, useMemo, useState } from 'react';
import { MessageCircle, Send, Navigation } from 'lucide-react';
import { api, WS, getActorId, assetUrl } from '../services/api';
import type { State, Incident, AccessConstraint, Evidence } from '../types';
import OperationsMap from '../components/OperationsMap';
import { getQueue, putQueue, clearQueue, type QueuedAction } from '../services/offlineQueue';
import { AuthGate, SignOutButton } from '../components/AuthGate';
import { useI18n } from '../i18n';

const actions = ['MISSION_ACKNOWLEDGED', 'EN_ROUTE', 'ARRIVED', 'RESCUED'] as const;
const NEXT_ACTION: Record<string, typeof actions[number] | undefined> = {
  TEAM_ASSIGNED: 'MISSION_ACKNOWLEDGED',
  MISSION_ACKNOWLEDGED: 'EN_ROUTE',
  EN_ROUTE: 'ARRIVED',
  ARRIVED: 'RESCUED',
};

export default function Responder() {
  const { t } = useI18n();
  return <AuthGate roles={['RESPONDER']} actorIdPrefix="R7" title={`AidLine ${t('responder')}`} subtitle={t('yourMission')}>
    <ResponderPortal />
  </AuthGate>;
}

function ResponderPortal() {
  const { t } = useI18n();
  const id = getActorId() || 'R7';
  const [state, setState] = useState<State | null>(null);
  const [constraints, setConstraints] = useState<AccessConstraint[]>([]);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [offline, setOffline] = useState(false);
  const [bridge, setBridge] = useState<any[]>([]);
  const [bridgeText, setBridgeText] = useState('');
  const [queued, setQueued] = useState<QueuedAction[]>([]);
  const [error, setError] = useState('');

  const load = async () => {
    // Mission state is critical. Field intelligence is optional and must not
    // prevent a responder from receiving/advancing a mission.
    try {
      const s = await api<State>('/api/state');
      setState(s);
      setOffline(!!(s.chaos.disconnect_r7 && id === 'R7'));
    } catch {
      setError('Cannot reach AidLine backend. Reconnecting…');
      return;
    }
    try { setConstraints(await api<AccessConstraint[]>('/api/access-constraints')); } catch { /* keep last good field data */ }
    try { setEvidence(await api<Evidence[]>('/api/evidence')); } catch { /* keep last good evidence */ }
    setError('');
  };

  useEffect(() => {
    getQueue().then(setQueued);
    load();
    let ws: WebSocket | null = null;
    let stop = false;
    let retry: number | undefined;
    const connect = () => {
      if (stop) return;
      ws = new WebSocket(WS + '/ws');
      ws.onmessage = () => { load(); };
      ws.onclose = () => { if (!stop) retry = window.setTimeout(connect, 1500); };
      ws.onerror = () => ws?.close();
    };
    connect();
    const poll = window.setInterval(load, 3000);
    return () => { stop = true; if (retry) window.clearTimeout(retry); window.clearInterval(poll); ws?.close(); };
  }, [id]);

  const mission = state?.incidents.find(i => i.assigned_responder === id && i.status !== 'RESCUED');
  const nextAction = useMemo(() => mission ? NEXT_ACTION[mission.status] : undefined, [mission?.status]);
  const missionEvidence = mission ? evidence.filter(e => e.incident_id === mission.id) : [];

  useEffect(() => {
    if (!mission) { setBridge([]); return; }
    let stop = false;
    const loadBridge = async () => {
      try { const b = await api<any[]>(`/api/incidents/${mission.id}/bridge`); if (!stop) setBridge(b); } catch { /* non-critical */ }
    };
    loadBridge();
    const poll = window.setInterval(loadBridge, 2500);
    return () => { stop = true; window.clearInterval(poll); };
  }, [mission?.id]);

  async function sendBridge() {
    if (!mission || !bridgeText.trim()) return;
    try {
      await api(`/api/incidents/${mission.id}/bridge`, { method: 'POST', body: JSON.stringify({ text: bridgeText }) });
      setBridgeText('');
      setBridge(await api<any[]>(`/api/incidents/${mission.id}/bridge`));
    } catch (e) { setError(e instanceof Error ? e.message : 'Message could not be sent.'); }
  }

  async function act(t: typeof actions[number]) {
    if (!mission || t !== nextAction) return;
    const payload = { event_type: t, event_id: crypto.randomUUID(), event_time: new Date().toISOString(), source_mode: offline ? 'OFFLINE_SYNC' : 'ONLINE', local_sequence: queued.length + 1 };
    if (offline) {
      const item = { iid: mission.id, payload };
      const q = [...queued, item];
      setQueued(q);
      await putQueue(item);
      return;
    }
    try {
      await api(`/api/incidents/${mission.id}/action`, { method: 'POST', body: JSON.stringify(payload) });
      setError('');
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : 'Mission update failed.'); }
  }

  useEffect(() => { if (!offline && queued.length) sync(); }, [offline]);

  async function sync() {
    try {
      for (const q of queued) await api(`/api/incidents/${q.iid}/action`, { method: 'POST', body: JSON.stringify(q.payload) });
      setQueued([]); await clearQueue(); setError(''); await load();
    } catch (e) { setError(e instanceof Error ? e.message : 'Queued actions could not be synced.'); }
  }

  async function verifyRoad(cid: string, verdict: 'CONFIRM_BLOCKED' | 'MARK_PASSABLE' | 'DISPUTE') {
    try {
      await api(`/api/access-constraints/${cid}/verify`, { method: 'POST', body: JSON.stringify({ verdict, note: 'Field verification from responder portal' }) });
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : 'Road verification failed.'); }
  }

  return <main className="mobile">
    <section className="hero"><p className="eyebrow">AIDLINE {t('responder').toUpperCase()}</p><h1>{t('yourMission')}</h1><span className="pill">{id}</span><span className={'pill ' + (offline ? 'bad' : 'good')}>{offline ? t('offline') : t('online')}</span><SignOutButton /></section>
    {error && <section className="card warning"><b>{error}</b></section>}
    {queued.length > 0 && <section className="card warning"><b>{queued.length} {t('actionsNotSynced')}</b>{!offline && <button onClick={sync}>{t('syncNow')}</button>}</section>}
    {mission ? <><Mission i={mission} />{missionEvidence.length > 0 && <section className="card responderEvidence"><div className="routeIntelHead"><div><p className="eyebrow">{t('citizenEvidence')}</p><h2>{t('whatReported')}</h2></div><span>{missionEvidence.length}</span></div>{missionEvidence.slice(0, 2).map(ev => <div className="responderEvidenceItem" key={ev.id}><img src={assetUrl(ev.url)} alt="Citizen evidence" /><div><b>{t('groqAdvisory')}</b><p>{ev.ai_summary || 'Photo attached; AI summary unavailable. Review visually.'}</p><div className="al-ai-tags"><span>{ev.ai_issue_type || 'UNCLEAR'}</span><span>{ev.ai_severity || 'UNKNOWN'}</span></div><small>{ev.verification_state} · {t('aiAdvisoryOnly')}</small></div></div>)}</section>}<section className="missionMap card"><div className="routeIntelHead"><div><p className="eyebrow">{t('missionMap')}</p><h2>{t('operationalArea')}</h2></div><Navigation size={18} /></div><OperationsMap incidents={[mission]} constraints={constraints} focus={mission.latitude != null && mission.longitude != null ? { lat: mission.latitude, lon: mission.longitude } : null} /><small>{t('fieldOverlay')}</small></section></> : <section className="card empty responderEmpty"><b>{t('readyResponder')}</b><span>{t('newAssignments')}</span></section>}
    {mission && <section className="responderBridge card"><div className="bridgeTitle"><MessageCircle size={18} /><div><b>{t('citizenBridge')}</b><small>{t('incidentChannel')}</small></div></div><div className="bridgeFeed">{bridge.length ? bridge.slice(-5).map(m => <div className={'bubble ' + m.sender_role.toLowerCase()} key={m.id}><b>{m.sender_role === 'RESPONDER' ? 'You' : m.sender_role}</b><span>{m.text}</span></div>) : <p>{t('noCitizenMessages')}</p>}</div><div className="bridgeInput"><input value={bridgeText} onChange={e => setBridgeText(e.target.value)} placeholder="We are approaching from the east…" /><button onClick={sendBridge}><Send size={17} /></button></div></section>}
    {mission && constraints.length > 0 && <section className="routeIntel"><div className="routeIntelHead"><div><p className="eyebrow">{t('routeIntel')}</p><h2>{t('fieldReportsNearby')}</h2></div><span>{constraints.length} {t('active')}</span></div>{constraints.slice(0, 4).map(c => { const ev = c.evidence_id ? evidence.find(x => x.id === c.evidence_id) : undefined; return <article className="routeReport" key={c.id}><div className="routeTop"><span className={'routeState ' + c.status.toLowerCase()}>{c.status}</span><b>{c.road}</b></div><p>{c.area}{c.note ? ` · ${c.note}` : ''}</p>{ev && <div className="responderRoadEvidence"><img src={assetUrl(ev.url)} alt="Road evidence" /><div><b>Groq summary</b><p>{ev.ai_summary || 'AI summary unavailable — inspect the photo.'}</p><small>{ev.ai_access_assessment || 'UNCERTAIN'} · {ev.ai_severity || 'UNKNOWN'} · {ev.verification_state}</small></div></div>}<small>{c.evidence_state === 'FIELD_REPORTED' ? 'UNVERIFIED FIELD REPORT' : c.evidence_state} · {c.reported_by}</small><div className="verifyRoad"><button onClick={() => verifyRoad(c.id, 'CONFIRM_BLOCKED')}>{t('confirmBlocked')}</button><button onClick={() => verifyRoad(c.id, 'MARK_PASSABLE')}>{t('roadPassable')}</button><button onClick={() => verifyRoad(c.id, 'DISPUTE')}>{t('dispute')}</button></div></article>; })}</section>}
    {mission && <section className="card actions">{actions.map(a => <button key={a} disabled={a !== nextAction} onClick={() => act(a)}>{a === 'MISSION_ACKNOWLEDGED' ? t('acceptMission') : a === 'EN_ROUTE' ? t('enRoute') : a === 'ARRIVED' ? t('arrived') : a === 'RESCUED' ? t('rescued') : a.replaceAll('_', ' ')}</button>)}</section>}
  </main>;
}

function Mission({ i }: { i: Incident }) {
  const { t } = useI18n();
  return <section className="card mission"><div><span className="pill">{i.emergency_type}</span><strong>{i.id}</strong></div><h2>{i.location}</h2><p>{i.people_count} {t('people')} • {t('severity')} {i.severity}/10</p><p>{i.description || t('noDescription')}</p><p>{t('status')}: <b>{i.status.replaceAll('_', ' ')}</b> • {t('truth')}: <b>{i.truth_state}</b></p></section>;
}

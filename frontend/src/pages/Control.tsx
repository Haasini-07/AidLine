import { useEffect, useState } from 'react';
import {
  Activity, AlertOctagon, Award, Bug, Home, ListChecks, Radar, Search, ShieldAlert, Users,
} from 'lucide-react';
import { api, WS, assetUrl } from '../services/api';
import type { Incident, State, AccessConstraint, Evidence } from '../types';
import OperationsMap from '../components/OperationsMap';
import { AuthGate, SignOutButton } from '../components/AuthGate';
import { useI18n } from '../i18n';
import {
  ActionButton, ConnectionIndicator, EmptyState, FilterBar, MetricPill, SectionHeader,
  Skeleton, StatusBadge, TruthBadge, useToast,
} from '../components/ui';

type Tab = 'overview' | 'incidents' | 'field' | 'decisions' | 'health' | 'chaos' | 'audit';
const NAV: Array<[Tab, string, any]> = [
  ['overview', 'overview', Home], ['incidents', 'incidents', ListChecks], ['field', 'fieldIntelligence', Radar],
  ['decisions', 'decisions', Award], ['health', 'systemHealth', Activity], ['chaos', 'chaosLab', Bug], ['audit', 'audit', Search],
];

function ControlInner() {
  const { t } = useI18n();
  const { push } = useToast();
  const [state, setState] = useState<State | null>(null);
  const [exceptions, setExceptions] = useState<any[]>([]);
  const [safety, setSafety] = useState<any[]>([]);
  const [constraints, setConstraints] = useState<AccessConstraint[]>([]);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [health, setHealth] = useState<any>(null);
  const [tab, setTab] = useState<Tab>('overview');
  const [conn, setConn] = useState<'LIVE' | 'RECONNECTING'>('RECONNECTING');
  const [selected, setSelected] = useState<string | null>(null);
  const [events, setEvents] = useState<any[]>([]);
  const [bridge, setBridge] = useState<any[]>([]);
  const [plans, setPlans] = useState<any>(null);
  const [plansLoading, setPlansLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState<'ACTIVE' | 'RESCUED' | 'ALL'>('ACTIVE');
  const [query, setQuery] = useState('');

  const load = async () => {
    // /api/state is the critical control-room feed. Optional panels must never
    // blank the whole Control UI if one secondary endpoint is unavailable or
    // an older database schema is still being repaired.
    try {
      const s = await api<State>('/api/state');
      setState(s);
      setConn('LIVE');
    } catch {
      setConn('RECONNECTING');
      return;
    }

    const [e, d, c, h, ev] = await Promise.allSettled([
      api<any[]>('/api/exceptions'), api<any[]>('/api/safety'),
      api<AccessConstraint[]>('/api/access-constraints'), api<any>('/health'), api<Evidence[]>('/api/evidence'),
    ]);
    if (e.status === 'fulfilled') setExceptions(e.value);
    if (d.status === 'fulfilled') setSafety(d.value);
    if (c.status === 'fulfilled') setConstraints(c.value);
    if (h.status === 'fulfilled') setHealth(h.value);
    if (ev.status === 'fulfilled') setEvidence(ev.value);
  };

  useEffect(() => {
    load();
    let ws: WebSocket | null = null; let closedByUs = false;
    const connect = () => {
      ws = new WebSocket(WS + '/ws');
      ws.onopen = () => setConn('LIVE');
      ws.onmessage = load;
      ws.onclose = () => { if (!closedByUs) { setConn('RECONNECTING'); setTimeout(connect, 1500); } };
      ws.onerror = () => ws?.close();
    };
    connect();
    const poll = setInterval(load, 4000);
    return () => { closedByUs = true; clearInterval(poll); ws?.close(); };
  }, []);

  useEffect(() => {
    if (!selected) { setEvents([]); setBridge([]); return; }
    let stop = false;
    const loadDetail = async () => {
      const [e, b] = await Promise.allSettled([
        api<any[]>(`/api/incidents/${selected}/events`),
        api<any[]>(`/api/incidents/${selected}/bridge`),
      ]);
      if (stop) return;
      if (e.status === 'fulfilled') setEvents(e.value);
      if (b.status === 'fulfilled') setBridge(b.value);
    };
    loadDetail();
    const poll = window.setInterval(loadDetail, 2500);
    return () => { stop = true; window.clearInterval(poll); };
  }, [selected]);

  if (!state) {
    return <main className="al-loading"><Skeleton height={40} width={220} /><Skeleton height={400} /></main>;
  }

  const active = state.incidents.filter(i => i.status !== 'RESCUED');
  const available = state.responders.filter(r => r.status === 'AVAILABLE').length;
  const systemDegraded = exceptions.length > 0 || state.chaos.disconnect_r7 || state.chaos.r8_unavailable || state.chaos.ctrl_a_offline;

  let filteredIncidents = state.incidents;
  if (statusFilter === 'ACTIVE') filteredIncidents = filteredIncidents.filter(i => i.status !== 'RESCUED');
  if (statusFilter === 'RESCUED') filteredIncidents = filteredIncidents.filter(i => i.status === 'RESCUED');
  if (query.trim()) {
    const q = query.toLowerCase();
    filteredIncidents = filteredIncidents.filter(i => i.id.toLowerCase().includes(q) || i.location.toLowerCase().includes(q) || i.emergency_type.toLowerCase().includes(q));
  }

  const selectedIncident = state.incidents.find(i => i.id === selected) || null;
  const selectedEvidence = selectedIncident ? evidence.filter(e => e.incident_id === selectedIncident.id) : [];

  async function assign(i: Incident, r: string) {
    try { await api(`/api/incidents/${i.id}/assign`, { method: 'POST', body: JSON.stringify({ responder_id: r }) }); push(`${r} assigned to ${i.id}`, 'success'); load(); }
    catch (e: any) { push(e?.message || 'Assignment blocked', 'critical'); load(); }
  }
  async function chaosAction(a: string) {
    try { await api(`/api/chaos/${a}`, { method: 'POST' }); push(`Chaos: ${a.replaceAll('-', ' ')}`, 'warning'); load(); }
    catch (e: any) { push(e?.message || 'Action requires admin role', 'critical'); }
  }
  async function verifyRoad(cid: string, verdict: string) {
    try { await api(`/api/access-constraints/${cid}/verify`, { method: 'POST', body: JSON.stringify({ verdict }) }); push('Field report updated', 'success'); load(); }
    catch (e: any) { push(e?.message || 'Verification requires operator/responder role', 'critical'); }
  }
  async function reanalyzeEvidence(eid: string) {
    try { await api(`/api/evidence/${eid}/analyze`, { method: 'POST' }); push('Groq Vision analysis refreshed', 'success'); load(); }
    catch (e: any) { push(e?.message || 'Vision analysis could not be refreshed', 'critical'); }
  }

  return (
    <div className="al-control">
      <header className="al-control__topbar">
        <div className="al-control__brand"><span className="al-control__mark">A</span><div><b>AidLine</b><small>CONTROL</small></div></div>
        <nav className="al-control__nav">
          {NAV.map(([id, label, Icon]) => (
            <button key={id} className={tab === id ? 'is-active' : ''} onClick={() => setTab(id)}>
              <Icon size={15} />{t(label)}
            </button>
          ))}
        </nav>
        <div className="al-control__topright">
          <ConnectionIndicator state={conn} />
          <span className={`al-syspill al-syspill--${systemDegraded ? 'warning' : 'success'}`}>{systemDegraded ? t('degraded') : t('systemOk')}</span>
          <SignOutButton />
        </div>
      </header>

      {tab === 'overview' && (
        <div className="al-control__overview">
          <div className="al-control__metrics">
            <MetricPill label={t('active')} value={active.length} />
            <MetricPill label={t('waiting')} value={active.filter(i => !i.assigned_responder).length} tone={active.some(i => !i.assigned_responder) ? 'warning' : 'neutral'} />
            <MetricPill label={t('teamsReady')} value={available} tone="success" />
            <MetricPill label={t('unknown')} value={state.incidents.filter(i => i.truth_state === 'UNKNOWN').length} tone="warning" />
            <MetricPill label={t('exceptions')} value={exceptions.length} tone={exceptions.length ? 'critical' : 'neutral'} />
          </div>
          <div className="al-control__cols">
            <section className="al-control__col al-control__col--left">
              <SectionHeader title={t('incidents')} />
              <FilterBar>
                {(['ACTIVE', 'RESCUED', 'ALL'] as const).map(f => (
                  <button key={f} className={`al-chip ${statusFilter === f ? 'is-active' : ''}`} onClick={() => setStatusFilter(f)}>{f}</button>
                ))}
              </FilterBar>
              <div className="al-incident-list">
                {filteredIncidents.length ? filteredIncidents.map(i => (
                  <button key={i.id} className={`al-incident-row ${selected === i.id ? 'is-selected' : ''}`} onClick={() => setSelected(i.id)}>
                    <div className="al-incident-row__top"><b>{i.id}</b><StatusBadge status={i.status} /></div>
                    <span className="al-incident-row__loc">{i.location}</span>
                    <div className="al-incident-row__foot"><span>{i.emergency_type} · {i.people_count} people</span><TruthBadge state={i.truth_state} /></div>
                  </button>
                )) : <EmptyState title="No incidents match" body="Adjust filters to see more." icon={<ListChecks size={22} />} />}
              </div>
            </section>

            <section className="al-control__col al-control__col--map">
              <OperationsMap incidents={active} constraints={constraints} centres={state.centres} focus={selectedIncident?.latitude != null && selectedIncident?.longitude != null ? { lat: selectedIncident.latitude, lon: selectedIncident.longitude } : null} />
            </section>

            <section className="al-control__col al-control__col--right">
              {!selectedIncident ? (
                <EmptyState title={t('selectIncident')} body={t('selectIncidentBody')} icon={<Radar size={22} />} />
              ) : (
                <div className="al-detail">
                  <div className="al-detail__head">
                    <b>{selectedIncident.id}</b>
                    <StatusBadge status={selectedIncident.status} />
                    <TruthBadge state={selectedIncident.truth_state} />
                  </div>
                  <h3>{selectedIncident.location}</h3>
                  <p>{selectedIncident.description || t('noAdditionalDescription')}</p>
                  {selectedEvidence.length > 0 && <div className="al-incident-evidence">
                    {selectedEvidence.slice(0, 2).map(ev => <div className="al-incident-evidence__item" key={ev.id}>
                      <img src={assetUrl(ev.url)} alt="Citizen incident evidence" />
                      <div><b>{t('groqAdvisory')}</b><p>{ev.ai_summary || 'Photo attached; AI summary unavailable.'}</p><div className="al-ai-tags"><span>{ev.ai_issue_type || 'UNCLEAR'}</span><span>{ev.ai_severity || 'UNKNOWN'}</span></div><small>{ev.verification_state} · human review required</small></div>
                    </div>)}
                  </div>}
                  <div className="al-detail__grid">
                    <div><small>{t('people')}</small><b>{selectedIncident.people_count}</b></div>
                    <div><small>{t('severity')}</small><b>{selectedIncident.severity}/10</b></div>
                    <div><small>{t('centre')}</small><b>{selectedIncident.control_centre_id || '—'}</b></div>
                  </div>
                  <SectionHeader title={t('assignTeam')} />
                  <div className="al-team-buttons">
                    {state.responders.map(team => {
                      const ready = team.status === 'AVAILABLE' && !team.current_incident_id;
                      const assignedHere = selectedIncident.assigned_responder === team.id;
                      return (
                        <button
                          key={team.id}
                          className="al-team-btn"
                          disabled={!!selectedIncident.assigned_responder || !ready}
                          onClick={() => assign(selectedIncident, team.id)}
                          title={assignedHere ? 'Assigned to this incident' : ready ? 'Available for assignment' : `${team.status}${team.current_incident_id ? ` · ${team.current_incident_id}` : ''}`}
                        >
                          {assignedHere ? `${team.id} assigned` : `${team.id} · ${team.status.replaceAll('_', ' ')}`}
                        </button>
                      );
                    })}
                  </div>
                  <SectionHeader title={t('timeline')} />
                  <div className="al-timeline">
                    {events.length ? events.map(e => (
                      <div className="al-timeline__row" key={e.id}>
                        <span>{new Date(e.received_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                        <b>{e.event_type.replaceAll('_', ' ')}</b>
                        {e.source_mode !== 'ONLINE' && <em>{e.source_mode}</em>}
                      </div>
                    )) : <span className="al-muted">{t('noEvents')}</span>}
                  </div>
                  <SectionHeader title={t('citizenBridge')} />
                  <div className="al-bridge">
                    {bridge.length ? bridge.slice(-5).map(m => (
                      <div className={`al-bridge__msg al-bridge__msg--${m.sender_role.toLowerCase()}`} key={m.id}><b>{m.sender_role}</b><span>{m.text}</span></div>
                    )) : <span className="al-muted">{t('noMessages')}</span>}
                  </div>
                </div>
              )}
            </section>
          </div>
        </div>
      )}

      {tab === 'incidents' && (
        <section className="al-panel">
          <SectionHeader title="Incident history" action={
            <div className="al-search"><Search size={14} /><input placeholder="Search id, location, type…" value={query} onChange={e => setQuery(e.target.value)} /></div>
          } />
          <FilterBar>
            {(['ACTIVE', 'RESCUED', 'ALL'] as const).map(f => (
              <button key={f} className={`al-chip ${statusFilter === f ? 'is-active' : ''}`} onClick={() => setStatusFilter(f)}>{f}</button>
            ))}
          </FilterBar>
          <div className="al-table">
            <div className="al-table__head"><span>ID</span><span>Location</span><span>Type</span><span>Status</span><span>Truth</span><span>Responder</span></div>
            {filteredIncidents.map(i => (
              <div className="al-table__row" key={i.id} onClick={() => { setSelected(i.id); setTab('overview'); }}>
                <span>{i.id}</span><span>{i.location}</span><span>{i.emergency_type}</span>
                <span><StatusBadge status={i.status} /></span><span><TruthBadge state={i.truth_state} /></span>
                <span>{i.assigned_responder || '—'}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {tab === 'field' && (
        <section className="al-panel">
          <SectionHeader title={t('fieldIntelligence')} />
          <div className="al-field-map"><OperationsMap constraints={constraints} incidents={active} centres={state.centres} compact /></div>
          <div className="al-hazard-grid">
            {constraints.length ? constraints.map(c => {
              const ev = c.evidence_id ? evidence.find(x => x.id === c.evidence_id) : undefined;
              return <article className="al-hazard-card" key={c.id}>
                <div className="al-hazard-card__top"><StatusBadge status={c.status} /><span className="al-muted">{c.evidence_state}</span></div>
                <b>{c.road}</b><span className="al-muted">{c.area || 'Area not specified'}</span>
                {c.note && <p>{c.note}</p>}
                {ev && <div className="al-ai-evidence">
                  <img src={assetUrl(ev.url)} alt="Citizen field evidence" />
                  <div className="al-ai-evidence__body">
                    <div className="al-ai-evidence__head"><b>{t('groqAdvisory')}</b><span>{ev.ai_analysis_state === 'GROQ_ANALYZED' ? `${Math.round((ev.ai_confidence || 0) * 100)}% confidence` : ev.ai_analysis_state === 'ANALYZING' ? 'Analyzing…' : 'Human review required'}</span></div>
                    <p>{ev.ai_summary || 'No AI summary available yet.'}</p>
                    <div className="al-ai-tags"><span>{ev.ai_issue_type || 'UNCLEAR'}</span><span>{ev.ai_severity || 'UNKNOWN'}</span><span>{ev.ai_access_assessment || 'UNCERTAIN'}</span></div>
                    {!!ev.ai_observations?.length && <ul>{ev.ai_observations.map((o, i) => <li key={i}>{o}</li>)}</ul>}
                    <small>{t('aiAdvisoryOnly')}</small>
                    {ev.ai_analysis_state !== 'GROQ_ANALYZED' && ev.ai_analysis_state !== 'ANALYZING' && <button className="al-retry-ai" onClick={() => reanalyzeEvidence(ev.id)}>Retry Groq analysis</button>}
                  </div>
                </div>}
                <small>{c.reported_by} · {new Date(c.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}{ev ? ` · ${ev.verification_state}` : ''}</small>
                <div className="al-hazard-card__actions">
                  <button onClick={() => verifyRoad(c.id, 'CONFIRM_BLOCKED')}>{t('confirmBlocked')}</button>
                  <button onClick={() => verifyRoad(c.id, 'MARK_PASSABLE')}>{t('markPassable')}</button>
                  <button onClick={() => verifyRoad(c.id, 'DISPUTE')}>{t('dispute')}</button>
                </div>
              </article>;
            }) : <EmptyState title={t('noFieldReports')} body={t('noFieldReportsBody')} icon={<AlertOctagon size={22} />} />}
          </div>
        </section>
      )}

      {tab === 'decisions' && (
        <section className="al-panel">
          <SectionHeader title={t('decisionSupport')} action={<ActionButton loading={plansLoading} onClick={async () => { setPlansLoading(true); try { setPlans(await api('/api/decision-plans')); } finally { setPlansLoading(false); } }}>{t('generatePlans')}</ActionButton>} />
          <p className="al-muted" style={{ padding: '0 16px' }}>Unsafe or uncertain responders are filtered before ranking. The operator makes the final call.</p>
          {plans && (
            <div className="al-plans">
              <span className="al-badge al-badge--neutral">{plans.mode.replaceAll('_', ' ')}</span>
              {plans.assignments.length ? plans.assignments.map((a: any) => (
                <div className="al-plan-row" key={a.incident}>
                  <b>{a.responder} → {a.incident}</b><span>Urgency {a.urgency}/100</span>
                  {a.escalation_risk !== null && <em>Advisory risk {Math.round(a.escalation_risk * 100)}%</em>}
                </div>
              )) : <EmptyState title="No safe assignment available" />}
              <div className="al-plan-explain"><b>Why this is safe</b><p>{plans.why}</p><b>Trade-off</b><p>{plans.tradeoff}</p></div>
            </div>
          )}
        </section>
      )}

      {tab === 'health' && (
        <section className="al-panel">
          <SectionHeader title={t('systemHealthTitle')} />
          <div className="al-health-grid">
            {[['API', health?.status], ['Database', health?.database], ['WebSocket', health?.websocket], ['ML advisory', health?.ml], ['LLM helper', health?.llm], ['Map provider', health?.map_provider]].map(([label, v]) => (
              <div className="al-health-row" key={String(label)}>
                <span>{label}</span>
                <b className={`al-health-dot al-health-dot--${String(v).toLowerCase() === 'online' ? 'success' : String(v).toLowerCase() === 'degraded' || String(v).toLowerCase() === 'config_required' ? 'warning' : 'critical'}`}>{v || 'UNKNOWN'}</b>
              </div>
            ))}
            {state.centres.map(c => (
              <div className="al-health-row" key={c.id}><span>{c.id}</span><b className={`al-health-dot al-health-dot--${c.status === 'ONLINE' ? 'success' : c.status === 'DEGRADED' ? 'warning' : 'critical'}`}>{c.status}</b></div>
            ))}
          </div>
          <SectionHeader title={t('exceptionsSafety')} />
          {!exceptions.length && !safety.length ? <EmptyState title="Operational state is consistent" body="No unresolved safety exceptions." icon={<ShieldAlert size={22} />} /> : (
            <div className="al-exceptions">
              {exceptions.slice(0, 8).map(e => <div className="al-exception-row" key={e.id}><b>{e.type.replaceAll('_', ' ')}</b><span>{e.detail}</span></div>)}
              {safety.slice(0, 8).map((d, i) => <div className="al-exception-row al-exception-row--blocked" key={i}><b>{d.rule_id} · blocked</b><span>{d.reason}</span></div>)}
            </div>
          )}
        </section>
      )}

      {tab === 'chaos' && (
        <section className="al-panel">
          <SectionHeader title={t('chaosLabTitle')} />
          <p className="al-muted" style={{ padding: '0 16px' }}>Each control simulates a dependency or communication failure. Restore all returns the demo to normal.</p>
          <div className="al-chaos-grid">
            {[
              ['drop-r7-ack', 'Drop R7 acknowledgement', 'R7 acts, but Control cannot confirm the ACK.'],
              ['disconnect-r7', 'Disconnect R7', 'Simulate a field network partition.'],
              ['remove-r8', 'Make R8 unavailable', 'Remove one team from safe capacity.'],
              ['stale-data', 'Inject stale data', 'Introduce outdated operational evidence.'],
              ['kill-primary', 'Disconnect primary control', 'Force control-centre failover.'],
              ['kill-ml', 'Disconnect ML service', 'Use deterministic urgency fallback.'],
              ['kill-llm', 'Disconnect LLM service', 'Keep critical workflow running without LLM.'],
              ['kill-map', 'Disconnect map provider', 'Route intelligence falls back to straight-line estimate.'],
              ['sos-surge', 'Create SOS surge', 'Generate five simultaneous flood incidents.'],
              ['compound', 'Compound failure', 'Combine network, resource and AI failures.'],
              ['restore-all', 'Restore all', 'Return simulated dependencies to normal.'],
            ].map(([a, l, d]) => (
              <button key={a} className={`al-chaos-btn ${a === 'restore-all' ? 'al-chaos-btn--restore' : ''}`} onClick={() => chaosAction(a)}>
                <b>{l}</b><span>{d}</span>
              </button>
            ))}
          </div>
        </section>
      )}

      {tab === 'audit' && (
        <section className="al-panel">
          <SectionHeader title={t('auditTitle')} />
          <div className="al-control__metrics" style={{ padding: '0 16px 16px' }}>
            {Object.entries(state.metrics).map(([k, v]) => <MetricPill key={k} label={k.replaceAll('_', ' ')} value={v as number} />)}
          </div>
          <SectionHeader title={selectedIncident ? `Event ledger — ${selectedIncident.id}` : 'Event ledger'} />
          {selectedIncident ? (
            <div className="al-table">
              <div className="al-table__head"><span>Event</span><span>Actor</span><span>Event time</span><span>Received</span><span>Source</span></div>
              {events.map(e => (
                <div className="al-table__row" key={e.id}>
                  <span>{e.event_type}</span><span>{e.actor_id}</span>
                  <span>{new Date(e.event_time).toLocaleTimeString()}</span><span>{new Date(e.received_time).toLocaleTimeString()}</span><span>{e.source_mode}</span>
                </div>
              ))}
            </div>
          ) : <EmptyState title="Select an incident in Overview" body="The full immutable event ledger (event_time vs received_time) appears here." icon={<Users size={22} />} />}
        </section>
      )}
    </div>
  );
}

export default function Control() {
  const { t } = useI18n();
  return (
    <AuthGate roles={['CONTROL_OPERATOR', 'ADMIN']} actorIdPrefix="OP1" title={`AidLine ${t('control')}`} subtitle={t('liveCoordination')}>
      <ControlInner />
    </AuthGate>
  );
}

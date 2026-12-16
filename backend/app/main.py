from __future__ import annotations
import json, os, uuid, math, base64, logging, time
from datetime import datetime, timezone
from typing import Optional, Literal
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends, Request, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import (
    Base, Incident, Responder, Event, ExceptionRow, SafetyDecision,
    BridgeMessage, Evidence, AccessConstraint,
)
from app.auth import (
    Principal, issue_token, get_principal, require_auth,
    require_responder, require_operator, require_admin,
    require_operator_or_responder, require_role, ROLES, DEMO_AUTH_ENABLED,
)
from app.route_risk import compute_route_risk
from app.llm_provider import configured as llm_configured, extract_incident_text, analyze_emergency_image

# ---- structured logging ---------------------------------------------------
logging.basicConfig(level=os.getenv('LOG_LEVEL', 'INFO'), format='%(message)s')
logger = logging.getLogger('aidline')

def log_event(request_id: str, **fields):
    """Structured (JSON-line) application log, distinct from the domain
    Event ledger below. request_id ties every log line for one HTTP call
    together for tracing."""
    record = {'ts': datetime.now(timezone.utc).isoformat(), 'request_id': request_id, **fields}
    logger.info(json.dumps(record, default=str))

UTC=lambda: datetime.now(timezone.utc)
DB=os.getenv('DATABASE_URL','sqlite:///./crisistruth.db')
engine=create_engine(DB, connect_args={'check_same_thread':False} if DB.startswith('sqlite') else {})
Base.metadata.create_all(engine)
with Session(engine) as _s:
    for _rid in ['R7','R8','R9']:
        if not _s.get(Responder,_rid): _s.add(Responder(id=_rid,name=f'Rescue Team {_rid}'))
    _s.commit()

class Hub:
    def __init__(self): self.clients:set[WebSocket]=set()
    async def connect(self,w): await w.accept(); self.clients.add(w)
    def disconnect(self,w): self.clients.discard(w)
    async def emit(self,typ,data):
        dead=[]
        for w in list(self.clients):
            try: await w.send_json({'type':typ,'data':data})
            except: dead.append(w)
        for w in dead:self.disconnect(w)
hub=Hub()
chaos={'drop_ack':False,'disconnect_r7':False,'delay_r7':False,'r8_unavailable':False,'stale_data':False,'ctrl_a_offline':False,'ml_offline':False,'llm_offline':False,'map_offline':False}
# Deterministic mission state-transition graph. Every key is a status an
# incident can currently be in; the value is the ONLY event_type allowed to
# move it forward from there. Anything else (a regression, a skip, an event
# on a terminal state) is rejected as OUT_OF_ORDER_EVENT rather than applied.
VALID_TRANSITIONS={'TEAM_ASSIGNED':{'MISSION_ACKNOWLEDGED'},'MISSION_ACKNOWLEDGED':{'EN_ROUTE'},'EN_ROUTE':{'ARRIVED'},'ARRIVED':{'RESCUED'},'RESCUED':set()}
centres=[{'id':'CTRL-A','name':'North Flood Control','latitude':13.0827,'longitude':80.2707,'status':'ONLINE','load':1},{'id':'CTRL-B','name':'South Flood Control','latitude':12.9716,'longitude':80.2212,'status':'ONLINE','load':2},{'id':'CTRL-C','name':'West Flood Control','latitude':13.05,'longitude':80.15,'status':'DEGRADED','load':1}]
metrics={'unsafe_assignments_blocked':0,'unknown_states_created':0,'duplicate_events_ignored':0,'late_events_reconciled':0,'llm_fallback_count':0,'decision_plans_produced':0}
STALE_AFTER_MINUTES=30

def ser_inc(x): return {k:getattr(x,k) for k in ['id','emergency_type','location','latitude','longitude','people_count','description','status','truth_state','assigned_responder','control_centre_id','severity']}|{'created_at':x.created_at.isoformat(),'updated_at':x.updated_at.isoformat()}
def ser_resp(x): return {'id':x.id,'name':x.name,'status':x.status,'current_incident_id':x.current_incident_id,'last_seen':x.last_seen.isoformat()}
def ser_bridge(x:BridgeMessage): return {'id':x.id,'incident_id':x.incident_id,'sender_role':x.sender_role,'sender_id':x.sender_id,'text':x.text,'created_at':x.created_at.isoformat()}
def ser_evidence(x:Evidence):
    try: observations=json.loads(x.ai_observations_json or '[]')
    except Exception: observations=[]
    return {'id':x.id,'kind':x.kind,'incident_id':x.incident_id,'source':x.source,'created_at':x.created_at.isoformat() if x.created_at else None,'url':x.url,'verification_state':x.verification_state,'sha256':x.sha256,'original_filename':x.original_filename or x.stored_filename,'mime_type':x.mime_type,'size_bytes':x.size_bytes,'ai_analysis_state':x.ai_analysis_state,'ai_summary':x.ai_summary,'ai_issue_type':x.ai_issue_type,'ai_severity':x.ai_severity,'ai_access_assessment':x.ai_access_assessment,'ai_observations':observations,'ai_confidence':x.ai_confidence,'ai_model':x.ai_model,'ai_analyzed_at':x.ai_analyzed_at.isoformat() if x.ai_analyzed_at else None}
def ser_access(x:AccessConstraint):
    state=x.evidence_state
    created=x.created_at
    aware=created.replace(tzinfo=timezone.utc) if created.tzinfo is None else created
    if state=='FIELD_REPORTED' and (UTC()-aware).total_seconds()/60 > STALE_AFTER_MINUTES: state='STALE'
    return {'id':x.id,'road':x.road,'area':x.area,'status':x.status,'note':x.note,'reported_by':x.reported_by,'evidence_id':x.evidence_id,'latitude':x.latitude,'longitude':x.longitude,'evidence_state':state,'verification_note':x.verification_note,'verified_by':x.verified_by,'verified_at':x.verified_at.isoformat() if x.verified_at else None,'created_at':x.created_at.isoformat()}
def log(s,inc,actor_type,actor_id,typ,payload=None,ack='NOT_APPLICABLE',source='ONLINE',event_time=None,eid=None,seq=0):
    eid=eid or str(uuid.uuid4());
    if s.get(Event,eid): metrics['duplicate_events_ignored']+=1; return None
    e=Event(id=eid,incident_id=inc,actor_type=actor_type,actor_id=actor_id,event_type=typ,event_time=event_time or UTC(),received_time=UTC(),sequence=seq,source_mode=source,payload_json=json.dumps(payload or {}),ack_state=ack); s.add(e); return e

def choose_centre(lat,lon):
    opts=[]
    for c in centres:
        st='OFFLINE' if c['id']=='CTRL-A' and chaos['ctrl_a_offline'] else c['status']
        if st=='OFFLINE': continue
        dist=0 if lat is None or lon is None else math.hypot(lat-c['latitude'],lon-c['longitude'])*111
        opts.append((dist+c['load']*2+(15 if st=='DEGRADED' else 0),c['id']))
    return min(opts)[1] if opts else None

def safety_assignment(s,r:Responder,inc:Incident):
    if r.status in ('BUSY','UNKNOWN','OFFLINE','UNAVAILABLE') or r.current_incident_id:
        rule='INV-001' if r.status=='UNKNOWN' else 'INV-002'; reason=f'{r.id} has unresolved ownership of {r.current_incident_id or "another mission"}.'
        d=SafetyDecision(id=str(uuid.uuid4()),incident_id=inc.id,allowed=False,rule_id=rule,reason=reason,evidence=f'status={r.status}, current_incident={r.current_incident_id}',recommended_next_step='Resolve ownership or choose a confirmed AVAILABLE responder.'); s.add(d); metrics['unsafe_assignments_blocked']+=1; log(s,inc.id,'SYSTEM','INVARIANT_ENGINE','ACTION_BLOCKED',{'rule_id':rule,'reason':reason}); return d
    return None

app=FastAPI(title='AidLine',version='1.2')
EVIDENCE_DIR=os.path.join(os.path.dirname(__file__),'..','evidence'); os.makedirs(EVIDENCE_DIR,exist_ok=True)
app.mount('/evidence',StaticFiles(directory=EVIDENCE_DIR),name='evidence')
# Restrict browser origins by default. Override with a comma-separated
# CORS_ORIGINS value for LAN testing or a deployed frontend.
CORS_ORIGINS = [
    origin.strip().rstrip('/')
    for origin in os.getenv(
        'CORS_ORIGINS',
        'http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173',
    ).split(',')
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=['GET', 'POST', 'OPTIONS'],
    allow_headers=['Authorization', 'Content-Type', 'X-Request-ID'],
    expose_headers=['X-Request-ID'],
)

@app.middleware('http')
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy', 'camera=(self), microphone=(self), geolocation=(self)')
    return response

@app.middleware('http')
async def request_id_and_logging(request: Request, call_next):
    rid = request.headers.get('x-request-id') or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        log_event(rid, path=request.url.path, method=request.method, error=str(exc), status=500)
        raise
    response.headers['x-request-id'] = rid
    log_event(rid, path=request.url.path, method=request.method, status=response.status_code,
               duration_ms=round((time.perf_counter()-start)*1000, 1))
    return response

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    # Meaningful, consistent error shape instead of FastAPI's bare default,
    # with the request id attached so a citizen/operator can report it.
    from fastapi.responses import JSONResponse
    rid = request.headers.get('x-request-id', 'unknown')
    detail = exc.detail if isinstance(exc.detail, dict) else {'message': exc.detail}
    return JSONResponse(status_code=exc.status_code, content={'error': detail, 'request_id': rid})

# ---- auth -------------------------------------------------------------
class DemoLoginIn(BaseModel):
    role: Literal['CITIZEN','RESPONDER','CONTROL_OPERATOR','ADMIN']
    actor_id: str = Field(min_length=1, max_length=40)
    display_name: str = ''

@app.post('/api/auth/demo-login')
def demo_login(x: DemoLoginIn):
    """Issues a real signed JWT for the chosen role. This exists because the
    spec explicitly calls for demo accounts / a role selector for the
    hackathon build. It is a shortcut around identity verification, not
    around the RBAC token format — production replaces this single endpoint
    with real credential checks and keeps every downstream guard as-is."""
    if not DEMO_AUTH_ENABLED:
        raise HTTPException(403, 'Demo auth is disabled in this environment.')
    token = issue_token(x.actor_id, x.role, x.display_name)
    return {'token': token, 'role': x.role, 'actor_id': x.actor_id, 'expires_in': 12*3600}

@app.get('/api/auth/me')
def auth_me(principal: Principal = Depends(require_auth)):
    return {'actor_id': principal.actor_id, 'role': principal.role, 'name': principal.name}
@app.on_event('startup')
def seed():
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        for rid in ['R7','R8','R9']:
            if not s.get(Responder,rid): s.add(Responder(id=rid,name=f'Rescue Team {rid}'))
        s.commit()
class IncidentIn(BaseModel):
    emergency_type:str='Flood'; location:str; latitude:float|None=None; longitude:float|None=None; people_count:int=Field(1,ge=1,le=500); description:str=''; severity:int=Field(5,ge=1,le=10); client_event_id:str|None=None
class AssignIn(BaseModel): responder_id:str
class ActionIn(BaseModel): event_type:Literal['MISSION_ACKNOWLEDGED','EN_ROUTE','ARRIVED','RESCUED']; event_id:str|None=None; event_time:datetime|None=None; source_mode:str='ONLINE'; local_sequence:int=0
class AccessConstraintIn(BaseModel):
    road:str=Field(min_length=2,max_length=160); area:str=Field('',max_length=160); status:Literal['BLOCKED','LIMITED','OPEN']='BLOCKED'; note:str=Field('',max_length=800); reported_by:str=Field('NGO / field partner',max_length=80); evidence_id:str|None=None; latitude:float|None=Field(None,ge=-90,le=90); longitude:float|None=Field(None,ge=-180,le=180)
class AccessVerifyIn(BaseModel):
    # actor_id is NOT accepted from the client anymore (see verify_access_constraint) —
    # it is derived from the authenticated JWT principal. Field kept absent on purpose.
    verdict:Literal['CONFIRM_BLOCKED','MARK_PASSABLE','DISPUTE']; note:str=Field('',max_length=500)
class EvidenceIn(BaseModel):
    data_url:str; kind:Literal['SOS','ROAD_HAZARD']='SOS'; incident_id:str|None=None; source:str='CITIZEN'; context:str=Field('',max_length=800)
class BridgeMessageIn(BaseModel):
    # sender_role / sender_id are NOT trusted from the client — see post_bridge,
    # which derives both from the authenticated principal (or 'CITIZEN' for an
    # unauthenticated caller, since anonymous SOS/bridge use must keep working).
    text:str=Field(min_length=1,max_length=500)
def _valid_mapbox_server_token() -> str | None:
    token = os.getenv('MAPBOX_TOKEN', '').strip()
    return token if token.startswith(('pk.', 'sk.')) else None

@app.get('/health')
def health(): return {'status':'ONLINE','database':'ONLINE','ml':'OFFLINE' if chaos['ml_offline'] else 'ONLINE','llm':'OFFLINE' if chaos['llm_offline'] else ('ONLINE' if llm_configured() else 'CONFIG_REQUIRED'),'map_provider':'OFFLINE' if chaos['map_offline'] else ('ONLINE' if _valid_mapbox_server_token() else 'DEGRADED'),'websocket':'ONLINE'}

class RouteRiskIn(BaseModel):
    origin_lat:float; origin_lon:float; dest_lat:float; dest_lon:float; incident_id:str|None=None
@app.post('/api/route-risk')
async def route_risk(x:RouteRiskIn):
    """Route-risk engine: builds a route (Mapbox if configured, else a
    labeled straight-line fallback) and checks it against recorded hazard
    reports. Deliberately unauthenticated-readable like the map itself;
    it never claims certainty either way (see route_risk.py)."""
    token=_valid_mapbox_server_token()
    with Session(engine) as s:
        hazards=[ser_access(c) for c in s.query(AccessConstraint).order_by(AccessConstraint.created_at.desc()).all()]
    result=await compute_route_risk((x.origin_lat,x.origin_lon),(x.dest_lat,x.dest_lon),hazards,token,chaos['map_offline'])
    return result
@app.get('/api/state')
def state():
    with Session(engine) as s: return {'incidents':[ser_inc(x) for x in s.query(Incident).order_by(Incident.created_at.desc()).all()],'responders':[ser_resp(x) for x in s.query(Responder).all()],'chaos':chaos,'centres':[{**c,'status':('OFFLINE' if c['id']=='CTRL-A' and chaos['ctrl_a_offline'] else c['status'])} for c in centres],'metrics':metrics}
def _analyze_evidence_record(eid:str,raw:bytes,mime:str,context:str):
    analysis=analyze_emergency_image(raw,mime,context)
    with Session(engine) as s:
        row=s.get(Evidence,eid)
        if not row: return
        row.ai_analysis_state=analysis.get('analysis_state','HUMAN_REVIEW_REQUIRED')
        row.ai_summary=analysis.get('summary','')
        row.ai_issue_type=analysis.get('issue_type')
        row.ai_severity=analysis.get('severity')
        row.ai_access_assessment=analysis.get('access_assessment')
        row.ai_observations_json=json.dumps(analysis.get('observations') or [])
        row.ai_confidence=analysis.get('confidence')
        row.ai_model=analysis.get('model')
        row.ai_analyzed_at=UTC()
        s.commit()
    if analysis.get('analysis_state')!='GROQ_ANALYZED': metrics['llm_fallback_count']+=1

@app.post('/api/evidence')
async def add_evidence(x:EvidenceIn, background_tasks:BackgroundTasks):
    try:
        header,encoded=x.data_url.split(',',1); mime=header.split(';')[0].split(':')[1]
        ext={'image/jpeg':'jpg','image/png':'png','image/webp':'webp'}.get(mime,'jpg')
        raw=base64.b64decode(encoded,validate=True)
        if len(raw)>5_000_000: raise HTTPException(413,'Evidence image is too large')
    except HTTPException: raise
    except Exception: raise HTTPException(400,'Invalid image evidence')
    import hashlib
    file_hash='sha256:'+hashlib.sha256(raw).hexdigest()
    eid='EVD-'+uuid.uuid4().hex[:10].upper(); filename=f'{eid}.{ext}'
    with open(os.path.join(EVIDENCE_DIR,filename),'wb') as f:f.write(raw)

    # Persist immediately so evidence/SOS delivery never waits on the AI provider.
    # Groq analysis runs after the HTTP response and Control/Responder polling
    # picks up the result a few seconds later.
    ai_state='HUMAN_REVIEW_REQUIRED' if chaos['llm_offline'] or not llm_configured() else 'ANALYZING'
    ai_summary='LLM service is currently offline. Review the image manually.' if chaos['llm_offline'] else ('Groq Vision is not configured. Review the image manually.' if not llm_configured() else 'Groq Vision analysis is running…')
    with Session(engine) as s:
        row=Evidence(
            id=eid,kind=x.kind,incident_id=x.incident_id,source=x.source,
            created_at=UTC(),url=f'/evidence/{filename}',verification_state='UNVERIFIED',
            sha256=file_hash,original_filename=filename,stored_filename=filename,
            mime_type=mime,size_bytes=len(raw),
            ai_analysis_state=ai_state,ai_summary=ai_summary,
            ai_issue_type='UNKNOWN' if ai_state!='ANALYZING' else None,
            ai_severity='UNKNOWN' if ai_state!='ANALYZING' else None,
            ai_access_assessment='UNCERTAIN' if ai_state!='ANALYZING' else None,
            ai_observations_json='[]',ai_confidence=0.0 if ai_state!='ANALYZING' else None,
            ai_model=(os.getenv('GROQ_VISION_MODEL') or 'qwen/qwen3.8-27b') if ai_state=='ANALYZING' else None,
            ai_analyzed_at=UTC() if ai_state!='ANALYZING' else None,
        )
        s.add(row); s.commit(); s.refresh(row); item=ser_evidence(row)
    if ai_state=='ANALYZING': background_tasks.add_task(_analyze_evidence_record,eid,raw,mime,x.context)
    else: metrics['llm_fallback_count']+=1
    await hub.emit('evidence_added',item); return item

@app.post('/api/evidence/{eid}/analyze')
async def reanalyze_evidence(eid:str,principal:Principal=Depends(require_operator_or_responder)):
    with Session(engine) as s:
        row=s.get(Evidence,eid)
        if not row: raise HTTPException(404,'Evidence not found')
        path=os.path.join(EVIDENCE_DIR,row.stored_filename)
        try:
            with open(path,'rb') as f: raw=f.read()
        except OSError:
            raise HTTPException(404,'Evidence file is unavailable')
        analysis=({'analysis_state':'HUMAN_REVIEW_REQUIRED','summary':'LLM service is currently offline. Review the image manually.','issue_type':'UNKNOWN','severity':'UNKNOWN','access_assessment':'UNCERTAIN','observations':[],'confidence':0.0,'model':None} if chaos['llm_offline'] else analyze_emergency_image(raw,row.mime_type or 'image/jpeg','Manual re-analysis requested from AidLine'))
        row.ai_analysis_state=analysis.get('analysis_state','HUMAN_REVIEW_REQUIRED')
        row.ai_summary=analysis.get('summary','')
        row.ai_issue_type=analysis.get('issue_type')
        row.ai_severity=analysis.get('severity')
        row.ai_access_assessment=analysis.get('access_assessment')
        row.ai_observations_json=json.dumps(analysis.get('observations') or [])
        row.ai_confidence=analysis.get('confidence')
        row.ai_model=analysis.get('model')
        row.ai_analyzed_at=UTC()
        s.commit(); s.refresh(row); item=ser_evidence(row)
    await hub.emit('evidence_analyzed',item); return item
@app.get('/api/evidence')
def get_evidence(incident_id:str|None=None):
    with Session(engine) as s:
        q=s.query(Evidence)
        if incident_id: q=q.filter(Evidence.incident_id==incident_id)
        return [ser_evidence(e) for e in q.order_by(Evidence.created_at.desc()).all()]
@app.get('/api/incidents/{iid}/bridge')
def get_bridge(iid:str):
    with Session(engine) as s:
        return [ser_bridge(m) for m in s.query(BridgeMessage).filter(BridgeMessage.incident_id==iid).order_by(BridgeMessage.created_at).all()]
@app.post('/api/incidents/{iid}/bridge')
async def post_bridge(iid:str,x:BridgeMessageIn,principal:Optional[Principal]=Depends(get_principal)):
    """Rescue Bridge messages are attributed server-side and persisted in SQL."""
    with Session(engine) as s:
        inc=s.get(Incident,iid)
        if not inc: raise HTTPException(404,'Incident not found')
        if principal is None or principal.role=='CITIZEN':
            sender_role,sender_id='CITIZEN',(principal.actor_id if principal else 'Citizen')
        elif principal.role=='RESPONDER':
            if inc.assigned_responder!=principal.actor_id:
                raise HTTPException(403,'You are not the responder assigned to this incident.')
            sender_role,sender_id='RESPONDER',principal.actor_id
        elif principal.role in ('CONTROL_OPERATOR','ADMIN'):
            sender_role,sender_id='CONTROL',principal.actor_id
        else:
            raise HTTPException(403,'This role cannot post to the Rescue Bridge.')
        row=BridgeMessage(id='MSG-'+uuid.uuid4().hex[:8].upper(),incident_id=iid,sender_role=sender_role,sender_id=sender_id,text=x.text,created_at=UTC())
        s.add(row); s.commit(); s.refresh(row); item=ser_bridge(row)
    await hub.emit('bridge_message',item); return item

@app.get('/api/access-constraints')
def get_access_constraints():
    with Session(engine) as s:
        return [ser_access(c) for c in s.query(AccessConstraint).order_by(AccessConstraint.created_at.desc()).all()]
@app.post('/api/access-constraints/{cid}/verify')
async def verify_access_constraint(cid:str,x:AccessVerifyIn,principal:Principal=Depends(require_operator_or_responder)):
    with Session(engine) as s:
        row=s.get(AccessConstraint,cid)
        if not row: raise HTTPException(404,'Access report not found')
        prior=row.status
        if x.verdict=='CONFIRM_BLOCKED': row.status='BLOCKED'; row.evidence_state='RESPONDER_VERIFIED'
        elif x.verdict=='MARK_PASSABLE':
            row.status='OPEN'; row.evidence_state='RESPONDER_VERIFIED' if prior=='OPEN' else 'DISPUTED'
        else: row.evidence_state='DISPUTED'
        row.verification_note=x.note; row.verified_by=principal.actor_id; row.verified_at=UTC()
        if row.evidence_id:
            ev=s.get(Evidence,row.evidence_id)
            if ev:
                ev.verification_state={'CONFIRM_BLOCKED':'HUMAN_CONFIRMED','MARK_PASSABLE':'HUMAN_OVERRIDDEN','DISPUTE':'DISPUTED'}[x.verdict]
        s.commit(); s.refresh(row); item=ser_access(row)
    await hub.emit('access_constraint_changed',item); return item
@app.post('/api/access-constraints')
async def add_access_constraint(x:AccessConstraintIn):
    with Session(engine) as s:
        row=AccessConstraint(id=str(uuid.uuid4()),**x.model_dump(),created_at=UTC(),evidence_state='FIELD_REPORTED')
        s.add(row); s.commit(); s.refresh(row); item=ser_access(row)
    await hub.emit('access_constraint_changed',item)
    return item

@app.post('/api/incidents')
async def create_inc(x:IncidentIn):
    with Session(engine) as s:
        iid='INC-'+uuid.uuid4().hex[:6].upper(); centre=choose_centre(x.latitude,x.longitude)
        if not centre: raise HTTPException(503,'No operational control centre')
        inc=Incident(id=iid,**x.model_dump(exclude={'client_event_id'}),control_centre_id=centre,status='CONTROL_ROOM_RECEIVED'); s.add(inc); log(s,iid,'VICTIM','VICTIM','SOS_CREATED',{'local':True},eid=x.client_event_id); log(s,iid,'SYSTEM','ROUTER','SOS_RECEIVED'); log(s,iid,'SYSTEM','ROUTER','CONTROL_CENTRE_SELECTED',{'centre':centre}); s.commit(); out=ser_inc(inc)
    await hub.emit('state_changed',out); return out
@app.post('/api/incidents/{iid}/assign')
async def assign(iid:str,x:AssignIn,principal:Principal=Depends(require_operator)):
    with Session(engine) as s:
        inc=s.get(Incident,iid); r=s.get(Responder,x.responder_id)
        if not inc or not r: raise HTTPException(404,'Incident or responder not found')
        # Ownership conflict: the incident itself already belongs to a different
        # responder. This is distinct from safety_assignment's responder-capacity
        # check below — it's about two operators racing to (re)assign the SAME
        # incident, not about whether the new responder is free. Both attempted
        # actions are preserved in the Event ledger; neither silently wins.
        if inc.assigned_responder and inc.assigned_responder!=r.id and inc.status!='CONTROL_ROOM_RECEIVED':
            log(s,iid,'CONTROL',principal.actor_id,'ASSIGNMENT_CONFLICT_ATTEMPTED',{'attempted_responder':r.id,'current_responder':inc.assigned_responder})
            s.add(ExceptionRow(id=str(uuid.uuid4()),incident_id=iid,type='RESOURCE_OWNERSHIP_CONFLICT',detail=f'{principal.actor_id} attempted to assign {r.id}, but {inc.assigned_responder} already owns this incident.'))
            s.commit()
            raise HTTPException(409,{'allowed':False,'rule_id':'RESOURCE_OWNERSHIP_CONFLICT','reason':f'Incident is already owned by {inc.assigned_responder}.','recommended_next_step':'Resolve ownership (release or confirm the existing responder) before reassigning.'})
        blocked=safety_assignment(s,r,inc)
        if blocked: s.commit(); raise HTTPException(409,{'allowed':False,'rule_id':blocked.rule_id,'reason':blocked.reason,'evidence':blocked.evidence,'recommended_next_step':blocked.recommended_next_step})
        inc.assigned_responder=r.id; inc.status='TEAM_ASSIGNED'; inc.truth_state='UNKNOWN'; r.status='UNKNOWN'; r.current_incident_id=iid; inc.updated_at=UTC(); log(s,iid,'CONTROL','OPERATOR','RESPONDER_ASSIGNED',{'responder':r.id}); log(s,iid,'SYSTEM','DISPATCH','ASSIGNMENT_DELIVERED',{'responder':r.id},ack='PENDING'); metrics['unknown_states_created']+=1; s.commit(); out=ser_inc(inc)
    await hub.emit('state_changed',out); return out
@app.post('/api/incidents/{iid}/action')
async def action(iid:str,x:ActionIn,principal:Principal=Depends(require_responder)):
    with Session(engine) as s:
        inc=s.get(Incident,iid)
        if not inc or not inc.assigned_responder: raise HTTPException(404,'Mission not found')
        r=s.get(Responder,inc.assigned_responder)
        # Identity binding: the JWT's own actor_id must be the responder this
        # mission is assigned to. A dropdown/body value is never trusted for
        # this — one responder's token cannot mutate another's mission.
        if principal.role!='ADMIN' and principal.actor_id!=r.id:
            raise HTTPException(403,f'Token identity {principal.actor_id} is not the responder assigned to this mission ({r.id}).')
        if x.event_id and s.get(Event,x.event_id): metrics['duplicate_events_ignored']+=1; return {'classification':'DUPLICATE','incident':ser_inc(inc)}
        if x.source_mode=='OFFLINE_SYNC' and x.event_time and inc.updated_at.replace(tzinfo=timezone.utc if inc.updated_at.tzinfo is None else inc.updated_at.tzinfo)>x.event_time:
            # lifecycle events remain reconcilable if monotonic; never regress rescued
            if inc.status=='RESCUED' and x.event_type!='RESCUED':
                log(s,iid,'RESPONDER',r.id,x.event_type,source='OFFLINE_SYNC',event_time=x.event_time,eid=x.event_id,seq=x.local_sequence); metrics['late_events_reconciled']+=1; s.commit(); return {'classification':'SUPERSEDED','incident':ser_inc(inc)}
        log(s,iid,'RESPONDER',r.id,x.event_type,source=x.source_mode,event_time=x.event_time,eid=x.event_id,seq=x.local_sequence)
        if x.event_type not in VALID_TRANSITIONS.get(inc.status,set()):
            # Recorded, not silently dropped and not applied: the event stays in
            # the ledger (above) so Control can see exactly what was attempted.
            s.add(ExceptionRow(id=str(uuid.uuid4()),incident_id=iid,type='OUT_OF_ORDER_EVENT',detail=f'Rejected {x.event_type} while incident was {inc.status}.'))
            s.commit()
            raise HTTPException(409,{'classification':'OUT_OF_ORDER_EVENT','message':f'{x.event_type} is not a valid transition from {inc.status}.'})
        if x.event_type=='MISSION_ACKNOWLEDGED' and chaos['drop_ack'] and r.id=='R7':
            inc.truth_state='UNKNOWN'; r.status='UNKNOWN'; log(s,iid,'SYSTEM','EXCEPTION_ENGINE','EXCEPTION_DETECTED',{'type':'LOST_ACKNOWLEDGEMENT'}); s.add(ExceptionRow(id=str(uuid.uuid4()),incident_id=iid,type='LOST_ACKNOWLEDGEMENT',detail='Mission acceptance occurred at responder, but ACK was intentionally dropped.')); s.commit(); out=ser_inc(inc); classification='INSUFFICIENT_EVIDENCE'
        else:
            inc.status=x.event_type; inc.truth_state='CONFIRMED'; inc.updated_at=UTC(); r.status='BUSY';
            if x.event_type=='RESCUED': r.status='AVAILABLE'; r.current_incident_id=None; log(s,iid,'SYSTEM','DISPATCH','RESPONDER_RELEASED',{'responder':r.id})
            s.commit(); out=ser_inc(inc); classification='SAFE_TO_APPLY'
    await hub.emit('state_changed',out); return {'classification':classification,'incident':out}
@app.get('/api/incidents/{iid}/events')
def events(iid:str):
    with Session(engine) as s: return [{'id':e.id,'event_type':e.event_type,'actor_id':e.actor_id,'event_time':e.event_time.isoformat(),'received_time':e.received_time.isoformat(),'source_mode':e.source_mode,'ack_state':e.ack_state,'payload':json.loads(e.payload_json)} for e in s.query(Event).filter(Event.incident_id==iid).order_by(Event.received_time).all()]
@app.get('/api/exceptions')
def exceptions():
    with Session(engine) as s:return [{'id':e.id,'incident_id':e.incident_id,'type':e.type,'detail':e.detail,'resolved':e.resolved} for e in s.query(ExceptionRow).order_by(ExceptionRow.created_at.desc()).all()]
@app.get('/api/safety')
def safety():
    with Session(engine) as s:return [{'incident_id':d.incident_id,'allowed':d.allowed,'rule_id':d.rule_id,'reason':d.reason,'evidence':d.evidence,'recommended_next_step':d.recommended_next_step} for d in s.query(SafetyDecision).order_by(SafetyDecision.created_at.desc()).limit(30).all()]
@app.get('/api/decision-plans')
def plans():
    with Session(engine) as s:
        incs=s.query(Incident).filter(Incident.status!='RESCUED').all(); rs=[r for r in s.query(Responder).all() if r.status=='AVAILABLE' and not r.current_incident_id]
        ranked=[]
        for i in incs:
            age=max(0,(UTC()-i.created_at.replace(tzinfo=timezone.utc if i.created_at.tzinfo is None else i.created_at.tzinfo)).total_seconds()/60); deterministic=min(100, i.severity*8+i.people_count*2+min(age,20)); risk=min(.95,(i.severity/10)*.55+min(i.people_count/20,.25)+(.15 if chaos['stale_data'] else 0)); ranked.append((deterministic+risk*15,i,risk))
        ranked.sort(reverse=True,key=lambda z:z[0]); assignments=[]
        for (_,i,risk),r in zip(ranked,rs): assignments.append({'responder':r.id,'incident':i.id,'urgency':round(min(100,_),1),'escalation_risk':None if chaos['ml_offline'] else round(risk,2)})
        metrics['decision_plans_produced']+=1
        return {'mode':'DETERMINISTIC_FALLBACK' if chaos['ml_offline'] else 'HYBRID_SAFE','assignments':assignments,'waiting':[i.id for _,i,_ in ranked[len(rs):]],'why':'Unsafe responders are filtered before ranking. Urgency uses operational severity, people affected and incident age; ML-style escalation risk is only an advisory factor.','tradeoff':'Incidents beyond confirmed safe capacity wait for manual reassessment.'}
@app.post('/api/chaos/{action}')
async def set_chaos(action:str,principal:Principal=Depends(require_operator)):
    mapping={'drop-r7-ack':'drop_ack','disconnect-r7':'disconnect_r7','delay-r7':'delay_r7','remove-r8':'r8_unavailable','stale-data':'stale_data','kill-primary':'ctrl_a_offline','kill-ml':'ml_offline','kill-llm':'llm_offline','kill-map':'map_offline'}
    if action=='restore-all':
        for k in chaos: chaos[k]=False
        with Session(engine) as s:
            r=s.get(Responder,'R8');
            if r and not r.current_incident_id:r.status='AVAILABLE'
            s.commit()
    elif action=='compound': chaos.update(drop_ack=True,disconnect_r7=True,r8_unavailable=True,llm_offline=True)
    elif action=='sos-surge':
        for n in range(5): await create_inc(IncidentIn(emergency_type='Flood',location=f'Flood Sector {n+1}',people_count=2+n,severity=5+n%4,description='Synthetic surge incident'))
    elif action in mapping:
        k=mapping[action]; chaos[k]=not chaos[k]
        if k=='r8_unavailable':
            with Session(engine) as s:
                r=s.get(Responder,'R8'); r.status='UNAVAILABLE' if chaos[k] else ('BUSY' if r.current_incident_id else 'AVAILABLE'); s.commit()
    else: raise HTTPException(404,'Unknown chaos action')
    await hub.emit('chaos_changed',chaos); return chaos
@app.post('/api/reset')
async def reset(principal:Principal=Depends(require_operator)):
    with Session(engine) as s:
        s.query(BridgeMessage).delete(); s.query(Evidence).delete(); s.query(AccessConstraint).delete()
        s.query(Event).delete(); s.query(ExceptionRow).delete(); s.query(SafetyDecision).delete(); s.query(Incident).delete()
        for r in s.query(Responder).all(): r.status='AVAILABLE'; r.current_incident_id=None
        s.commit()
    for k in chaos: chaos[k]=False
    for k in metrics: metrics[k]=0
    await hub.emit('reset',{}); return {'ok':True}
@app.get('/api/incidents/{iid}/analyze')
def analyze_incident(iid:str):
    with Session(engine) as s:
        inc=s.get(Incident,iid)
        if not inc: raise HTTPException(404,'Incident not found')
        nearby=[]
        for row in s.query(AccessConstraint).order_by(AccessConstraint.created_at.desc()).all():
            c=ser_access(row)
            if inc.latitude is not None and inc.longitude is not None and c.get('latitude') is not None and c.get('longitude') is not None:
                km=math.hypot(inc.latitude-c['latitude'],inc.longitude-c['longitude'])*111
                if km<=8: nearby.append({**c,'distance_km':round(km,1)})
        signals=[]
        if inc.truth_state!='CONFIRMED': signals.append(f'Incident truth state is {inc.truth_state}.')
        if not inc.assigned_responder: signals.append('No responder is assigned yet.')
        if inc.people_count>=5: signals.append(f'{inc.people_count} people are reported affected.')
        if inc.severity>=8: signals.append(f'Operational severity is {inc.severity}/10.')
        if nearby: signals.append(f'{len(nearby)} access report(s) are within approximately 8 km.')
        questions=[]
        if not inc.description.strip(): questions.append('Ask the citizen for a concise description of immediate hazards.')
        if inc.latitude is None: questions.append('Confirm a precise location or landmark before route planning.')
        if any(c.get('evidence_state') in ('FIELD_REPORTED','DISPUTED') for c in nearby): questions.append('Verify nearby access reports with a responder before treating them as route truth.')
        mode='DETERMINISTIC_FALLBACK' if chaos['llm_offline'] or not llm_configured() else 'LLM_ADVISORY_AVAILABLE'
        return {'incident_id':iid,'mode':mode,'verified':False,'summary':f'{inc.emergency_type} incident at {inc.location}; status {inc.status.replace("_"," ").lower()}.','signals':signals or ['No additional operational escalation signal detected from currently recorded evidence.'],'questions':questions or ['Continue normal acknowledgement and mission-state verification.'],'nearby_access':nearby[:5],'evidence_basis':['incident record','responder ownership state','truth state','field access reports'],'safety_note':'Advisory only. AidLine invariants and the human operator remain authoritative.'}

@app.post('/api/llm/extract')
def llm_extract(body:dict):
    text=str(body.get('text',''))
    if chaos['llm_offline']:
        metrics['llm_fallback_count']+=1
        # Force the provider helper down its local path without changing global env.
        low=text.lower()
        return {'mode':'DETERMINISTIC_FALLBACK','original':text,'suggested':{'emergency_type':'Flood' if 'water' in low or 'flood' in low else 'Other','people_count':next((int(w) for w in low.split() if w.isdigit()),None),'hazard':'Rapidly rising water' if 'rising' in low else None},'verified':False,'provider_note':'LLM disabled by Chaos Lab'}
    result=extract_incident_text(text)
    if result.get('mode')=='DETERMINISTIC_FALLBACK': metrics['llm_fallback_count']+=1
    return result
@app.websocket('/ws')
async def ws(w:WebSocket):
    await hub.connect(w)
    try:
        while True: await w.receive_text()
    except WebSocketDisconnect: hub.disconnect(w)

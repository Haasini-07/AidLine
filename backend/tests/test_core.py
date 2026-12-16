import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta
os.environ['DATABASE_URL']='sqlite:///./test.db'
os.environ.setdefault('APP_SECRET','aidline-unit-test-secret-32-bytes-minimum-2026')
os.environ['MAPBOX_TOKEN']=''
os.environ['LLM_API_KEY']=''
os.environ['GROQ_API_KEY']=''
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.main import app, engine
from app.models import AccessConstraint, BridgeMessage, Evidence
c=TestClient(app)

def token(role,actor_id='T1'):
    return c.post('/api/auth/demo-login',json={'role':role,'actor_id':actor_id}).json()['token']
def auth(role,actor_id='T1'):
    return {'Authorization':f'Bearer {token(role,actor_id)}'}

OP=lambda: auth('CONTROL_OPERATOR','OP1')
RESP=lambda: auth('RESPONDER','R7')
ADMIN=lambda: auth('ADMIN','A1')

def setup_function(): c.post('/api/reset',headers=ADMIN())
def test_health(): assert c.get('/health').status_code==200
def test_flow_and_invariant():
    i=c.post('/api/incidents',json={'location':'Sector A','people_count':4}).json(); assert i['status']=='CONTROL_ROOM_RECEIVED'
    assert c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=OP()).status_code==200
    j=c.post('/api/incidents',json={'location':'Sector B'}).json(); r=c.post(f"/api/incidents/{j['id']}/assign",json={'responder_id':'R7'},headers=OP()); assert r.status_code==409
    for a in ['MISSION_ACKNOWLEDGED','EN_ROUTE','ARRIVED','RESCUED']: assert c.post(f"/api/incidents/{i['id']}/action",json={'event_type':a},headers=RESP()).status_code==200
    assert c.get('/api/state').json()['responders'][0]['status']=='AVAILABLE'
def test_lost_ack_unknown():
    i=c.post('/api/incidents',json={'location':'A'}).json(); c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=OP()); c.post('/api/chaos/drop-r7-ack',headers=ADMIN()); x=c.post(f"/api/incidents/{i['id']}/action",json={'event_type':'MISSION_ACKNOWLEDGED'},headers=RESP()).json(); assert x['incident']['truth_state']=='UNKNOWN'
def test_duplicate_event():
    i=c.post('/api/incidents',json={'location':'A'}).json(); c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=OP()); payload={'event_type':'EN_ROUTE','event_id':'same'}; c.post(f"/api/incidents/{i['id']}/action",json=payload,headers=RESP()); assert c.post(f"/api/incidents/{i['id']}/action",json=payload,headers=RESP()).json()['classification']=='DUPLICATE'
def test_ml_llm_fallback_and_plans():
    c.post('/api/incidents',json={'location':'A','severity':9}); c.post('/api/chaos/kill-ml',headers=ADMIN()); assert c.get('/api/decision-plans').json()['mode']=='DETERMINISTIC_FALLBACK'; c.post('/api/chaos/kill-llm',headers=ADMIN()); assert c.post('/api/llm/extract',json={'text':'water rising fast 6 ppl'}).json()['mode']=='DETERMINISTIC_FALLBACK'

def test_auth_required_and_role_enforced():
    i=c.post('/api/incidents',json={'location':'A'}).json()
    # no token -> 401
    assert c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'}).status_code==401
    # wrong role -> 403
    assert c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=RESP()).status_code==403
    # correct role -> 200
    assert c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=OP()).status_code==200
def test_request_id_present():
    r=c.get('/health'); assert 'x-request-id' in r.headers

def test_route_risk_fallback_labels_mode():
    # No MAPBOX_TOKEN in test env -> must degrade to straight-line, never crash.
    c.post('/api/access-constraints',json={'road':'OMR Main Road','status':'BLOCKED','note':'flooded','latitude':13.01,'longitude':80.21})
    r=c.post('/api/route-risk',json={'origin_lat':13.00,'origin_lon':80.20,'dest_lat':13.02,'dest_lon':80.22}).json()
    assert r['mode']=='STRAIGHT_LINE_FALLBACK'
    assert 'safety_note' in r
    assert r['hazard_count']>=1
def test_route_risk_map_offline_chaos():
    c.post('/api/chaos/kill-map',headers=ADMIN())
    r=c.post('/api/route-risk',json={'origin_lat':13.00,'origin_lon':80.20,'dest_lat':13.02,'dest_lon':80.22}).json()
    assert r['mode']=='STRAIGHT_LINE_FALLBACK'
    c.post('/api/chaos/kill-map',headers=ADMIN())
def test_health_reports_map_provider():
    h=c.get('/health').json(); assert 'map_provider' in h

def test_evidence_has_sha256_and_verification_state():
    png_1x1='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
    e=c.post('/api/evidence',json={'data_url':png_1x1,'kind':'SOS'}).json()
    assert e['sha256'].startswith('sha256:'); assert e['verification_state']=='UNVERIFIED'
    assert e['ai_analysis_state']=='HUMAN_REVIEW_REQUIRED'; assert 'ai_summary' in e
def test_responder_cannot_act_on_another_responders_mission():
    i=c.post('/api/incidents',json={'location':'Sector A'}).json()
    c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=OP())
    r8=auth('RESPONDER','R8')
    resp=c.post(f"/api/incidents/{i['id']}/action",json={'event_type':'MISSION_ACKNOWLEDGED'},headers=r8)
    assert resp.status_code==403
    # the rightful responder can still act
    assert c.post(f"/api/incidents/{i['id']}/action",json={'event_type':'MISSION_ACKNOWLEDGED'},headers=RESP()).status_code==200
def test_out_of_order_transition_rejected():
    i=c.post('/api/incidents',json={'location':'Sector A'}).json()
    c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=OP())
    # skipping MISSION_ACKNOWLEDGED straight to EN_ROUTE must be rejected
    resp=c.post(f"/api/incidents/{i['id']}/action",json={'event_type':'EN_ROUTE'},headers=RESP())
    assert resp.status_code==409
    assert resp.json()['error']['classification']=='OUT_OF_ORDER_EVENT'
    # the rejected attempt is visible to Control as an exception, not silently dropped
    assert any(e['type']=='OUT_OF_ORDER_EVENT' and e['incident_id']==i['id'] for e in c.get('/api/exceptions').json())
def test_assignment_ownership_conflict_preserved():
    i=c.post('/api/incidents',json={'location':'Sector A'}).json()
    assert c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=OP()).status_code==200
    resp=c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R8'},headers=OP())
    assert resp.status_code==409
    assert resp.json()['error']['rule_id']=='RESOURCE_OWNERSHIP_CONFLICT'
    # original owner is untouched
    assert c.get('/api/state').json()['incidents'][0]['assigned_responder']=='R7'
def test_bridge_sender_identity_is_server_derived():
    i=c.post('/api/incidents',json={'location':'Sector A'}).json()
    c.post(f"/api/incidents/{i['id']}/assign",json={'responder_id':'R7'},headers=OP())
    # an unassigned responder cannot post to this incident's bridge
    r8=auth('RESPONDER','R8')
    assert c.post(f"/api/incidents/{i['id']}/bridge",json={'text':'hi'},headers=r8).status_code==403
    # the assigned responder can, and the response reflects their real identity
    # even though the client never sent sender_role/sender_id
    msg=c.post(f"/api/incidents/{i['id']}/bridge",json={'text':'On our way'},headers=RESP()).json()
    assert msg['sender_role']=='RESPONDER' and msg['sender_id']=='R7'
    # an anonymous (citizen) caller is always attributed as CITIZEN
    anon=c.post(f"/api/incidents/{i['id']}/bridge",json={'text':'Water rising'}).json()
    assert anon['sender_role']=='CITIZEN'
def test_access_verify_actor_id_comes_from_token():
    c.post('/api/access-constraints',json={'road':'Test Rd 2','status':'BLOCKED'})
    cid=c.get('/api/access-constraints').json()[0]['id']
    item=c.post(f'/api/access-constraints/{cid}/verify',json={'verdict':'CONFIRM_BLOCKED'},headers=OP()).json()
    assert item['verified_by']=='OP1'
def test_access_constraint_goes_stale_over_time():
    created=c.post('/api/access-constraints',json={'road':'Test Rd','status':'BLOCKED'}).json()
    items=c.get('/api/access-constraints').json(); assert items[0]['evidence_state']=='FIELD_REPORTED'
    # force staleness in the persisted SQL row; STALE itself remains derived at read time
    with Session(engine) as s:
        row=s.get(AccessConstraint,created['id'])
        row.created_at=datetime.now(timezone.utc)-timedelta(minutes=45)
        s.commit()
    items=c.get('/api/access-constraints').json(); assert items[0]['evidence_state']=='STALE'

def test_bridge_evidence_and_access_constraints_are_sql_persisted():
    incident=c.post('/api/incidents',json={'location':'Persistence Sector'}).json()
    msg=c.post(f"/api/incidents/{incident['id']}/bridge",json={'text':'Persist this message'}).json()
    png_1x1='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
    ev=c.post('/api/evidence',json={'data_url':png_1x1,'kind':'SOS','incident_id':incident['id']}).json()
    hazard=c.post('/api/access-constraints',json={'road':'Persistence Rd','status':'BLOCKED','evidence_id':ev['id']}).json()
    # A brand-new SQLAlchemy Session must see all three records; no module-level list is involved.
    engine.dispose()
    with Session(engine) as s:
        assert s.get(BridgeMessage,msg['id']).text=='Persist this message'
        assert s.get(Evidence,ev['id']).sha256==ev['sha256']
        assert s.get(AccessConstraint,hazard['id']).road=='Persistence Rd'
    assert any(x['id']==msg['id'] for x in c.get(f"/api/incidents/{incident['id']}/bridge").json())
    assert any(x['id']==ev['id'] for x in c.get('/api/evidence',params={'incident_id':incident['id']}).json())
    assert any(x['id']==hazard['id'] for x in c.get('/api/access-constraints').json())


def test_human_road_verdict_updates_linked_evidence_state():
    png_1x1='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
    ev=c.post('/api/evidence',json={'data_url':png_1x1,'kind':'ROAD_HAZARD','context':'Road appears flooded'}).json()
    hazard=c.post('/api/access-constraints',json={'road':'Vision Test Road','status':'BLOCKED','evidence_id':ev['id']}).json()
    assert c.post(f"/api/access-constraints/{hazard['id']}/verify",json={'verdict':'CONFIRM_BLOCKED'},headers=OP()).status_code==200
    refreshed=next(x for x in c.get('/api/evidence').json() if x['id']==ev['id'])
    assert refreshed['verification_state']=='HUMAN_CONFIRMED'

def test_evidence_reanalysis_endpoint_is_role_protected():
    png_1x1='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
    ev=c.post('/api/evidence',json={'data_url':png_1x1,'kind':'ROAD_HAZARD'}).json()
    assert c.post(f"/api/evidence/{ev['id']}/analyze").status_code==401
    out=c.post(f"/api/evidence/{ev['id']}/analyze",headers=OP())
    assert out.status_code==200 and 'ai_analysis_state' in out.json()

def test_groq_vision_json_is_normalized_without_becoming_truth(monkeypatch):
    import json as _json
    import app.llm_provider as lp
    class FakeResponse:
        def raise_for_status(self): pass
        def json(self):
            return {'choices':[{'message':{'content':_json.dumps({
                'summary':'Standing water visibly covers most of the roadway.',
                'issue_type':'FLOODING','severity':'HIGH','access_assessment':'BLOCKED',
                'observations':['Water covers road surface','A vehicle is stopped'], 'confidence':0.86,
            })}}]}
    monkeypatch.setenv('GROQ_API_KEY','fake-test-key')
    monkeypatch.setattr(lp.httpx.Client,'post',lambda self,*a,**k:FakeResponse())
    out=lp.analyze_emergency_image(b'not-a-real-jpeg-but-provider-is-mocked','image/jpeg','flood report')
    assert out['analysis_state']=='GROQ_ANALYZED'
    assert out['access_assessment']=='BLOCKED'
    assert out['severity']=='HIGH'
    assert 0 <= out['confidence'] <= 1


def test_evidence_background_vision_persists_summary(monkeypatch):
    import app.main as mainmod
    monkeypatch.setenv('GROQ_API_KEY','fake-test-key')
    monkeypatch.setattr(mainmod,'analyze_emergency_image',lambda *a,**k:{
        'analysis_state':'GROQ_ANALYZED','summary':'Debris visibly blocks part of the road.',
        'issue_type':'ROAD_OBSTRUCTION','severity':'MODERATE','access_assessment':'LIMITED',
        'observations':['Debris is visible on the carriageway'],'confidence':0.8,'model':'test-vision',
    })
    png_1x1='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
    ev=c.post('/api/evidence',json={'data_url':png_1x1,'kind':'ROAD_HAZARD','context':'debris'}).json()
    persisted=next(x for x in c.get('/api/evidence').json() if x['id']==ev['id'])
    assert persisted['ai_analysis_state']=='GROQ_ANALYZED'
    assert persisted['ai_access_assessment']=='LIMITED'
    assert 'Debris' in persisted['ai_summary']


def test_security_headers_and_restricted_cors():
    response = c.get('/health', headers={'Origin': 'http://localhost:5173'})
    assert response.status_code == 200
    assert response.headers.get('x-content-type-options') == 'nosniff'
    assert response.headers.get('x-frame-options') == 'DENY'
    assert response.headers.get('referrer-policy') == 'strict-origin-when-cross-origin'
    assert response.headers.get('access-control-allow-origin') == 'http://localhost:5173'

def test_unlisted_origin_is_not_reflected_by_cors():
    response = c.get('/health', headers={'Origin': 'https://untrusted.example'})
    assert response.status_code == 200
    assert response.headers.get('access-control-allow-origin') is None


def test_production_auth_rejects_template_secret():
    env = os.environ.copy()
    env['APP_SECRET'] = 'replace-with-unique-random-secret-at-least-32-characters'
    env['DEMO_AUTH_ENABLED'] = 'false'
    result = subprocess.run(
        [sys.executable, '-c', 'import app.auth'],
        cwd=os.path.dirname(__file__) + '/..',
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert 'requires APP_SECRET' in result.stderr

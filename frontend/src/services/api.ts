export const API_BASE=(import.meta.env.VITE_API_URL||'http://localhost:8000').replace(/\/$/,'');
const API=API_BASE;
export const WS=(import.meta.env.VITE_WS_URL||API.replace(/^http/,'ws')).replace(/\/$/,'');

// Auth must be isolated per browser tab. Using localStorage here caused the
// Control token to be overwritten whenever a Responder tab signed in (and
// vice-versa), producing confusing 401/403 failures while both UIs still
// looked logged in. sessionStorage survives refreshes but is tab-scoped.
const TOKEN_KEY='aidline_token';
const ROLE_KEY='aidline_role';
const ACTOR_KEY='aidline_actor_id';
export function getToken(){return sessionStorage.getItem(TOKEN_KEY)}
export function setToken(t:string|null){t?sessionStorage.setItem(TOKEN_KEY,t):sessionStorage.removeItem(TOKEN_KEY)}
export function getRole():string|null{return sessionStorage.getItem(ROLE_KEY)}
export function setRole(r:string|null){r?sessionStorage.setItem(ROLE_KEY,r):sessionStorage.removeItem(ROLE_KEY)}
export function getActorId():string|null{return sessionStorage.getItem(ACTOR_KEY)}
export function setActorId(a:string|null){a?sessionStorage.setItem(ACTOR_KEY,a):sessionStorage.removeItem(ACTOR_KEY)}

export class ApiError extends Error{status:number;requestId?:string;constructor(status:number,message:string,requestId?:string){super(message);this.status=status;this.requestId=requestId}}

export async function api<T>(path:string,opts?:RequestInit):Promise<T>{
  const token=getToken();
  const headers:Record<string,string>={'Content-Type':'application/json',...(opts?.headers as Record<string,string>||{})};
  if(token) headers['Authorization']=`Bearer ${token}`;
  let r:Response;
  try{r=await fetch(API+path,{...opts,headers})}
  catch{throw new ApiError(0,`Cannot reach AidLine backend at ${API}`)}
  if(!r.ok){
    let message=r.statusText||`HTTP ${r.status}`,requestId:string|undefined;
    try{
      const body=await r.json();
      const err=body?.error;
      message=err?.message||err?.reason||err?.detail||(typeof err==='string'?err:message);
      requestId=body?.request_id;
    }catch{}
    throw new ApiError(r.status,message,requestId);
  }
  if(r.status===204)return undefined as T;
  return r.json();
}

export async function demoLogin(role:string,actorId:string,displayName=''){
  const res=await api<{token:string;role:string;actor_id:string}>('/api/auth/demo-login',{method:'POST',body:JSON.stringify({role,actor_id:actorId,display_name:displayName})});
  setToken(res.token); setRole(res.role); setActorId(res.actor_id);
  // Remove stale credentials created by older builds so they cannot confuse
  // debugging in DevTools or future compatibility code.
  localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(ROLE_KEY); localStorage.removeItem(ACTOR_KEY);
  return res;
}
export function logout(){setToken(null);setRole(null);setActorId(null)}

export function assetUrl(path?:string|null){if(!path)return '';if(/^https?:\/\//.test(path))return path;return API_BASE+(path.startsWith('/')?path:`/${path}`)}

export type QueuedAction={iid:string;payload:{event_type:string;event_id:string;event_time:string;source_mode:string;local_sequence:number}};
const DB='crisistruth-offline', STORE='actions';
function openDB():Promise<IDBDatabase>{return new Promise((res,rej)=>{const r=indexedDB.open(DB,1);r.onupgradeneeded=()=>{if(!r.result.objectStoreNames.contains(STORE))r.result.createObjectStore(STORE,{keyPath:'payload.event_id'})};r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)})}
export async function getQueue():Promise<QueuedAction[]>{const db=await openDB();return new Promise((res,rej)=>{const r=db.transaction(STORE).objectStore(STORE).getAll();r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)})}
export async function putQueue(x:QueuedAction){const db=await openDB();return new Promise<void>((res,rej)=>{const r=db.transaction(STORE,'readwrite').objectStore(STORE).put(x);r.onsuccess=()=>res();r.onerror=()=>rej(r.error)})}
export async function clearQueue(){const db=await openDB();return new Promise<void>((res,rej)=>{const r=db.transaction(STORE,'readwrite').objectStore(STORE).clear();r.onsuccess=()=>res();r.onerror=()=>rej(r.error)})}

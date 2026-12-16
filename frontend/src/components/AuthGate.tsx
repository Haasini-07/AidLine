import { useEffect, useState } from 'react';
import { ShieldCheck } from 'lucide-react';
import { demoLogin, getRole, getToken, logout } from '../services/api';
import { ActionButton } from './ui';
import { useI18n } from '../i18n';

type Role = 'CONTROL_OPERATOR' | 'RESPONDER' | 'ADMIN' | 'CITIZEN';

const ROLE_LABEL: Record<Role, string> = {
  CONTROL_OPERATOR: 'Control Operator', RESPONDER: 'Responder', ADMIN: 'Administrator', CITIZEN: 'Citizen',
};

/**
 * AidLine demo auth gate. Real JWTs, issued by the backend's
 * /api/auth/demo-login — this is a shortcut around *identity verification*
 * for the hackathon build (per spec: "support demo accounts / role
 * selector"), not a shortcut around the RBAC token format. Swap this
 * component for a real login form later; every guarded endpoint downstream
 * is unaffected.
 */
export function AuthGate({ roles, actorIdPrefix, title, subtitle, children }: {
  roles: Role[]; actorIdPrefix: string; title: string; subtitle: string; children: React.ReactNode;
}) {
  const { t } = useI18n();
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [role, setRoleChoice] = useState<Role>(roles[0]);
  const [actorId, setActorId] = useState(actorIdPrefix);

  useEffect(() => {
    const r = getRole();
    setReady(!!getToken() && !!r && roles.includes(r as Role));
  }, [roles]);

  if (ready) return <>{children}</>;

  return (
    <main className="al-authgate">
      <div className="al-authgate__card">
        <ShieldCheck size={28} />
        <h1>{title}</h1>
        <p>{subtitle}</p>
        {roles.length > 1 && (
          <label>
            <span>{t('role')}</span>
            <select value={role} onChange={e => setRoleChoice(e.target.value as Role)}>
              {roles.map(r => <option key={r} value={r}>{r === 'CONTROL_OPERATOR' ? t('controlOperator') : r === 'RESPONDER' ? t('responder') : r === 'ADMIN' ? t('administrator') : t('citizen')}</option>)}
            </select>
          </label>
        )}
        <label>
          <span>{t('signInAs')}</span>
          <input value={actorId} onChange={e => setActorId(e.target.value)} maxLength={20} />
        </label>
        {err && <div className="al-authgate__err">{err}</div>}
        <ActionButton loading={busy} onClick={async () => {
          setBusy(true); setErr('');
          try { await demoLogin(role, actorId || actorIdPrefix); setReady(true); }
          catch (e) { setErr(e instanceof Error ? e.message : 'Sign-in failed'); }
          finally { setBusy(false); }
        }}>{t('enterAidLine')} {role === 'CONTROL_OPERATOR' ? t('controlOperator') : role === 'RESPONDER' ? t('responder') : role === 'ADMIN' ? t('administrator') : t('citizen')}</ActionButton>
        <small>{t('demoIdentity')}</small>
      </div>
    </main>
  );
}

export function SignOutButton() {
  const { t } = useI18n();
  return <button className="al-signout" onClick={() => { logout(); location.reload(); }}>{t('signOut')}</button>;
}

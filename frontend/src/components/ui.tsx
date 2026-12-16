import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { AlertTriangle, CheckCircle2, HelpCircle, Loader2, Wifi, WifiOff, X } from 'lucide-react';

/* ---------------------------------------------------------------
   StatusBadge / TruthBadge
   Two distinct badge families on purpose: operational status
   (SOS_CREATED, EN_ROUTE, RESCUED...) is not the same axis as
   epistemic truth state (CONFIRMED, UNKNOWN, DISPUTED, STALE...).
   Conflating them is exactly the kind of silent-certainty bug the
   truth engine exists to prevent, so the UI keeps them visually
   separate too.
--------------------------------------------------------------- */
const STATUS_TONE: Record<string, 'neutral' | 'progress' | 'success' | 'critical'> = {
  SOS_CREATED: 'critical', CONTROL_ROOM_RECEIVED: 'progress', TEAM_ASSIGNED: 'progress',
  MISSION_ACKNOWLEDGED: 'progress', EN_ROUTE: 'progress', ARRIVED: 'progress',
  RESCUED: 'success', CANCELLED: 'neutral',
};
export function StatusBadge({ status }: { status: string }) {
  const tone = STATUS_TONE[status] || 'neutral';
  return <span className={`al-badge al-badge--${tone}`}>{status.replaceAll('_', ' ')}</span>;
}

const TRUTH_TONE: Record<string, 'success' | 'warning' | 'critical' | 'neutral'> = {
  CONFIRMED: 'success', UNKNOWN: 'warning', STALE: 'warning', DISPUTED: 'critical',
  SUPERSEDED: 'neutral', FIELD_REPORTED: 'neutral', UNVERIFIED: 'neutral', RESPONDER_VERIFIED: 'success',
};
const TRUTH_ICON: Record<string, ReactNode> = {
  CONFIRMED: <CheckCircle2 size={12} />, UNKNOWN: <HelpCircle size={12} />, STALE: <HelpCircle size={12} />,
  DISPUTED: <AlertTriangle size={12} />,
};
export function TruthBadge({ state }: { state: string }) {
  const tone = TRUTH_TONE[state] || 'neutral';
  return <span className={`al-badge al-badge--${tone} al-badge--truth`}>{TRUTH_ICON[state]}{state.replaceAll('_', ' ')}</span>;
}

/* ---------------------------------------------------------------
   ActionButton / EmergencyButton
--------------------------------------------------------------- */
type BtnVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
export function ActionButton({
  variant = 'primary', loading, icon, children, className = '', ...rest
}: { variant?: BtnVariant; loading?: boolean; icon?: ReactNode; children?: ReactNode; className?: string } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button className={`al-btn al-btn--${variant} ${className}`} disabled={loading || rest.disabled} {...rest}>
      {loading ? <Loader2 className="al-spin" size={16} /> : icon}
      {children}
    </button>
  );
}
export function EmergencyButton({ onClick, disabled }: { onClick?: () => void; disabled?: boolean }) {
  return (
    <button className="al-emergency-btn" onClick={onClick} disabled={disabled} aria-label="Send SOS">
      <span className="al-emergency-btn__pulse" aria-hidden />
      <span className="al-emergency-btn__label">SOS</span>
    </button>
  );
}

/* ---------------------------------------------------------------
   ConnectionIndicator
--------------------------------------------------------------- */
export function ConnectionIndicator({ state }: { state: 'LIVE' | 'RECONNECTING' | 'OFFLINE' }) {
  const cfg = {
    LIVE: { icon: <Wifi size={13} />, label: 'Live', tone: 'success' },
    RECONNECTING: { icon: <Loader2 size={13} className="al-spin" />, label: 'Reconnecting…', tone: 'warning' },
    OFFLINE: { icon: <WifiOff size={13} />, label: 'Offline', tone: 'critical' },
  }[state];
  return <span className={`al-conn al-conn--${cfg.tone}`}>{cfg.icon}{cfg.label}</span>;
}

/* ---------------------------------------------------------------
   MetricPill / SectionHeader / EmptyState / Skeleton
--------------------------------------------------------------- */
export function MetricPill({ label, value, tone = 'neutral' }: { label: string; value: string | number; tone?: 'neutral' | 'critical' | 'success' | 'warning' }) {
  return <div className={`al-metric al-metric--${tone}`}><b>{value}</b><span>{label}</span></div>;
}
export function SectionHeader({ title, action }: { title: string; action?: ReactNode }) {
  return <div className="al-section-header"><h3>{title}</h3>{action}</div>;
}
export function EmptyState({ title, body, icon }: { title: string; body?: string; icon?: ReactNode }) {
  return <div className="al-empty">{icon}<b>{title}</b>{body && <span>{body}</span>}</div>;
}
export function Skeleton({ height = 16, width = '100%' }: { height?: number; width?: number | string }) {
  return <div className="al-skeleton" style={{ height, width }} />;
}

/* ---------------------------------------------------------------
   Modal / Drawer / SideSheet
--------------------------------------------------------------- */
export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  if (!open) return null;
  return (
    <div className="al-overlay" onMouseDown={onClose}>
      <div className="al-modal" onMouseDown={e => e.stopPropagation()} role="dialog" aria-modal="true" aria-label={title}>
        <div className="al-modal__head"><h3>{title}</h3><button className="al-iconbtn" onClick={onClose} aria-label="Close"><X size={16} /></button></div>
        <div className="al-modal__body">{children}</div>
      </div>
    </div>
  );
}
export function SideSheet({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  return (
    <div className={`al-sheet-overlay ${open ? 'is-open' : ''}`} onMouseDown={onClose} aria-hidden={!open}>
      <aside className={`al-sheet ${open ? 'is-open' : ''}`} onMouseDown={e => e.stopPropagation()}>
        <div className="al-modal__head"><h3>{title}</h3><button className="al-iconbtn" onClick={onClose} aria-label="Close"><X size={16} /></button></div>
        <div className="al-sheet__body">{children}</div>
      </aside>
    </div>
  );
}

/* ---------------------------------------------------------------
   Toast system (context + provider, no extra deps)
--------------------------------------------------------------- */
type Toast = { id: number; message: string; tone: 'neutral' | 'success' | 'warning' | 'critical' };
const ToastCtx = createContext<{ push: (message: string, tone?: Toast['tone']) => void } | null>(null);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const push = useCallback((message: string, tone: Toast['tone'] = 'neutral') => {
    const id = Date.now() + Math.random();
    setToasts(t => [...t, { id, message, tone }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 4200);
  }, []);
  return (
    <ToastCtx.Provider value={{ push }}>
      {children}
      <div className="al-toast-stack" aria-live="polite">
        {toasts.map(t => <div key={t.id} className={`al-toast al-toast--${t.tone}`}>{t.message}</div>)}
      </div>
    </ToastCtx.Provider>
  );
}
export function useToast() {
  const ctx = useContext(ToastCtx);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}

/* ---------------------------------------------------------------
   FilterBar / CommandBar (thin, composable — content is passed as children
   rather than baked in, since filters differ per page)
--------------------------------------------------------------- */
export function FilterBar({ children }: { children: ReactNode }) {
  return <div className="al-filterbar">{children}</div>;
}
export function CommandBar({ children }: { children: ReactNode }) {
  return <div className="al-commandbar">{children}</div>;
}

/* ---------------------------------------------------------------
   useReducedMotion — components that add their own motion (marker
   pulses, etc.) should check this instead of relying only on CSS.
--------------------------------------------------------------- */
export function usePrefersReducedMotion() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReduced(mq.matches);
    const fn = () => setReduced(mq.matches);
    mq.addEventListener('change', fn);
    return () => mq.removeEventListener('change', fn);
  }, []);
  return reduced;
}

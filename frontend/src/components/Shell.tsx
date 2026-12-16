import { NavLink, Outlet } from 'react-router-dom';
import { HeartPulse, Languages, Radio, ShieldCheck } from 'lucide-react';
import CustomCursor from './CustomCursor';
import { LANGUAGES, useI18n, type LanguageCode } from '../i18n';

export default function Shell() {
  const { language, setLanguage, t } = useI18n();
  return <div className="app">
    <CustomCursor />
    <header className="appHeader">
      <NavLink className="brand" to="/victim"><span className="logoMark"><HeartPulse size={18} /></span><span className="brandCopy"><b>AidLine</b><small>response network</small></span></NavLink>
      <div className="headerSignal"><Radio size={14} /><span>{t('liveCoordination')}</span></div>
      <nav className="portalNav"><NavLink to="/victim">{t('citizen')}</NavLink><NavLink to="/responder">{t('responder')}</NavLink><NavLink to="/control">{t('control')}</NavLink></nav>
      <label className="languagePicker" title={t('language')}><Languages size={15} /><select aria-label={t('language')} value={language} onChange={e => setLanguage(e.target.value as LanguageCode)}>{LANGUAGES.map(l => <option key={l.code} value={l.code}>{l.label}</option>)}</select></label>
      <span className="secureMark"><ShieldCheck size={16} /> {t('evidenceAware')}</span>
    </header>
    <Outlet />
  </div>;
}

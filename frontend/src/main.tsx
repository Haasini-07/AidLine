import React from 'react';import{createRoot}from'react-dom/client';import{BrowserRouter,Routes,Route,Navigate}from'react-router-dom';import Shell from'./components/Shell';import Victim from'./pages/Victim';import Control from'./pages/Control';import Responder from'./pages/Responder';import'./styles/tokens.css';import'./styles/ui.css';import'./styles/control.css';import'./style.css';import{ToastProvider}from'./components/ui';import{I18nProvider}from'./i18n';
createRoot(document.getElementById('root')!).render(<React.StrictMode><I18nProvider><ToastProvider><BrowserRouter><Routes><Route element={<Shell/>}><Route path="/victim" element={<Victim/>}/><Route path="/control" element={<Control/>}/><Route path="/responder" element={<Responder/>}/><Route path="*" element={<Navigate to="/control"/>}/></Route></Routes></BrowserRouter></ToastProvider></I18nProvider></React.StrictMode>);

// Installable shell support. The service worker deliberately excludes API,
// WebSocket and evidence traffic; emergency state must never be served stale.
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(error => {
      console.warn('AidLine offline shell could not be registered:', error);
    });
  });
}

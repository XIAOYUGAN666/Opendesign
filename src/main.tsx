import React from 'react';
import ReactDOM from 'react-dom/client';
import AppNav, { AppRole } from './features/chat/components/AppNav';
import { ChatLayout } from './components/ChatLayout';
import ModelConfigPage from './features/admin/pages/ModelConfigPage';
import PromptVersionPage from './features/admin/pages/PromptVersionPage';
import AuditPage from './features/admin/pages/AuditPage';
import AssistantConfigPanel from './features/agent/AssistantConfigPanel';
import './main.css';

function resolveRole(): AppRole {
  const fromStorage = (window.localStorage.getItem('app_role') || '').trim().toLowerCase();
  if (fromStorage === 'admin') {
    return 'admin';
  }
  return 'user';
}

function normalizePathname(pathname: string): string {
  const next = pathname.trim();
  if (!next) {
    return '/';
  }
  return next;
}

function renderPage(role: AppRole, pathname: string): React.ReactNode {
  const path = normalizePathname(pathname);
  if (path.startsWith('/admin') && role !== 'admin') {
    return <section data-testid="role-guard-denied">无权访问管理页面</section>;
  }

  if (path === '/admin/model-config') {
    return <ModelConfigPage />;
  }
  if (path === '/admin/prompt-version') {
    return <PromptVersionPage />;
  }
  if (path === '/admin/audit') {
    return <AuditPage />;
  }
  if (path === '/admin/experiments') {
    return <AssistantConfigPanel />;
  }
  return <ChatLayout />;
}

function RootApp() {
  const role = resolveRole();
  const pathname = normalizePathname(window.location.pathname);
  const isChat = pathname === '/' || pathname === '/index.html';

  return (
    <div data-testid="root-app" className="root-app-container">
      {!isChat && <AppNav role={role} currentPath={pathname} />}
      <div className="page-container">
        {renderPage(role, pathname)}
      </div>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <RootApp />
  </React.StrictMode>,
);

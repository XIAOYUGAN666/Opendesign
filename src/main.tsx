import React from 'react';
import ReactDOM from 'react-dom/client';
import AppNav, { AppRole } from './features/chat/components/AppNav';
import { ChatLayout } from './components/ChatLayout';
import AdminPage from './features/admin/pages/AdminPage';
import KnowledgeAdminPage from './features/admin/pages/KnowledgeAdminPage';
import ConnectorsPage from './features/connectors/pages/ConnectorsPage';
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

  if (path === '/admin/knowledge') {
    return <KnowledgeAdminPage />;
  }
  if (path === '/connectors') {
    return <ConnectorsPage />;
  }
  if (path === '/admin') {
    return <AdminPage />;
  }
  return <ChatLayout />;
}

function RootApp() {
  const role = resolveRole();
  const pathname = normalizePathname(window.location.pathname);
  const isChat = pathname === '/' || pathname === '/index.html';

  return (
    <div
      data-testid="root-app"
      className={`root-app-container ${isChat ? 'is-chat-root' : 'is-workspace-root'}`}
    >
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

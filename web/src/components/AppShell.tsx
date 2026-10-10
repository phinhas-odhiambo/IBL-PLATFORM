import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Icon } from './Icon';
import { useState } from 'react';
import type { LocalDashboardSession } from '../localAuth';

const nav = [
  ['Dashboard', '/dashboard', 'grid'], ['Applications', '/applications', 'applications'], ['Students', '/students', 'students'], ['Placements', '/placements', 'placements'], ['Maps', '/maps', 'map'], ['Attendance', '/attendance', 'attendance'], ['Logbooks', '/logbooks', 'logbooks'], ['Supervision', '/supervision', 'supervision'], ['Assessments', '/assessments', 'assessments'], ['Documents', '/documents', 'documents'], ['Final reports', '/final-reports', 'reports'], ['Notifications', '/notifications', 'notifications'], ['Profile', '/profile', 'profile'], ['Analytics', '/analytics', 'analytics'], ['Settings', '/settings', 'settings'],
] as const;

export function AppShell({ onLogout, session }: { onLogout: () => Promise<void>; session: LocalDashboardSession }) {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const title = nav.find(([, path]) => location.pathname === path || location.pathname.startsWith(`${path}/`))?.[0] || 'Dashboard';
  const logout = async () => { await onLogout(); navigate('/login'); };
  return <div className="app-shell">
    <aside className={`sidebar ${open ? 'open' : ''}`}>
      <div className="brand"><div className="brand-mark">IBL</div><div className="brand-copy"><strong>IBL Platform</strong><span>Industrial learning</span></div><button className="mobile-close" onClick={() => setOpen(false)}><Icon name="close" /></button></div>
      <div className="sidebar-label">WORKSPACE</div>
      <nav>{nav.map(([label, path, icon]) => <NavLink key={path} to={path} onClick={() => setOpen(false)} className={({ isActive }) => isActive ? 'active' : ''}><Icon name={icon} /><span>{label}</span></NavLink>)}</nav>
      <div className="sidebar-foot"><div className="status-dot"><i /> API connected</div><button onClick={logout}><Icon name="logout" /><span>Sign out</span></button></div>
    </aside>
    <div className="main-area">
      <header className="topbar"><button className="menu-button" onClick={() => setOpen(true)} aria-label="Open navigation"><Icon name="menu" /></button><div className="crumb"><span>Workspace</span><Icon name="chevron" /><strong>{title}</strong></div><div className="header-search"><Icon name="search" /><input placeholder="Search students by name or ID" aria-label="Search students by name or ID" onKeyDown={e => { if (e.key === 'Enter') navigate(`/students?search=${encodeURIComponent(e.currentTarget.value)}`); }} /></div><button className="header-icon" onClick={() => navigate('/notifications')} aria-label="Notifications"><Icon name="notifications" /></button><div className="user-menu"><div className="avatar">{session.fullName.split(' ').map(part => part[0]).join('').slice(0, 2).toUpperCase()}</div><div className="user-copy"><strong>{session.fullName}</strong><span>{session.email}</span></div><button className="user-caret" onClick={logout} aria-label="Sign out"><Icon name="chevron" /></button></div></header>
      <main className="content"><Outlet /></main>
    </div>
  </div>;
}

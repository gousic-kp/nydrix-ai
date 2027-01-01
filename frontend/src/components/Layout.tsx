import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Bot,
  Compass,
  Database,
  Eye,
  FileText,
  FlaskConical,
  History,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Minimize2,
  Moon,
  Navigation,
  Settings,
  ShieldAlert,
  Siren,
  Sparkles,
  Sun,
  TrendingUp,
  Truck,
  UserCheck,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useApp } from '../context/AppContext';

export const DashboardLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const { t, themeMode, toggleTheme, focusMode, setFocusMode, unreadNotifications, liveTelemetry } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();

  const navItems = [
    { to: '/dashboard', label: t('nav_dashboard'), icon: LayoutDashboard },
    { to: '/monitoring', label: t('nav_monitoring'), icon: Activity },
    { to: '/intelligence', label: t('nav_intelligence'), icon: UserCheck },
    { to: '/analytics', label: t('nav_analytics'), icon: BarChart3 },
    { to: '/predictive', label: t('nav_predictive'), icon: TrendingUp },
    { to: '/attention', label: t('nav_attention'), icon: Eye },
    { to: '/scenario-lab', label: t('nav_scenario_lab'), icon: FlaskConical },
    { to: '/dataset', label: t('nav_dataset'), icon: Database },
    { to: '/companion', label: t('nav_companion'), icon: Bot },
    { to: '/navigation', label: t('nav_navigation'), icon: Navigation },
    { to: '/focus', label: t('nav_focus'), icon: Minimize2 },
    { to: '/safety', label: t('nav_safety'), icon: ShieldAlert },
    { to: '/emergency', label: t('nav_emergency'), icon: Siren },
    { to: '/notifications', label: t('nav_notifications'), icon: Bell, badge: unreadNotifications },
    { to: '/sessions', label: t('nav_sessions'), icon: History },
    { to: '/reports', label: t('nav_reports'), icon: FileText },
    { to: '/settings', label: t('nav_settings'), icon: Settings },
    { to: '/privacy', label: t('nav_privacy'), icon: Lock },
  ];

  if (user && (user.role === 'fleet_admin' || user.role === 'admin')) {
    navItems.push({ to: '/fleet', label: t('nav_fleet'), icon: Truck });
  }

  // Focus Mode distraction-reduction layout
  if (focusMode) {
    return (
      <div className="min-h-screen bg-[#080808] text-white flex flex-col">
        <header className="flex items-center justify-between border-b border-[#292929] bg-[#111111] px-6 py-4">
          <div className="flex items-center gap-3">
            <span className="h-3 w-3 rounded-full bg-[#FF6B00] animate-pulse" />
            <span className="font-display text-lg font-bold tracking-wide">NYDRIX FOCUS MODE</span>
            <span className="rounded-full border border-[#FF6B00]/40 bg-[#FF6B00]/10 px-2.5 py-0.5 text-xs text-[#FF8A00]">
              Minimal Distraction View
            </span>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={toggleTheme}
              aria-label="Toggle Day/Night Mode"
              title={themeMode === 'night' ? 'Switch to Day Mode' : 'Switch to Night Mode'}
              className="flex items-center gap-1.5 rounded-lg border border-[#292929] px-3 py-1.5 text-xs text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white transition"
            >
              {themeMode === 'night' ? (
                <>
                  <Sun className="h-3.5 w-3.5 text-[#FF8A00]" />
                  <span>Day</span>
                </>
              ) : (
                <>
                  <Moon className="h-3.5 w-3.5 text-[#FF6B00]" />
                  <span>Night</span>
                </>
              )}
            </button>
            <button
              onClick={() => navigate('/focus')}
              className="rounded-lg border border-[#292929] px-3 py-1.5 text-xs text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white"
            >
              Focus Console
            </button>
            <button
              onClick={() => setFocusMode(false)}
              className="rounded-lg bg-[#FF6B00] px-4 py-1.5 text-xs font-semibold text-black hover:bg-[#FF8A00]"
            >
              Exit Focus Mode
            </button>
          </div>
        </header>

        {liveTelemetry.activeAlert && (
          <div className="mx-auto mt-4 w-full max-w-4xl px-4">
            <div className="flex items-center gap-3 rounded-xl border border-[#FF6B00] bg-[#FF6B00]/15 px-5 py-4 shadow-orange">
              <AlertTriangle className="h-6 w-6 text-[#FF8A00] shrink-0" />
              <div>
                <p className="font-semibold text-white">{liveTelemetry.activeAlert.title}</p>
                <p className="text-sm text-[#A3A3A3]">{liveTelemetry.activeAlert.message}</p>
              </div>
            </div>
          </div>
        )}

        <main className="mx-auto w-full max-w-5xl flex-1 p-6">{children}</main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#080808] text-white flex">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 transform border-r border-[#292929] bg-[#111111] transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        } flex flex-col`}
      >
        <div className="flex items-center justify-between border-b border-[#292929] px-5 py-4">
          <button onClick={() => navigate('/')} className="flex items-center gap-2.5 text-left">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#FF6B00]/15 border border-[#FF6B00]/40 shadow-orange-sm">
              <Compass className="h-5 w-5 text-[#FF6B00]" />
            </div>
            <div>
              <div className="font-display text-base font-bold tracking-wider text-white">NYDRIX AI</div>
              <div className="text-[10px] uppercase tracking-widest text-[#FF8A00]">Driver Intelligence</div>
            </div>
          </button>
          <button onClick={() => setMobileOpen(false)} className="lg:hidden text-[#A3A3A3]">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-[#FF6B00]/15 text-[#FF8A00] border border-[#FF6B00]/40 shadow-orange-sm'
                      : 'text-[#A3A3A3] hover:bg-[#171717] hover:text-white border border-transparent'
                  }`
                }
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="truncate">{item.label}</span>
                </span>
                {item.badge && item.badge > 0 ? (
                  <span className="rounded-full bg-[#FF6B00] px-2 py-0.5 text-[10px] font-bold text-black">
                    {item.badge}
                  </span>
                ) : null}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-[#292929] p-4">
          <div className="mb-3 rounded-xl bg-[#171717] border border-[#292929] p-3">
            <div className="text-xs font-semibold text-white truncate">{user?.full_name}</div>
            <div className="text-[11px] text-[#A3A3A3] truncate">{user?.email}</div>
            <div className="mt-1 inline-block rounded bg-[#FF6B00]/15 px-2 py-0.5 text-[10px] font-mono uppercase text-[#FF8A00]">
              {user?.role}
            </div>
          </div>
          <button
            onClick={() => {
              logout();
              navigate('/login');
            }}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-xs font-medium text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white transition"
          >
            <LogOut className="h-4 w-4" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#292929] bg-[#080808]/90 backdrop-blur-md px-4 lg:px-8 py-3.5">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-[#292929] p-2 text-[#A3A3A3] lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-[#A3A3A3]">
              <Sparkles className="h-3.5 w-3.5 text-[#FF6B00]" />
              <span>{t('tagline')}</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {liveTelemetry.isMonitoring && (
              <button
                onClick={() => navigate('/monitoring')}
                className="flex items-center gap-2 rounded-full border border-emerald-500/40 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-400"
              >
                <span className="h-2 w-2 rounded-full bg-emerald-400 animate-ping" />
                Live: {liveTelemetry.workloadScore !== null ? `${liveTelemetry.workloadScore}%` : 'Active'}
              </button>
            )}
            <button
              onClick={toggleTheme}
              aria-label="Toggle Day/Night Mode"
              title={themeMode === 'night' ? 'Switch to Day Mode' : 'Switch to Night Mode'}
              className="flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white transition"
            >
              {themeMode === 'night' ? (
                <>
                  <Sun className="h-3.5 w-3.5 text-[#FF8A00]" />
                  <span className="hidden sm:inline">Day Mode</span>
                </>
              ) : (
                <>
                  <Moon className="h-3.5 w-3.5 text-[#FF6B00]" />
                  <span className="hidden sm:inline">Night Mode</span>
                </>
              )}
            </button>
            <button
              onClick={() => setFocusMode(true)}
              className="flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white transition"
            >
              <Minimize2 className="h-3.5 w-3.5 text-[#FF6B00]" />
              {t('nav_focus')}
            </button>
            <button
              onClick={() => navigate('/notifications')}
              className="relative rounded-xl border border-[#292929] bg-[#171717] p-2 text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white transition"
            >
              <Bell className="h-4 w-4" />
              {unreadNotifications > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-[#FF6B00] text-[10px] font-bold text-black">
                  {unreadNotifications}
                </span>
              )}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-[1600px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};

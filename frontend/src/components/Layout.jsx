import React, { useEffect, useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  Bell,
  Boxes,
  ClipboardList,
  LayoutDashboard,
  ListOrdered,
  LogOut,
  MapPin,
  Menu,
  Shield,
  Wrench,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { apiRequest, formatDateTime, ROLE_LABELS } from '../lib/api'

function getNavItems(role) {
  if (role === 'citizen') {
    return [
      { to: '/citizen', label: 'Citizen Portal', icon: MapPin },
      { to: '/risk-map', label: 'Public Risk Map', icon: Activity },
    ]
  }
  if (role === 'staff') {
    return [
      { to: '/staff', label: 'My Field Tasks', icon: Wrench },
      { to: '/risk-map', label: 'Civic Risk Map', icon: Activity },
      { to: '/assets', label: 'Asset Registry', icon: Boxes },
    ]
  }
  const items = [
    { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
    { to: '/risk-map', label: 'Civic Risk Map', icon: Activity },
    { to: '/priority', label: 'Priority List', icon: ListOrdered },
    { to: '/complaints', label: 'Complaints', icon: ClipboardList },
    { to: '/assets', label: 'Asset Registry', icon: Boxes },
    { to: '/analytics', label: 'Analytics & Reports', icon: BarChart3 },
    { to: '/staff', label: 'Field View', icon: Wrench },
    { to: '/citizen', label: 'Citizen View', icon: MapPin },
  ]
  if (role === 'super_admin' || role === 'officer') {
    items.push({ to: '/admin', label: 'Admin & Import', icon: Shield })
  }
  return items
}

export default function Layout({ children, title, subtitle, actions }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [notifs, setNotifs] = useState([])
  const [unread, setUnread] = useState(0)

  const navItems = getNavItems(user?.role || 'citizen')

  const loadNotifications = () => {
    if (!user) return
    apiRequest('/api/notifications?limit=15')
      .then((res) => {
        setNotifs(res.items || [])
        setUnread(res.unread_count || 0)
      })
      .catch(() => {})
  }

  useEffect(() => {
    loadNotifications()
  }, [user?.id])

  const markAllRead = () => {
    apiRequest('/api/notifications/read-all', { method: 'POST' })
      .then(() => {
        setUnread(0)
        setNotifs((prev) => prev.map((n) => ({ ...n, is_read: true })))
      })
      .catch(() => {})
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-[#0b3b5b] text-slate-100 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/10">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-400/20 text-teal-300 ring-1 ring-teal-300/40">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <div className="text-base font-bold tracking-tight text-white">CivicPredict</div>
              <div className="text-[10px] uppercase tracking-wider text-teal-200/80">Proactive Infra AI</div>
            </div>
          </Link>
          <button className="lg:hidden text-slate-300 hover:text-white" onClick={() => setSidebarOpen(false)}>
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? 'bg-white/15 text-white shadow-sm'
                      : 'text-slate-200/80 hover:bg-white/10 hover:text-white'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </nav>

        <div className="border-t border-white/10 p-4">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold text-white">{user?.name}</div>
              <div className="text-xs text-teal-200/80">{ROLE_LABELS[user?.role] || user?.role}</div>
            </div>
            <button
              onClick={handleLogout}
              title="Sign out"
              className="rounded-lg p-2 text-slate-300 hover:bg-white/10 hover:text-white transition"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-4 border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-lg font-bold text-slate-900">{title}</h1>
              {subtitle && <p className="truncate text-xs text-slate-500">{subtitle}</p>}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {actions}
            <div className="relative">
              <button
                onClick={() => {
                  setNotifOpen((v) => !v)
                  if (!notifOpen) loadNotifications()
                }}
                className="relative rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50 transition"
                title="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unread > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
                    {unread > 9 ? '9+' : unread}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-xl border border-slate-200 bg-white shadow-xl z-50 overflow-hidden">
                  <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
                    <span className="text-sm font-semibold text-slate-900">Alerts & Notifications</span>
                    {unread > 0 && (
                      <button onClick={markAllRead} className="text-xs font-medium text-[#0b3b5b] hover:underline">
                        Mark all read
                      </button>
                    )}
                  </div>
                  <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                    {notifs.length === 0 ? (
                      <div className="p-6 text-center text-xs text-slate-500">No notifications yet.</div>
                    ) : (
                      notifs.map((n) => (
                        <div key={n.id} className={`px-4 py-3 text-xs ${n.is_read ? 'bg-white' : 'bg-sky-50/60'}`}>
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-slate-900">{n.title}</span>
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] uppercase text-slate-500">
                              {n.channel}
                            </span>
                          </div>
                          <p className="mt-1 text-slate-600 leading-relaxed">{n.message}</p>
                          <div className="mt-1 text-[10px] text-slate-400">{formatDateTime(n.created_at)}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-[1600px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  )
}

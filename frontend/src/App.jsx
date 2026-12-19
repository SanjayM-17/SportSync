import { NavLink, Route, Routes, Navigate, Outlet } from 'react-router-dom'
import { CalendarPlus, History, Shield, LogOut, Home, Menu, X } from 'lucide-react'
import { useState } from 'react'
import { useAuth } from './auth.jsx'
import { USE_MOCK } from './api.js'
import { dashboardPathForRole, normalizeRole, ROLES } from './roles.js'
import Login from './pages/Login.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Booking from './pages/Booking.jsx'
import HistoryPage from './pages/History.jsx'
import Admin from './pages/Admin.jsx'
import Faculty from './pages/Faculty.jsx'

function Layout() {
  const { user, logout, ready } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)
  if (!ready) return <main className="flex min-h-screen items-center justify-center bg-chalk text-sm font-semibold text-ink/60">Checking your SportSync session…</main>
  if (!user) return <Navigate to="/login" replace/>
  const role = normalizeRole(user.user_role)
  const isAdmin = role === ROLES.administrator
  const isFaculty = role === ROLES.faculty
  const items = isAdmin
    ? [['/admin', Shield, 'Administration'], ['/history', History, 'All bookings']]
    : isFaculty
      ? [['/faculty', Shield, 'Review requests'], ['/history', History, 'Booking history']]
      : [['/home', Home, 'Home'], ['/book', CalendarPlus, user.user_role === ROLES.team ? 'Find a facility' : 'Book a slot'], ['/history', History, user.user_role === ROLES.team ? 'Team bookings' : 'My bookings']]
  return (
    <div className="min-h-screen bg-[#f7f9fc]">
      <header className="sticky top-0 z-40 border-b border-ink/8 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-[72px] max-w-[1180px] items-center justify-between px-5 sm:px-8">
          <NavLink to={isAdmin ? '/admin' : '/home'} className="flex items-center gap-3 text-ink no-underline">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-court text-white shadow-md shadow-court/20">
              <CalendarPlus size={20} />
            </span>
            <span className="font-display text-xl font-extrabold tracking-tight">Sport<span className="text-court">Sync</span></span>
          </NavLink>
          <nav className="hidden items-center gap-1 md:flex">
            {items.map(([to, Icon, label]) => (
              <NavLink key={to} to={to} className={({ isActive }) => `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition ${isActive ? 'bg-court/8 text-court' : 'text-ink/65 hover:bg-ink/5 hover:text-ink'}`}>
                <Icon size={17}/>{label}
              </NavLink>
            ))}
          </nav>
          <div className="hidden items-center gap-3 md:flex">
            <div className="text-right">
              <p className="max-w-36 truncate text-sm font-bold text-ink">{user.full_name || user.user_id}</p>
              <p className="text-xs text-ink/50">{user.user_role}</p>
            </div>
            <button onClick={logout} title="Log out" aria-label="Log out" className="flex h-10 w-10 items-center justify-center rounded-full border border-ink/10 text-ink/60 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600">
              <LogOut size={18}/>
            </button>
          </div>
          <button onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle navigation" className="flex h-10 w-10 items-center justify-center rounded-lg border border-ink/10 md:hidden">
            {menuOpen ? <X size={20}/> : <Menu size={20}/>}
          </button>
        </div>
        {menuOpen && (
          <nav className="border-t border-ink/8 px-5 py-3 md:hidden">
            {items.map(([to, Icon, label]) => (
              <NavLink key={to} to={to} onClick={() => setMenuOpen(false)} className="flex items-center gap-3 rounded-lg px-3 py-3 text-sm font-semibold text-ink/70">
                <Icon size={18}/>{label}
              </NavLink>
            ))}
            <button onClick={logout} className="mt-1 flex w-full items-center gap-3 px-3 py-3 text-left text-sm font-semibold text-red-600"><LogOut size={18}/>Log out</button>
          </nav>
        )}
      </header>
      <main className="mx-auto max-w-[1180px] px-5 py-6 sm:px-8 sm:py-8">
        {USE_MOCK && <p className="mb-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-900">Demo mode: sample campus data is active.</p>}
        <Outlet/>
      </main>
    </div>)
}
function DashboardRoute() {
  const { user } = useAuth()
  const role = normalizeRole(user?.user_role)
  if (role === ROLES.administrator) return <Navigate to="/admin" replace/>
  if (role === ROLES.coach) return <Navigate to="/coach" replace/>
  return <Dashboard/>
}
function CoordOnly({ children }) {
  const { user } = useAuth()
  return normalizeRole(user?.user_role) === ROLES.administrator ? children : <Navigate to="/dashboard" replace/>
}
export default function App() {
  return (<Routes>
    <Route path="/login" element={<Login/>}/>
    <Route element={<Layout/>}>
      <Route path="/home" element={<DashboardRoute/>}/>
      <Route path="/dashboard" element={<Navigate to="/home" replace/>}/>
      <Route path="/book" element={<RoleAccess roles={[ROLES.student, ROLES.coach]}><Booking/></RoleAccess>}/>
      <Route path="/history" element={<HistoryPage/>}/>
      <Route path="/admin" element={<CoordOnly><Admin/></CoordOnly>}/>
      <Route path="/faculty" element={<RoleAccess roles={[ROLES.faculty]}><Faculty/></RoleAccess>}/>
      <Route path="/coach" element={<RoleAccess roles={[ROLES.coach]}><Dashboard/></RoleAccess>}/>
    </Route>
    <Route path="*" element={<Navigate to="/login" replace/>}/>
  </Routes>)
}

function RoleAccess({ roles, children }) {
  const { user } = useAuth()
  return roles.includes(normalizeRole(user?.user_role)) ? children : <Navigate to="/dashboard" replace/>
}

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, CalendarDays, Clock3, MapPin, Search, Users, CircleDot, Dumbbell, Trophy } from 'lucide-react'
import { useAuth } from '../auth.jsx'
import { E4, errMsg } from '../api.js'
import { ROLES, normalizeRole } from '../roles.js'

const facilities = [
  { name: 'Indoor Sports Hall', sport: 'Badminton · Basketball', place: 'Main Block', icon: Trophy, tone: 'bg-[#edf3ff]', accent: 'text-court' },
  { name: 'Outdoor Courts', sport: 'Tennis · Volleyball', place: 'North Campus', icon: CircleDot, tone: 'bg-[#edf8f3]', accent: 'text-turf' },
  { name: 'Training Studio', sport: 'Fitness · Coaching', place: 'Sports Complex', icon: Dumbbell, tone: 'bg-[#fff7df]', accent: 'text-[#a56a00]' },
]

export default function Dashboard() {
  const { user } = useAuth()
  const [rows, setRows] = useState([])
  const [historyError, setHistoryError] = useState('')

  useEffect(() => {
    E4.history({ user_id: user.user_id, role: user.user_role })
      .then(setRows)
      .catch(error => setHistoryError(errMsg(error)))
  }, [user.user_id, user.user_role])

  const role = normalizeRole(user.user_role)
  const today = new Date().toISOString().slice(0, 10)
  const upcoming = rows
    .filter(row => row.booking_date >= today && !/cancel|reject/.test((row.status || '').toLowerCase()))
    .sort((a, b) => `${a.booking_date}${a.time_slot}`.localeCompare(`${b.booking_date}${b.time_slot}`))
    .slice(0, 3)

  const firstName = (user.full_name || user.user_id || 'there').trim().split(/\s+/)[0]
  const roleLabel = role === ROLES.team ? 'Team' : role === ROLES.coach ? 'Coach' : 'Student'

  return (
    <div className="pb-8">
      <section className="relative overflow-hidden rounded-[28px] bg-gradient-to-br from-[#123b91] via-court to-[#4d96d8] px-6 py-8 text-white shadow-[0_20px_50px_-30px_rgba(31,79,216,.75)] sm:px-10 sm:py-10 lg:min-h-[330px] lg:px-12">
        <div aria-hidden="true" className="absolute -right-20 -top-28 h-72 w-72 rounded-full border-[42px] border-white/10" />
        <div aria-hidden="true" className="absolute bottom-[-85px] right-28 h-48 w-48 rounded-full bg-white/10" />
        <div className="relative z-10 max-w-2xl">
          <p className="mb-3 text-xs font-bold uppercase tracking-[0.22em] text-blue-100">{roleLabel} sports space</p>
          <h1 className="max-w-xl font-display text-4xl font-extrabold leading-tight sm:text-5xl">Good to see you, {firstName}.<br /><span className="text-[#ffe17b]">Ready to play?</span></h1>
          <p className="mt-4 max-w-lg text-sm leading-6 text-white/78 sm:text-base">Explore campus facilities, find an open time, and reserve everything you need for your next session.</p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link to="/book" className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-3 text-sm font-bold text-court shadow-lg shadow-ink/10 transition hover:-translate-y-0.5">
              <Search size={18}/> {role === ROLES.team ? 'Find a facility' : 'Book a facility'}
            </Link>
            <Link to="/history" className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-5 py-3 text-sm font-bold text-white backdrop-blur transition hover:bg-white/15">
              View my bookings <ArrowRight size={17}/>
            </Link>
          </div>
        </div>
      </section>

      {historyError && <p role="alert" className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{historyError}</p>}

      <section className="mt-8">
        <div className="mb-4 flex items-end justify-between">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-court">Explore campus</p>
            <h2 className="mt-1 text-2xl font-extrabold text-ink">Facilities</h2>
          </div>
          <Link to="/book" className="hidden items-center gap-1 text-sm font-bold text-court sm:flex">View all <ArrowRight size={16}/></Link>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {facilities.map(({ name, sport, place, icon: Icon, tone, accent }) => (
            <Link key={name} to="/book" className="group overflow-hidden rounded-2xl border border-ink/8 bg-white p-3 no-underline shadow-sm transition hover:-translate-y-1 hover:shadow-[0_18px_40px_-24px_rgba(16,32,46,.35)]">
              <div className={`relative flex h-36 items-center justify-center rounded-xl ${tone}`}>
                <div className="absolute left-4 top-4 h-10 w-10 rounded-full border-4 border-white/70" />
                <div className="absolute bottom-4 right-5 h-12 w-12 rotate-12 rounded-lg border-2 border-white/80" />
                <Icon size={48} className={accent} strokeWidth={1.7}/>
              </div>
              <div className="px-2 pb-2 pt-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="font-display text-lg font-extrabold text-ink">{name}</h3>
                    <p className="mt-1 text-sm text-ink/55">{sport}</p>
                  </div>
                  <span className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-ink/5 text-ink/50 transition group-hover:bg-court group-hover:text-white"><ArrowRight size={16}/></span>
                </div>
                <p className="mt-3 flex items-center gap-1.5 text-xs font-semibold text-ink/45"><MapPin size={14}/>{place}</p>
              </div>
            </Link>
          ))}
        </div>
      </section>

      <section className="mt-8 grid gap-5 lg:grid-cols-[1.35fr_.65fr]">
        <div className="rounded-2xl border border-ink/8 bg-white p-5 sm:p-6">
          <div className="mb-5 flex items-center justify-between">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-court">Your schedule</p>
              <h2 className="mt-1 text-xl font-extrabold">Upcoming bookings</h2>
            </div>
            <CalendarDays size={22} className="text-court"/>
          </div>
          {upcoming.length ? (
            <div className="space-y-3">
              {upcoming.map(row => (
                <div key={row.booking_id} className="flex items-center gap-4 rounded-xl border border-ink/8 px-4 py-3">
                  <div className="flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-lg bg-court/8 text-court">
                    <span className="text-xs font-bold">{new Date(`${row.booking_date}T12:00:00`).toLocaleDateString(undefined, { month: 'short' })}</span>
                    <span className="text-lg font-extrabold leading-5">{new Date(`${row.booking_date}T12:00:00`).getDate()}</span>
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-bold text-ink">{row.facility_name}</p>
                    <p className="mt-1 flex items-center gap-1 text-xs text-ink/55"><Clock3 size={13}/>{row.time_slot}</p>
                  </div>
                  <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700">{row.status}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="flex min-h-36 flex-col items-center justify-center rounded-xl border border-dashed border-ink/15 text-center">
              <CalendarDays size={28} className="mb-2 text-ink/25"/>
              <p className="font-bold text-ink/70">No upcoming bookings</p>
              <Link to="/book" className="mt-2 text-sm font-bold text-court">Reserve a slot</Link>
            </div>
          )}
        </div>
        <div className="rounded-2xl border border-ink/8 bg-white p-5 sm:p-6">
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-court">Quick booking</p>
          <h2 className="mt-1 text-xl font-extrabold">Plan your next game</h2>
          <div className="mt-5 space-y-3">
            <div className="flex items-center gap-3 rounded-xl bg-[#f7f9fc] px-4 py-3">
              <Search size={18} className="text-court"/><div><p className="text-xs text-ink/45">Choose a sport</p><p className="text-sm font-bold">Badminton, tennis & more</p></div>
            </div>
            <div className="flex items-center gap-3 rounded-xl bg-[#f7f9fc] px-4 py-3">
              <Users size={18} className="text-court"/><div><p className="text-xs text-ink/45">Set your group size</p><p className="text-sm font-bold">Solo or team session</p></div>
            </div>
            <Link to="/book" className="flex w-full items-center justify-center gap-2 rounded-xl bg-court px-4 py-3 text-sm font-bold text-white transition hover:bg-ink">
              Start booking <ArrowRight size={17}/>
            </Link>
          </div>
        </div>
      </section>
    </div>
  )
}

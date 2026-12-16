import { useEffect, useMemo, useState } from 'react'
import { Activity, Building2, CalendarClock, Check, ClipboardList, Package, Plus, RefreshCw, ShieldCheck, Users, X } from 'lucide-react'
import { adminApi, errMsg } from '../api.js'

const inputClass = 'w-full rounded-xl border border-ink/10 bg-white px-3 py-2.5 text-sm outline-none focus:border-court'
const btn = 'inline-flex items-center justify-center gap-2 rounded-xl bg-court px-4 py-2.5 text-sm font-bold text-white hover:bg-ink disabled:opacity-50'
const secondary = 'inline-flex items-center justify-center gap-2 rounded-xl border border-ink/10 bg-white px-3 py-2 text-sm font-semibold text-ink hover:bg-ink/5'
const tabs = [
  ['facilities', Building2, 'Facilities'], ['slots', CalendarClock, 'Timeslots'],
  ['equipment', Package, 'Equipment'], ['sports', Activity, 'Sports'], ['conflicts', ClipboardList, 'Conflicts'], ['utilization', Activity, 'Utilization'], ['faculty', ShieldCheck, 'Faculty approvals'], ['users', Users, 'Users'],
]

function Field({ label, children }) { return <label className="block space-y-1.5"><span className="text-xs font-bold text-ink/60">{label}</span>{children}</label> }
function Modal({ title, onClose, children }) { return <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4"><div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-5 shadow-xl"><div className="mb-5 flex items-center justify-between"><h2 className="text-xl font-extrabold">{title}</h2><button className={secondary} onClick={onClose} aria-label="Close"><X size={16}/></button></div>{children}</div></div> }

export default function Admin() {
  const [tab, setTab] = useState('facilities')
  const [stats, setStats] = useState({})
  const [facilities, setFacilities] = useState([])
  const [slots, setSlots] = useState([])
  const [equipment, setEquipment] = useState([])
  const [sportsList, setSportsList] = useState([])
  const [conflicts, setConflicts] = useState([])
  const [utilization, setUtilization] = useState({ facility_utilization: [], equipment_utilization: [] })
  const [faculty, setFaculty] = useState([])
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [modal, setModal] = useState('')
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState({})

  const load = async () => {
    setLoading(true); setError('')
    try {
      const [o, f, s, e, p, u, sp, cf, ut] = await Promise.all([
        adminApi.overview(), adminApi.facilities(), adminApi.slots(),
        adminApi.equipment(), adminApi.pendingFaculty(), adminApi.users(), adminApi.sports(), adminApi.conflicts(), adminApi.utilization(),
      ])
      setStats(o.stats || {}); setFacilities(f.facilities || []); setSlots(s.timeslots || [])
      setEquipment(e.equipment || []); setFaculty(p.faculty || []); setUsers(u.users || []); setSportsList(sp.sports || []); setConflicts(cf.conflicts || []); setUtilization(ut)
    } catch (e) { setError(errMsg(e)) } finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])

  const openForm = (kind, row = null) => {
    setEditing(row); setModal(kind)
    if (kind === 'facility') setForm(row ? { ...row } : { facility_name: '', facility_type: 'Court', sport_type: '', capacity: 4, location: '', availability: 'Available', facility_status: 'Active' })
    if (kind === 'equipment') setForm(row ? { ...row } : { equipment_name: '', sport_type: '', total_quantity: 1, equipment_status: 'Active' })
    if (kind === 'slot') setForm(row ? { ...row } : { facility_id: facilities[0]?.facility_id || '', booking_date: '', start_time: '09:00', end_time: '10:00', slot_status: 'Available' })
  }
  const update = (key, value) => setForm(prev => ({ ...prev, [key]: value }))
  const save = async (event) => {
    event.preventDefault(); setError(''); setNotice('')
    try {
      if (modal === 'facility') editing ? await adminApi.updateFacility(editing.facility_id, form) : await adminApi.createFacility(form)
      if (modal === 'equipment') editing ? await adminApi.updateEquipment(editing.equipment_id, form) : await adminApi.createEquipment(form)
      if (modal === 'slot') editing ? await adminApi.updateSlot(editing.slot_id, form) : await adminApi.createSlot(form)
      setModal(''); setNotice('Changes saved successfully.'); await load()
    } catch (e) { setError(errMsg(e)) }
  }
  const deactivate = async (kind, row) => {
    if (!window.confirm('Are you sure you want to deactivate this resource?')) return
    try {
      if (kind === 'facility') await adminApi.deactivateFacility(row.facility_id)
      else if (kind === 'equipment') await adminApi.deactivateEquipment(row.equipment_id)
      else await adminApi.deleteSlot(row.slot_id)
      setNotice('Resource updated.'); await load()
    } catch (e) { setError(errMsg(e)) }
  }
  const toggleUser = async (person) => { const next = person.account_status === 'Active' ? 'Inactive' : 'Active'; if (!window.confirm(`${next} account ${person.user_id}?`)) return; try { await adminApi.setUserStatus(person.user_id, next); setNotice(`Account ${next.toLowerCase()}.`); await load() } catch (e) { setError(errMsg(e)) } }
  const addSport = async () => { const sport_name = window.prompt('Enter the new sport name:'); if (!sport_name?.trim()) return; try { await adminApi.createSport({ sport_name: sport_name.trim() }); setNotice('Sport added.'); await load() } catch (e) { setError(errMsg(e)) } }
  const editSport = async (sport) => { const sport_name = window.prompt('Edit sport name:', sport.sport_name); if (!sport_name?.trim()) return; try { await adminApi.updateSport(sport.sport_id, { sport_name: sport_name.trim(), description: sport.description || '' }); setNotice('Sport updated.'); await load() } catch (e) { setError(errMsg(e)) } }
  const deactivateSport = async (sport) => { if (!window.confirm(`Deactivate ${sport.sport_name}?`)) return; try { await adminApi.deactivateSport(sport.sport_id); setNotice('Sport deactivated.'); await load() } catch (e) { setError(errMsg(e)) } }
  const review = async (person, decision) => {
    let rejection_reason
    if (decision === 'reject') { rejection_reason = window.prompt('Enter the reason for rejecting this Faculty registration:') || ''; if (!rejection_reason.trim()) return }
    try { await adminApi.reviewFaculty(person.user_id, { decision, rejection_reason }); setNotice(`Faculty registration ${decision}d.`); await load() }
    catch (e) { setError(errMsg(e)) }
  }
  const sports = useMemo(() => [...new Set([...sportsList.map(s => s.sport_name), ...facilities.map(f => f.sport_type)].filter(Boolean))].sort(), [facilities, sportsList])
  const statCards = [
    ['Facilities', stats.facilities, Building2], ['Equipment items', stats.equipment, Package], ['Timeslots', stats.timeslots, CalendarClock],
    ['All bookings', stats.bookings, ClipboardList], ['Pending requests', stats.pending_bookings, Activity], ['Faculty approvals', stats.pending_faculty, ShieldCheck],
  ]

  return <div className="space-y-6 pb-10">
    <div className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-widest text-court">Control centre</p><h1 className="mt-2 text-3xl font-extrabold text-ink">Sports & Resource Administration</h1><p className="mt-2 text-sm text-ink/55">Manage facilities, schedules, equipment, accounts and approvals.</p></div><button className={secondary} onClick={load} disabled={loading}><RefreshCw size={15} className={loading ? 'animate-spin' : ''}/>Refresh data</button></div>
    {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}{notice && <div className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">{notice}</div>}
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">{statCards.map(([label, value, Icon]) => <div className="rounded-2xl border border-ink/8 bg-white p-4" key={label}><Icon size={18} className="text-court"/><p className="mt-3 text-2xl font-extrabold">{value ?? '—'}</p><p className="mt-1 text-xs font-semibold text-ink/50">{label}</p></div>)}</div>
    <div className="flex flex-wrap gap-2">{tabs.map(([id, Icon, label]) => <button key={id} onClick={() => setTab(id)} className={`inline-flex items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-bold ${tab === id ? 'bg-court text-white' : 'border border-ink/10 bg-white text-ink/65'}`}><Icon size={16}/>{label}{id === 'faculty' && faculty.length > 0 ? ` (${faculty.length})` : ''}</button>)}</div>
    {loading ? <div className="rounded-2xl bg-white p-10 text-center text-sm text-ink/55">Loading administration data…</div> : <div className="rounded-2xl border border-ink/8 bg-white p-4 sm:p-6">
      {tab === 'facilities' && <><div className="mb-4 flex items-center justify-between"><div><h2 className="text-xl font-extrabold">Facilities</h2><p className="text-xs text-ink/50">Each facility is assigned exactly one sport.</p></div><button className={btn} onClick={() => openForm('facility')}><Plus size={16}/>Add facility</button></div><div className="overflow-x-auto"><table className="w-full min-w-[750px] text-left text-sm"><thead className="bg-[#f7f9fc] text-ink/55"><tr>{['Facility','Sport','Type','Capacity','Location','Status','Actions'].map(x => <th className="p-3" key={x}>{x}</th>)}</tr></thead><tbody>{facilities.map(r => <tr className="border-t border-ink/5" key={r.facility_id}><td className="p-3 font-bold">{r.facility_name}</td><td className="p-3">{r.sport_type}</td><td className="p-3">{r.facility_type}</td><td className="p-3">{r.capacity}</td><td className="p-3">{r.location}</td><td className="p-3">{r.facility_status} · {r.availability}</td><td className="p-3"><div className="flex gap-2"><button className={secondary} onClick={() => openForm('facility', r)}>Edit</button><button className={secondary} onClick={() => deactivate('facility', r)}>Deactivate</button></div></td></tr>)}</tbody></table></div></>}
      {tab === 'equipment' && <><div className="mb-4 flex items-center justify-between"><h2 className="text-xl font-extrabold">Equipment & stock</h2><button className={btn} onClick={() => openForm('equipment')}><Plus size={16}/>Add equipment</button></div><div className="overflow-x-auto"><table className="w-full min-w-[650px] text-left text-sm"><thead className="bg-[#f7f9fc] text-ink/55"><tr>{['Equipment','Sport','Total stock','Available','Status','Actions'].map(x => <th className="p-3" key={x}>{x}</th>)}</tr></thead><tbody>{equipment.map(r => <tr className="border-t border-ink/5" key={r.equipment_id}><td className="p-3 font-bold">{r.equipment_name}</td><td className="p-3">{r.sport_type}</td><td className="p-3">{r.total_quantity}</td><td className="p-3">{r.available_quantity}</td><td className="p-3">{r.equipment_status}</td><td className="p-3"><div className="flex gap-2"><button className={secondary} onClick={() => openForm('equipment', r)}>Edit</button><button className={secondary} onClick={() => deactivate('equipment', r)}>Deactivate</button></div></td></tr>)}</tbody></table></div></>}
      {tab === 'slots' && <><div className="mb-4 flex items-center justify-between"><h2 className="text-xl font-extrabold">Timeslots & schedules</h2><button className={btn} onClick={() => openForm('slot')}><Plus size={16}/>Create timeslot</button></div><div className="overflow-x-auto"><table className="w-full min-w-[650px] text-left text-sm"><thead className="bg-[#f7f9fc] text-ink/55"><tr>{['Facility','Date','Start','End','Status','Actions'].map(x => <th className="p-3" key={x}>{x}</th>)}</tr></thead><tbody>{slots.map(r => <tr className="border-t border-ink/5" key={r.slot_id}><td className="p-3 font-bold">{r.facility_name || r.facility_id}</td><td className="p-3">{String(r.booking_date).slice(0,10)}</td><td className="p-3">{String(r.start_time).slice(0,5)}</td><td className="p-3">{String(r.end_time).slice(0,5)}</td><td className="p-3">{r.slot_status}</td><td className="p-3"><div className="flex gap-2"><button className={secondary} onClick={() => openForm('slot', r)}>Edit</button><button className={secondary} onClick={() => deactivate('slot', r)}>Delete</button></div></td></tr>)}</tbody></table></div></>}
      {tab === 'conflicts' && <><h2 className="mb-4 text-xl font-extrabold">Confirmed booking conflicts</h2>{conflicts.length ? <div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead className="bg-[#f7f9fc] text-ink/55"><tr>{['Facility','Date','Booking A','Time A','Booking B','Time B'].map(x => <th className="p-3" key={x}>{x}</th>)}</tr></thead><tbody>{conflicts.map(c => <tr key={`${c.booking_a}-${c.booking_b}`} className="border-t border-ink/5"><td className="p-3 font-bold">{c.facility_name}</td><td className="p-3">{String(c.booking_date).slice(0,10)}</td><td className="p-3">{c.booking_a}</td><td className="p-3">{String(c.a_start).slice(0,5)}–{String(c.a_end).slice(0,5)}</td><td className="p-3">{c.booking_b}</td><td className="p-3">{String(c.b_start).slice(0,5)}–{String(c.b_end).slice(0,5)}</td></tr>)}</tbody></table></div> : <p className="rounded-xl bg-[#f7f9fc] p-6 text-sm text-ink/55">No overlapping Confirmed bookings were found.</p>}</>}
      {tab === 'utilization' && <><h2 className="mb-4 text-xl font-extrabold">Resource utilization</h2><h3 className="mb-2 font-bold">Facility usage</h3><div className="mb-6 overflow-x-auto"><table className="w-full min-w-[500px] text-left text-sm"><thead className="bg-[#f7f9fc] text-ink/55"><tr>{['Facility','Sport','Confirmed bookings'].map(x => <th className="p-3" key={x}>{x}</th>)}</tr></thead><tbody>{utilization.facility_utilization.map(r => <tr key={r.facility_id} className="border-t border-ink/5"><td className="p-3 font-bold">{r.facility_name}</td><td className="p-3">{r.sport_type}</td><td className="p-3">{r.confirmed_bookings}</td></tr>)}</tbody></table></div><h3 className="mb-2 font-bold">Equipment stock</h3><div className="overflow-x-auto"><table className="w-full min-w-[500px] text-left text-sm"><thead className="bg-[#f7f9fc] text-ink/55"><tr>{['Equipment','Sport','Total','Available','Allocated'].map(x => <th className="p-3" key={x}>{x}</th>)}</tr></thead><tbody>{utilization.equipment_utilization.map(r => <tr key={r.equipment_id} className="border-t border-ink/5"><td className="p-3 font-bold">{r.equipment_name}</td><td className="p-3">{r.sport_type}</td><td className="p-3">{r.total_quantity}</td><td className="p-3">{r.available_quantity}</td><td className="p-3">{r.allocated_quantity}</td></tr>)}</tbody></table></div></>}
      {tab === 'sports' && <><div className="mb-4 flex items-center justify-between"><div><h2 className="text-xl font-extrabold">Sports catalogue</h2><p className="text-xs text-ink/50">Facilities support exactly one sport each.</p></div><button className={btn} onClick={addSport}><Plus size={16}/>Add sport</button></div><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{sportsList.map(s => <div key={s.sport_id} className="flex items-center justify-between rounded-xl border border-ink/8 p-4"><div><p className="font-bold">{s.sport_name}</p><p className="text-xs text-ink/45">{s.sport_status}</p></div>{s.sport_status === 'Active' && <div className="flex gap-2"><button className={secondary} onClick={() => editSport(s)}>Edit</button><button className={secondary} onClick={() => deactivateSport(s)}>Deactivate</button></div>}</div>)}</div></>}
      {tab === 'faculty' && <><h2 className="mb-4 text-xl font-extrabold">Faculty registration approvals</h2>{faculty.length ? <div className="space-y-3">{faculty.map(p => <div key={p.user_id} className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-ink/8 p-4"><div><p className="font-bold">{p.full_name} <span className="font-normal text-ink/45">· {p.user_id}</span></p><p className="text-sm text-ink/60">{p.email} · {p.department || 'Department not provided'} · {p.designation || 'Faculty'}</p><p className="text-xs text-ink/45">Staff ID: {p.staff_id || '—'} · {p.mobile_number || '—'}</p></div><div className="flex gap-2"><button className={btn} onClick={() => review(p, 'approve')}><Check size={15}/>Approve</button><button className={secondary} onClick={() => review(p, 'reject')}>Reject</button></div></div>)}</div> : <p className="rounded-xl bg-[#f7f9fc] p-6 text-sm text-ink/55">No pending Faculty registrations.</p>}</>}
      {tab === 'users' && <><h2 className="mb-4 text-xl font-extrabold">User accounts</h2><div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead className="bg-[#f7f9fc] text-ink/55"><tr>{['User ID','Name','Email','Role','Department','Account status','Action'].map(x => <th className="p-3" key={x}>{x}</th>)}</tr></thead><tbody>{users.map(r => <tr className="border-t border-ink/5" key={r.user_id}><td className="p-3">{r.user_id}</td><td className="p-3 font-bold">{r.full_name}</td><td className="p-3">{r.email}</td><td className="p-3">{r.user_role}</td><td className="p-3">{r.department || '—'}</td><td className="p-3">{r.account_status}</td><td className="p-3">{['Active','Inactive'].includes(r.account_status) && <button className={secondary} onClick={() => toggleUser(r)}>{r.account_status === 'Active' ? 'Deactivate' : 'Activate'}</button>}</td></tr>)}</tbody></table></div></>}
    </div>}
    {modal && <Modal title={`${editing ? 'Edit' : 'Add'} ${modal === 'slot' ? 'timeslot' : modal}`} onClose={() => setModal('')}><form className="space-y-4" onSubmit={save}>
      {modal === 'facility' && <><Field label="Facility name"><input className={inputClass} value={form.facility_name} onChange={e => update('facility_name',e.target.value)} required/></Field><div className="grid grid-cols-2 gap-3"><Field label="Facility type"><input className={inputClass} value={form.facility_type} onChange={e => update('facility_type',e.target.value)} required/></Field><Field label="Sport (one only)"><input className={inputClass} list="sport-options" value={form.sport_type} onChange={e => update('sport_type',e.target.value)} required/><datalist id="sport-options">{sports.map(s => <option key={s} value={s}/>)}</datalist></Field><Field label="Capacity"><input className={inputClass} type="number" min="1" value={form.capacity} onChange={e => update('capacity',Number(e.target.value))} required/></Field><Field label="Location"><input className={inputClass} value={form.location} onChange={e => update('location',e.target.value)} required/></Field><Field label="Availability"><select className={inputClass} value={form.availability} onChange={e => update('availability',e.target.value)}><option>Available</option><option>Unavailable</option></select></Field><Field label="Status"><select className={inputClass} value={form.facility_status} onChange={e => update('facility_status',e.target.value)}><option>Active</option><option>Inactive</option><option>Maintenance</option></select></Field></div></>}
      {modal === 'equipment' && <><Field label="Equipment name"><input className={inputClass} value={form.equipment_name} onChange={e => update('equipment_name',e.target.value)} required/></Field><Field label="Sport"><input className={inputClass} value={form.sport_type} onChange={e => update('sport_type',e.target.value)} required/></Field><div className="grid grid-cols-2 gap-3"><Field label="Total quantity"><input className={inputClass} type="number" min="1" value={form.total_quantity} onChange={e => update('total_quantity',Number(e.target.value))} required/></Field><Field label="Status"><select className={inputClass} value={form.equipment_status} onChange={e => update('equipment_status',e.target.value)}><option>Active</option><option>Inactive</option><option>Maintenance</option></select></Field></div></>}
      {modal === 'slot' && <><Field label="Facility"><select className={inputClass} value={form.facility_id} onChange={e => update('facility_id',e.target.value)} required>{facilities.map(f => <option key={f.facility_id} value={f.facility_id}>{f.facility_name} — {f.sport_type}</option>)}</select></Field><Field label="Booking date"><input className={inputClass} type="date" value={String(form.booking_date || '').slice(0,10)} onChange={e => update('booking_date',e.target.value)} required/></Field><div className="grid grid-cols-2 gap-3"><Field label="Start time"><input className={inputClass} type="time" value={String(form.start_time || '').slice(0,5)} onChange={e => update('start_time',e.target.value)} required/></Field><Field label="End time"><input className={inputClass} type="time" value={String(form.end_time || '').slice(0,5)} onChange={e => update('end_time',e.target.value)} required/></Field></div><Field label="Status"><select className={inputClass} value={form.slot_status} onChange={e => update('slot_status',e.target.value)}><option>Available</option><option>Unavailable</option><option>Booked</option></select></Field></>}
      <div className="flex justify-end gap-2 pt-2"><button type="button" className={secondary} onClick={() => setModal('')}>Cancel</button><button className={btn} type="submit">Save changes</button></div>
    </form></Modal>}
  </div>
}

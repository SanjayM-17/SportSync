
import { useEffect, useState } from 'react'
import {
  CheckCircle2, Clock3, RefreshCw, XCircle,
  Plus, Pencil, Trash2, Trophy, Building2,
  Package, CalendarClock
} from 'lucide-react'
import { facultyApi, resourceApi, errMsg } from '../api.js'

const emptySport = { sport_name: '', sport_status: 'Active' }
const emptyFacility = {
  facility_name: '', facility_type: 'Court', sport_type: '',
  capacity: 8, location: '', availability: 'Available',
  facility_status: 'Active'
}
const emptyEquipment = {
  equipment_name: '', sport_type: '',
  total_quantity: 1, equipment_status: 'Active'
}
const emptySlot = {
  facility_id: '', booking_date: '', start_time: '',
  end_time: '', slot_status: 'Available'
}

// Convert API time values (HH:MM[:SS] or seconds since midnight) to seconds.
const timeToSeconds = (value) => {
  if (value === null || value === undefined || value === '') return null

  if (typeof value === 'number' || /^\d+$/.test(String(value).trim())) {
    const seconds = Number(value)
    return Number.isFinite(seconds) && seconds >= 0 && seconds < 86400
      ? seconds
      : null
  }

  const match = String(value).trim().match(/^(\d{1,2}):(\d{2})(?::(\d{2}))?$/)
  if (!match) return null

  const hours = Number(match[1])
  const minutes = Number(match[2])
  const seconds = Number(match[3] || 0)
  if (hours > 23 || minutes > 59 || seconds > 59) return null

  return hours * 3600 + minutes * 60 + seconds
}

const formatBookingTime = (value) => {
  const totalSeconds = timeToSeconds(value)
  if (totalSeconds === null) return String(value ?? '')

  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const displayHour = hours % 12 || 12
  const suffix = hours >= 12 ? 'PM' : 'AM'

  return `${String(displayHour).padStart(2, '0')}:${String(minutes).padStart(2, '0')} ${suffix}`
}

// Show today's slots that are still in progress or upcoming, plus all future dates.
const isCurrentOrFutureSlot = (slot) => {
  const slotDate = String(slot.booking_date ?? '').slice(0, 10)
  if (!/^\d{4}-\d{2}-\d{2}$/.test(slotDate)) return false

  const now = new Date()
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`

  if (slotDate > today) return true
  if (slotDate < today) return false

  const endSeconds = timeToSeconds(slot.end_time)
  if (endSeconds === null) return false

  const currentSeconds = now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds()
  return endSeconds > currentSeconds
}

const tabs = [
  { id: 'bookings', label: 'Bookings', icon: Clock3 },
  { id: 'sports', label: 'Sports', icon: Trophy },
  { id: 'facilities', label: 'Facilities', icon: Building2 },
  { id: 'equipment', label: 'Equipment', icon: Package },
  { id: 'slots', label: 'Timeslots', icon: CalendarClock },
]

export default function Faculty() {
  const [tab, setTab] = useState('bookings')
  const [rows, setRows] = useState([])
  const [sports, setSports] = useState([])
  const [facilities, setFacilities] = useState([])
  const [equipment, setEquipment] = useState([])
  const [slots, setSlots] = useState([])

  const [loading, setLoading] = useState(false)
  const [busyId, setBusyId] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState({})
  const [saving, setSaving] = useState(false)

  const loadBookings = async () => {
    const data = await facultyApi.pendingBookings()
    setRows(data.bookings || [])
  }

  const loadResources = async () => {
    const [s, f, e, t] = await Promise.all([
      resourceApi.getSports(),
      resourceApi.getFacilities(),
      resourceApi.getEquipment(),
      resourceApi.getSlots(),
    ])
    setSports(s.sports || [])
    setFacilities(f.facilities || [])
    setEquipment(e.equipment || [])
    setSlots(t.timeslots || [])
  }

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      if (tab === 'bookings') await loadBookings()
      else await loadResources()
    } catch (e) {
      setError(errMsg(e))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [tab])

  const review = async (row, decision) => {
    let rejection_reason
    if (decision === 'reject') {
      rejection_reason = window.prompt('Enter a reason for rejecting this booking:') || ''
      if (!rejection_reason.trim()) return
    }

    setBusyId(row.booking_id)
    setError('')
    setNotice('')

    try {
      const result = await facultyApi.reviewBooking(
        row.booking_id,
        { decision, rejection_reason }
      )
      setNotice(result.message || `Booking ${decision}d.`)
      await loadBookings()
    } catch (e) {
      setError(errMsg(e))
    } finally {
      setBusyId('')
    }
  }

  const startAdd = () => {
    const defaults = {
      sports: emptySport,
      facilities: { ...emptyFacility, sport_type: sports[0]?.sport_name || '' },
      equipment: { ...emptyEquipment, sport_type: sports[0]?.sport_name || '' },
      slots: { ...emptySlot, facility_id: facilities[0]?.facility_id || '' },
    }
    setEditing(null)
    setForm({ ...(defaults[tab] || {}) })
    setError('')
    setNotice('')
  }

  const startEdit = (item) => {
    setEditing(item)
    if (tab === 'sports') {
      setForm({ sport_name: item.sport_name, sport_status: item.sport_status })
    } else if (tab === 'facilities') {
      setForm({
        facility_name: item.facility_name,
        facility_type: item.facility_type,
        sport_type: item.sport_type,
        capacity: item.capacity,
        location: item.location,
        availability: item.availability,
        facility_status: item.facility_status,
      })
    } else if (tab === 'equipment') {
      setForm({
        equipment_name: item.equipment_name,
        sport_type: item.sport_type,
        total_quantity: item.total_quantity,
        equipment_status: item.equipment_status,
      })
    } else {
      setForm({
        booking_date: String(item.booking_date).slice(0, 10),
        start_time: String(item.start_time).slice(0, 8),
        end_time: String(item.end_time).slice(0, 8),
        slot_status: item.slot_status,
      })
    }
    setError('')
    setNotice('')
  }

  const save = async (event) => {
    event.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')

    try {
      if (tab === 'sports') {
        if (editing) {
          await resourceApi.updateSport(editing.sport_id, form)
        } else {
          await resourceApi.addSport(form)
        }
      } else if (tab === 'facilities') {
        if (editing) {
          await resourceApi.updateFacility(editing.facility_id, form)
        } else {
          await resourceApi.addFacility(form)
        }
      } else if (tab === 'equipment') {
        if (editing) {
          await resourceApi.updateEquipment(editing.equipment_id, form)
        } else {
          await resourceApi.addEquipment(form)
        }
      } else if (tab === 'slots') {
        if (editing) {
          await resourceApi.updateSlot(editing.slot_id, form)
        } else {
          await resourceApi.addSlot(form)
        }
      }

      setNotice(editing ? 'Resource updated successfully.' : 'Resource created successfully.')
      setForm({})
      setEditing(null)
      await loadResources()
    } catch (e) {
      setError(errMsg(e))
    } finally {
      setSaving(false)
    }
  }

  const deactivate = async (item) => {
    const id = item.sport_id || item.facility_id ||
      item.equipment_id || item.slot_id

    if (!window.confirm('Are you sure you want to deactivate this resource?')) return

    setBusyId(id)
    setError('')
    setNotice('')

    try {
      if (tab === 'sports') await resourceApi.deleteSport(id)
      else if (tab === 'facilities') await resourceApi.deleteFacility(id)
      else if (tab === 'equipment') await resourceApi.deleteEquipment(id)
      else await resourceApi.deleteSlot(id)

      setNotice('Resource deactivated successfully.')
      await loadResources()
    } catch (e) {
      setError(errMsg(e))
    } finally {
      setBusyId('')
    }
  }

  const resourceData = {
    sports,
    facilities,
    equipment,
    slots,
  }[tab] || []

  const data = tab === 'slots'
    ? resourceData.filter(isCurrentOrFutureSlot)
    : resourceData

  const idOf = (item) =>
    item.sport_id || item.facility_id ||
    item.equipment_id || item.slot_id

  const field = (name, label, type = 'text', options = null) => (
    <label className="block text-sm font-semibold">
      <span className="mb-1 block text-ink/65">{label}</span>
      {options ? (
        <select
          required
          value={form[name] ?? ''}
          onChange={e => setForm({ ...form, [name]: e.target.value })}
          className="w-full rounded-xl border border-ink/15 bg-white px-3 py-2.5"
        >
          {options.map(option => (
            <option key={option} value={option}>{option}</option>
          ))}
        </select>
      ) : (
        <input
          required
          type={type}
          min={type === 'number' ? 1 : undefined}
          value={form[name] ?? ''}
          onChange={e => setForm({
            ...form,
            [name]: type === 'number' ? Number(e.target.value) : e.target.value
          })}
          className="w-full rounded-xl border border-ink/15 px-3 py-2.5"
        />
      )}
    </label>
  )

  return (
    <div className="space-y-6 pb-8">
      <div>
        <p className="text-xs font-bold uppercase tracking-widest text-court">
          Faculty workspace
        </p>
        <h1 className="mt-2 text-3xl font-extrabold">
          Campus resource management
        </h1>
        <p className="mt-2 text-sm text-ink/55">
          Manage sports resources and review Student booking requests.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {tabs.map(item => {
          const Icon = item.icon
          return (
            <button
              key={item.id}
              onClick={() => {
                setTab(item.id)
                setEditing(null)
                setForm({})
                setNotice('')
                setError('')
              }}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-3 text-sm font-bold ${
                tab === item.id
                  ? 'bg-court text-white'
                  : 'border border-ink/10 bg-white'
              }`}
            >
              <Icon size={16} />
              {item.label}
            </button>
          )
        })}
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">
          {notice}
        </div>
      )}

      {tab === 'bookings' ? (
        <>
          <div className="flex justify-end">
            <button onClick={load} disabled={loading} className="inline-flex items-center gap-2 rounded-xl border bg-white px-4 py-2.5 text-sm font-bold">
              <RefreshCw size={16} /> Refresh
            </button>
          </div>

          {loading ? (
            <div className="rounded-2xl bg-white p-8 text-center">Loading pending requests…</div>
          ) : rows.length === 0 ? (
            <div className="rounded-2xl border bg-white p-10 text-center">
              <CheckCircle2 size={36} className="mx-auto text-turf" />
              <h2 className="mt-3 text-lg font-bold">No pending requests</h2>
              <p className="mt-1 text-sm text-ink/55">New Student booking requests will appear here.</p>
            </div>
          ) : rows.map(row => (
            <article key={row.booking_id} className="rounded-2xl border bg-white p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800">Pending</span>
                  <h2 className="mt-2 text-lg font-extrabold">{row.facility_name} · {row.sport_type}</h2>
                  <p className="mt-1 text-sm text-ink/60">
                    Requested by {row.full_name} ({row.user_id})
                  </p>
                </div>
                <div className="flex gap-2">
                  <button disabled={busyId === row.booking_id} onClick={() => review(row, 'approve')} className="inline-flex items-center gap-2 rounded-xl bg-court px-4 py-2.5 text-sm font-bold text-white disabled:opacity-50">
                    <CheckCircle2 size={16} /> Approve
                  </button>
                  <button disabled={busyId === row.booking_id} onClick={() => review(row, 'reject')} className="inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-bold disabled:opacity-50">
                    <XCircle size={16} /> Reject
                  </button>
                </div>
              </div>
              <div className="mt-4 grid gap-3 border-t pt-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                <p><span className="block text-xs text-ink/45">Date</span><b>{String(row.booking_date).slice(0, 10)}</b></p>
                <p><span className="block text-xs text-ink/45">Time</span><b>{formatBookingTime(row.start_time)} – {formatBookingTime(row.end_time)}</b></p>
                <p><span className="block text-xs text-ink/45">Participants</span><b>{row.participants}</b></p>
                <p><span className="block text-xs text-ink/45">Equipment</span><b>{row.equipment_name ? `${row.equipment_quantity} × ${row.equipment_name}` : 'None'}</b></p>
              </div>
              <p className="mt-3 flex items-center gap-2 text-xs text-ink/45">
                <Clock3 size={14} /> Pending requests are subject to availability checks during approval.
              </p>
            </article>
          ))}
        </>
      ) : (
        <section className="rounded-2xl border border-ink/8 bg-white p-5 sm:p-7">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-xl font-extrabold">
                {tabs.find(t => t.id === tab)?.label} management
              </h2>
              <p className="mt-1 text-sm text-ink/55">
                Add, edit and deactivate resources.
              </p>
            </div>
            <div className="flex gap-2">
              <button onClick={load} disabled={loading} className="inline-flex items-center gap-2 rounded-xl border px-3 py-2.5 text-sm font-bold">
                <RefreshCw size={15} /> Refresh
              </button>
              <button onClick={startAdd} className="inline-flex items-center gap-2 rounded-xl bg-court px-4 py-2.5 text-sm font-bold text-white">
                <Plus size={16} /> Add new
              </button>
            </div>
          </div>

          {form && Object.keys(form).length > 0 && (
            <form onSubmit={save} className="mb-6 rounded-xl border border-ink/10 bg-[#f7f9fc] p-4">
              <h3 className="mb-4 font-extrabold">
                {editing ? 'Edit resource' : 'Create resource'}
              </h3>

              <div className="grid gap-4 sm:grid-cols-2">
                {tab === 'sports' && (
                  <>
                    {field('sport_name', 'Sport name')}
                    {field('sport_status', 'Status', 'text', ['Active', 'Inactive'])}
                  </>
                )}

                {tab === 'facilities' && (
                  <>
                    {field('facility_name', 'Facility name')}
                    {field('facility_type', 'Facility type')}
                    {field('sport_type', 'Sport', 'text', sports.map(s => s.sport_name))}
                    {field('capacity', 'Capacity', 'number')}
                    {field('location', 'Location')}
                    {field('availability', 'Availability', 'text', ['Available', 'Unavailable'])}
                    {field('facility_status', 'Status', 'text', ['Active', 'Inactive', 'Maintenance'])}
                  </>
                )}

                {tab === 'equipment' && (
                  <>
                    {field('equipment_name', 'Equipment name')}
                    {field('sport_type', 'Sport', 'text', sports.map(s => s.sport_name))}
                    {field('total_quantity', 'Total quantity', 'number')}
                    {field('equipment_status', 'Status', 'text', ['Active', 'Inactive', 'Maintenance'])}
                  </>
                )}

                {tab === 'slots' && (
                  <>
                    {editing ? (
                      <p className="text-sm text-ink/55">
                        Facility: {(() => {
                          const facility = facilities.find(f => f.facility_id === editing.facility_id)
                          return facility
                            ? `${facility.facility_name} — ${facility.sport_type} — ${facility.location || 'Location not set'}`
                            : editing.facility_id
                        })()}
                      </p>
                    ) : (
                      <label className="block text-sm font-semibold">
                        <span className="mb-1 block text-ink/65">Facility</span>
                        <select
                          required
                          value={form.facility_id ?? ''}
                          onChange={e => setForm({ ...form, facility_id: e.target.value })}
                          className="w-full rounded-xl border border-ink/15 bg-white px-3 py-2.5"
                        >
                          <option value="" disabled>Select a facility</option>
                          {facilities
                            .filter(f => f.facility_status === 'Active' && f.availability === 'Available')
                            .map(f => (
                              <option key={f.facility_id} value={f.facility_id}>
                                {`${f.facility_name} — ${f.sport_type} — ${f.location || 'Location not set'} (Capacity: ${f.capacity})`}
                              </option>
                            ))}
                        </select>
                        <span className="mt-1 block text-xs font-normal text-ink/50">
                          Select by facility name. The facility ID is handled automatically.
                        </span>
                      </label>
                    )}
                    {field('booking_date', 'Booking date', 'date')}
                    {field('start_time', 'Start time', 'time')}
                    {field('end_time', 'End time', 'time')}
                    {field('slot_status', 'Status', 'text', ['Available', 'Booked', 'Unavailable'])}
                  </>
                )}
              </div>

              <div className="mt-4 flex gap-2">
                <button disabled={saving} type="submit" className="rounded-xl bg-court px-5 py-2.5 text-sm font-bold text-white disabled:opacity-50">
                  {saving ? 'Saving…' : editing ? 'Save changes' : 'Create'}
                </button>
                <button type="button" onClick={() => { setForm({}); setEditing(null) }} className="rounded-xl border px-5 py-2.5 text-sm font-bold">
                  Cancel
                </button>
              </div>
            </form>
          )}

          {loading ? (
            <p className="py-8 text-center text-sm text-ink/55">Loading resources…</p>
          ) : data.length === 0 ? (
            <p className="rounded-xl bg-[#f7f9fc] p-8 text-center text-sm text-ink/55">
              {tab === 'slots' ? 'No current or upcoming timeslots found.' : 'No resources found.'}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b text-xs uppercase text-ink/50">
                    <th className="p-3">Resource</th>
                    <th className="p-3">Details</th>
                    <th className="p-3">Status</th>
                    <th className="p-3">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data.map(item => (
                    <tr key={idOf(item)} className="border-b border-ink/8">
                      <td className="p-3 font-bold">
                        {item.sport_name || item.facility_name ||
                          item.equipment_name ||
                          `${formatBookingTime(item.start_time)} – ${formatBookingTime(item.end_time)}`}
                      </td>
                      <td className="p-3 text-ink/60">
                        {tab === 'slots'
                          ? `${facilities.find(f => f.facility_id === item.facility_id)?.facility_name || item.facility_id} · ${item.booking_date}`
                          : item.sport_type ||
                          item.location ||
                          (item.total_quantity !== undefined
                            ? `${item.available_quantity} / ${item.total_quantity} available`
                            : item.booking_date || item.sport_id)}
                      </td>
                      <td className="p-3">{item.sport_status || item.facility_status || item.equipment_status || item.slot_status || item.availability}</td>
                      <td className="p-3">
                        <div className="flex gap-2">
                          <button title="Edit" onClick={() => startEdit(item)} className="rounded-lg border p-2">
                            <Pencil size={15} />
                          </button>
                          <button title="Deactivate" disabled={busyId === idOf(item)} onClick={() => deactivate(item)} className="rounded-lg border p-2 text-red-600 disabled:opacity-50">
                            <Trash2 size={15} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  )
}

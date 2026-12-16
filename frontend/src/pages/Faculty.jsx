
import { useEffect, useState } from 'react'
import {
  CheckCircle2,
  Clock3,
  RefreshCw,
  XCircle,
  Plus,
  Pencil,
  Ban,
  Trophy,
  Package,
  CalendarDays
} from 'lucide-react'

import { facultyApi, adminApi, errMsg } from '../api.js'

// ==========================================
// FACULTY WORKSPACE
// ==========================================

export default function Faculty() {
  // ----------------------------------------
  // BOOKING REQUESTS
  // ----------------------------------------

  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  // ----------------------------------------
  // RESOURCE MANAGEMENT
  // ----------------------------------------

  const [sports, setSports] = useState([])
  const [equipment, setEquipment] = useState([])
  const [slots, setSlots] = useState([])

  const [resourceLoading, setResourceLoading] = useState(true)
  const [resourceError, setResourceError] = useState('')
  const [resourceNotice, setResourceNotice] = useState('')
  const [resourceBusy, setResourceBusy] = useState(false)

  // ----------------------------------------
  // SPORT FORM
  // ----------------------------------------

  const [sportForm, setSportForm] = useState({
    sport_name: '',
    description: ''
  })

  const [editingSport, setEditingSport] = useState('')

  // ----------------------------------------
  // EQUIPMENT FORM
  // ----------------------------------------

  const [equipmentForm, setEquipmentForm] = useState({
    equipment_name: '',
    sport_type: '',
    total_quantity: 1,
    equipment_status: 'Active'
  })

  const [editingEquipment, setEditingEquipment] = useState('')

  // ----------------------------------------
  // TIMESLOT FORM
  // ----------------------------------------

  const [slotForm, setSlotForm] = useState({
    facility_id: '',
    booking_date: '',
    start_time: '',
    end_time: '',
    slot_status: 'Available'
  })

  const [editingSlot, setEditingSlot] = useState('')

  // ==========================================
  // LOAD BOOKING REQUESTS
  // ==========================================

  const loadBookings = async () => {
    setLoading(true)
    setError('')

    try {
      const data = await facultyApi.pendingBookings()
      setRows(data.bookings || [])
    } catch (e) {
      setError(errMsg(e))
    } finally {
      setLoading(false)
    }
  }

  // ==========================================
  // LOAD RESOURCE DATA
  // ==========================================

  const loadResources = async () => {
    setResourceLoading(true)
    setResourceError('')

    try {
      const results = await Promise.all([
        adminApi.sports(),
        adminApi.equipment(),
        adminApi.slots()
      ])

      setSports(results[0].sports || [])
      setEquipment(results[1].equipment || [])
      setSlots(results[2].timeslots || [])
    } catch (e) {
      setResourceError(errMsg(e))
    } finally {
      setResourceLoading(false)
    }
  }

  const refreshAll = async () => {
    await Promise.all([
      loadBookings(),
      loadResources()
    ])
  }

  useEffect(() => {
    refreshAll()
  }, [])

  // ==========================================
  // REVIEW BOOKING
  // ==========================================

  const review = async (row, decision) => {
    let rejection_reason

    if (decision === 'reject') {
      rejection_reason =
        window.prompt('Enter a reason for rejecting this booking:') || ''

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

  // ==========================================
  // RESOURCE FORM HELPERS
  // ==========================================

  const clearResourceMessages = () => {
    setResourceError('')
    setResourceNotice('')
  }

  const runResourceAction = async (action, successMessage) => {
    setResourceBusy(true)
    clearResourceMessages()

    try {
      const result = await action()

      setResourceNotice(
        result?.message || successMessage
      )

      await loadResources()
      return true
    } catch (e) {
      setResourceError(errMsg(e))
      return false
    } finally {
      setResourceBusy(false)
    }
  }

  // ==========================================
  // SPORT MANAGEMENT
  // ==========================================

  const saveSport = async (e) => {
    e.preventDefault()

    const payload = {
      sport_name: sportForm.sport_name.trim(),
      description: sportForm.description.trim() || null
    }

    if (!payload.sport_name) return

    const success = await runResourceAction(
      () => editingSport
        ? adminApi.updateSport(editingSport, payload)
        : adminApi.createSport(payload),
      editingSport ? 'Sport updated successfully.' : 'Sport added successfully.'
    )

    if (success) {
      setSportForm({ sport_name: '', description: '' })
      setEditingSport('')
    }
  }

  const editSport = (sport) => {
    setEditingSport(sport.sport_id)

    setSportForm({
      sport_name: sport.sport_name || '',
      description: sport.description || ''
    })

    clearResourceMessages()
  }

  const cancelSportEdit = () => {
    setEditingSport('')
    setSportForm({ sport_name: '', description: '' })
  }

  const deactivateSport = async (sport) => {
    if (!window.confirm(
      `Deactivate ${sport.sport_name}?`
    )) return

    await runResourceAction(
      () => adminApi.deactivateSport(sport.sport_id),
      'Sport deactivated successfully.'
    )
  }

  // ==========================================
  // EQUIPMENT MANAGEMENT
  // ==========================================

  const saveEquipment = async (e) => {
    e.preventDefault()

    const payload = {
      equipment_name: equipmentForm.equipment_name.trim(),
      sport_type: equipmentForm.sport_type,
      total_quantity: Number(equipmentForm.total_quantity),
      equipment_status: equipmentForm.equipment_status
    }

    if (
      !payload.equipment_name ||
      !payload.sport_type ||
      payload.total_quantity < 1
    ) return

    const success = await runResourceAction(
      () => editingEquipment
        ? adminApi.updateEquipment(editingEquipment, payload)
        : adminApi.createEquipment(payload),
      editingEquipment
        ? 'Equipment updated successfully.'
        : 'Equipment added successfully.'
    )

    if (success) {
      setEquipmentForm({
        equipment_name: '',
        sport_type: '',
        total_quantity: 1,
        equipment_status: 'Active'
      })

      setEditingEquipment('')
    }
  }

  const editEquipment = (item) => {
    setEditingEquipment(item.equipment_id)

    setEquipmentForm({
      equipment_name: item.equipment_name || '',
      sport_type: item.sport_type || '',
      total_quantity: item.total_quantity || 1,
      equipment_status: item.equipment_status || 'Active'
    })

    clearResourceMessages()
  }

  const cancelEquipmentEdit = () => {
    setEditingEquipment('')

    setEquipmentForm({
      equipment_name: '',
      sport_type: '',
      total_quantity: 1,
      equipment_status: 'Active'
    })
  }

  const deactivateEquipment = async (item) => {
    if (!window.confirm(
      `Deactivate ${item.equipment_name}?`
    )) return

    await runResourceAction(
      () => adminApi.deactivateEquipment(item.equipment_id),
      'Equipment deactivated successfully.'
    )
  }

  // ==========================================
  // TIMESLOT MANAGEMENT
  // ==========================================

  const saveSlot = async (e) => {
    e.preventDefault()

    const payload = editingSlot
      ? {
          booking_date: slotForm.booking_date,
          start_time: slotForm.start_time,
          end_time: slotForm.end_time,
          slot_status: slotForm.slot_status
        }
      : {
          facility_id: slotForm.facility_id.trim(),
          booking_date: slotForm.booking_date,
          start_time: slotForm.start_time,
          end_time: slotForm.end_time,
          slot_status: slotForm.slot_status
        }

    if (
      !slotForm.booking_date ||
      !slotForm.start_time ||
      !slotForm.end_time ||
      (!editingSlot && !slotForm.facility_id.trim())
    ) return

    const success = await runResourceAction(
      () => editingSlot
        ? adminApi.updateSlot(editingSlot, payload)
        : adminApi.createSlot(payload),
      editingSlot
        ? 'Timeslot updated successfully.'
        : 'Timeslot created successfully.'
    )

    if (success) {
      cancelSlotEdit()
    }
  }

  const editSlot = (slot) => {
    setEditingSlot(slot.slot_id)

    setSlotForm({
      facility_id: slot.facility_id || '',
      booking_date: String(slot.booking_date || '').slice(0, 10),
      start_time: String(slot.start_time || '').slice(0, 5),
      end_time: String(slot.end_time || '').slice(0, 5),
      slot_status: slot.slot_status || 'Available'
    })

    clearResourceMessages()
  }

  const cancelSlotEdit = () => {
    setEditingSlot('')

    setSlotForm({
      facility_id: '',
      booking_date: '',
      start_time: '',
      end_time: '',
      slot_status: 'Available'
    })
  }

  const deactivateSlot = async (slot) => {
    if (!window.confirm(
      'Mark this timeslot as unavailable?'
    )) return

    await runResourceAction(
      () => adminApi.deleteSlot(slot.slot_id),
      'Timeslot marked unavailable.'
    )
  }

  // ==========================================
  // COMMON STYLES
  // ==========================================

  const inputClass =
    'w-full rounded-xl border border-ink/10 bg-white px-3 py-2.5 text-sm outline-none focus:border-court'

  const primaryButton =
    'inline-flex items-center justify-center gap-2 rounded-xl bg-court px-4 py-2.5 text-sm font-bold text-white disabled:opacity-50'

  const secondaryButton =
    'inline-flex items-center justify-center gap-2 rounded-xl border border-ink/10 bg-white px-3 py-2 text-sm font-bold disabled:opacity-50'

  const sectionClass =
    'rounded-2xl border border-ink/8 bg-white p-5 space-y-5'

  // ==========================================
  // USER INTERFACE
  // ==========================================

  return (
    <div className="space-y-8 pb-8">

      {/* =====================================
          HEADER
      ===================================== */}

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-court">
            Faculty workspace
          </p>

          <h1 className="mt-2 text-3xl font-extrabold">
            Faculty Dashboard
          </h1>

          <p className="mt-2 text-sm text-ink/55">
            Review booking requests and manage sports resources.
          </p>
        </div>

        <button
          onClick={refreshAll}
          disabled={loading || resourceLoading}
          className={secondaryButton}
        >
          <RefreshCw
            size={16}
            className={loading || resourceLoading ? 'animate-spin' : ''}
          />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {notice && (
        <div className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">
          {notice}
        </div>
      )}

      {/* =====================================
          BOOKING REQUESTS
      ===================================== */}

      <section className="space-y-4">

        <div>
          <h2 className="text-xl font-extrabold">
            Booking requests
          </h2>

          <p className="mt-1 text-sm text-ink/55">
            Review pending student and team booking requests.
          </p>
        </div>

        {loading ? (
          <div className="rounded-2xl bg-white p-8 text-center text-sm text-ink/55">
            Loading pending requests…
          </div>
        ) : rows.length === 0 ? (
          <div className="rounded-2xl border border-ink/8 bg-white p-10 text-center">
            <CheckCircle2 size={36} className="mx-auto text-turf" />

            <h3 className="mt-3 text-lg font-bold">
              No pending requests
            </h3>

            <p className="mt-1 text-sm text-ink/55">
              New student and team requests will appear here.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {rows.map(row => (
              <article
                key={row.booking_id}
                className="rounded-2xl border border-ink/8 bg-white p-5"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800">
                        Pending
                      </span>

                      <span className="text-xs text-ink/40">
                        {row.booking_id}
                      </span>
                    </div>

                    <h3 className="mt-2 text-lg font-extrabold">
                      {row.facility_name} · {row.sport_type}
                    </h3>

                    <p className="mt-1 text-sm text-ink/60">
                      Requested by {row.full_name} ({row.user_id})
                    </p>
                  </div>

                  <div className="flex gap-2">
                    <button
                      disabled={busyId === row.booking_id}
                      onClick={() => review(row, 'approve')}
                      className={`${primaryButton} bg-court`}
                    >
                      <CheckCircle2 size={16} />
                      Approve
                    </button>

                    <button
                      disabled={busyId === row.booking_id}
                      onClick={() => review(row, 'reject')}
                      className={secondaryButton}
                    >
                      <XCircle size={16} />
                      Reject
                    </button>
                  </div>
                </div>

                <div className="mt-4 grid gap-3 border-t border-ink/8 pt-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                  <p>
                    <span className="block text-xs text-ink/45">Date</span>
                    <b>{String(row.booking_date).slice(0, 10)}</b>
                  </p>

                  <p>
                    <span className="block text-xs text-ink/45">Time</span>
                    <b>
                      {String(row.start_time).slice(0, 5)} – {String(row.end_time).slice(0, 5)}
                    </b>
                  </p>

                  <p>
                    <span className="block text-xs text-ink/45">Participants</span>
                    <b>{row.participants}</b>
                  </p>

                  <p>
                    <span className="block text-xs text-ink/45">Equipment</span>
                    <b>
                      {row.equipment_name
                        ? `${row.equipment_quantity} × ${row.equipment_name}`
                        : 'None'}
                    </b>
                  </p>
                </div>

                <p className="mt-3 flex items-center gap-2 text-xs text-ink/45">
                  <Clock3 size={14} />
                  Pending requests do not reserve the facility or equipment.
                  Approval rechecks availability.
                </p>
              </article>
            ))}
          </div>
        )}
      </section>

      {/* =====================================
          RESOURCE MANAGEMENT
      ===================================== */}

      <div className="border-t border-ink/10 pt-7 space-y-6">

        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-court">
            Resource administration
          </p>

          <h2 className="mt-2 text-2xl font-extrabold">
            Manage Sports Resources
          </h2>

          <p className="mt-1 text-sm text-ink/55">
            Add and maintain sports, equipment and timeslots.
          </p>
        </div>

        {resourceError && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {resourceError}
          </div>
        )}

        {resourceNotice && (
          <div className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">
            {resourceNotice}
          </div>
        )}

        {resourceLoading ? (
          <div className="rounded-2xl bg-white p-8 text-center text-sm text-ink/55">
            Loading resource information…
          </div>
        ) : (
          <>

            {/* =================================
                SPORTS
            ================================= */}

            <section className={sectionClass}>

              <div className="flex items-center gap-3">
                <div className="rounded-xl bg-amber-50 p-3 text-amber-700">
                  <Trophy size={22} />
                </div>

                <div>
                  <h3 className="text-lg font-extrabold">
                    Sports Management
                  </h3>

                  <p className="text-sm text-ink/55">
                    Add, edit and deactivate sports.
                  </p>
                </div>
              </div>

              <form onSubmit={saveSport} className="grid gap-3 md:grid-cols-2">

                <input
                  className={inputClass}
                  placeholder="Sport name"
                  value={sportForm.sport_name}
                  onChange={e => setSportForm({
                    ...sportForm,
                    sport_name: e.target.value
                  })}
                  required
                  minLength={2}
                  maxLength={50}
                />

                <input
                  className={inputClass}
                  placeholder="Description (optional)"
                  value={sportForm.description}
                  onChange={e => setSportForm({
                    ...sportForm,
                    description: e.target.value
                  })}
                  maxLength={255}
                />

                <div className="flex flex-wrap gap-2 md:col-span-2">
                  <button
                    type="submit"
                    disabled={resourceBusy}
                    className={primaryButton}
                  >
                    <Plus size={16} />
                    {editingSport ? 'Update Sport' : 'Add Sport'}
                  </button>

                  {editingSport && (
                    <button
                      type="button"
                      onClick={cancelSportEdit}
                      className={secondaryButton}
                    >
                      Cancel
                    </button>
                  )}
                </div>
              </form>

              <div className="space-y-3">
                {sports.length === 0 ? (
                  <p className="text-sm text-ink/50">
                    No sports found.
                  </p>
                ) : sports.map(sport => (
                  <div
                    key={sport.sport_id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-ink/8 p-4"
                  >
                    <div>
                      <h4 className="font-bold">
                        {sport.sport_name}
                      </h4>

                      <p className="text-xs text-ink/50">
                        {sport.description || 'No description'}
                      </p>

                      <span className={`mt-1 inline-block text-xs font-bold ${
                        sport.sport_status === 'Active'
                          ? 'text-green-700'
                          : 'text-red-600'
                      }`}>
                        {sport.sport_status}
                      </span>
                    </div>

                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => editSport(sport)}
                        className={secondaryButton}
                      >
                        <Pencil size={14} />
                        Edit
                      </button>

                      {sport.sport_status === 'Active' && (
                        <button
                          type="button"
                          disabled={resourceBusy}
                          onClick={() => deactivateSport(sport)}
                          className={secondaryButton}
                        >
                          <Ban size={14} />
                          Deactivate
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* =================================
                EQUIPMENT
            ================================= */}

            <section className={sectionClass}>

              <div className="flex items-center gap-3">
                <div className="rounded-xl bg-blue-50 p-3 text-blue-700">
                  <Package size={22} />
                </div>

                <div>
                  <h3 className="text-lg font-extrabold">
                    Equipment Management
                  </h3>

                  <p className="text-sm text-ink/55">
                    Manage equipment names, sports and stock quantities.
                  </p>
                </div>
              </div>

              <form onSubmit={saveEquipment} className="grid gap-3 md:grid-cols-2">

                <input
                  className={inputClass}
                  placeholder="Equipment name"
                  value={equipmentForm.equipment_name}
                  onChange={e => setEquipmentForm({
                    ...equipmentForm,
                    equipment_name: e.target.value
                  })}
                  required
                  minLength={2}
                />

                <select
                  className={inputClass}
                  value={equipmentForm.sport_type}
                  onChange={e => setEquipmentForm({
                    ...equipmentForm,
                    sport_type: e.target.value
                  })}
                  required
                >
                  <option value="">Select sport</option>

                  {sports
                    .filter(s => s.sport_status === 'Active')
                    .map(sport => (
                      <option
                        key={sport.sport_id}
                        value={sport.sport_name}
                      >
                        {sport.sport_name}
                      </option>
                    ))}
                </select>

                <input
                  className={inputClass}
                  type="number"
                  min="1"
                  placeholder="Total quantity"
                  value={equipmentForm.total_quantity}
                  onChange={e => setEquipmentForm({
                    ...equipmentForm,
                    total_quantity: e.target.value
                  })}
                  required
                />

                <select
                  className={inputClass}
                  value={equipmentForm.equipment_status}
                  onChange={e => setEquipmentForm({
                    ...equipmentForm,
                    equipment_status: e.target.value
                  })}
                >
                  <option value="Active">Active</option>
                  <option value="Maintenance">Maintenance</option>
                  <option value="Inactive">Inactive</option>
                </select>

                <div className="flex flex-wrap gap-2 md:col-span-2">
                  <button
                    type="submit"
                    disabled={resourceBusy}
                    className={primaryButton}
                  >
                    <Plus size={16} />
                    {editingEquipment ? 'Update Equipment' : 'Add Equipment'}
                  </button>

                  {editingEquipment && (
                    <button
                      type="button"
                      onClick={cancelEquipmentEdit}
                      className={secondaryButton}
                    >
                      Cancel
                    </button>
                  )}
                </div>
              </form>

              <div className="space-y-3">
                {equipment.length === 0 ? (
                  <p className="text-sm text-ink/50">
                    No equipment found.
                  </p>
                ) : equipment.map(item => (
                  <div
                    key={item.equipment_id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-ink/8 p-4"
                  >
                    <div>
                      <h4 className="font-bold">
                        {item.equipment_name}
                      </h4>

                      <p className="text-xs text-ink/50">
                        Sport: {item.sport_type}
                      </p>

                      <p className="text-xs text-ink/50">
                        Total: {item.total_quantity} · Available: {item.available_quantity}
                      </p>

                      <span className="text-xs font-bold text-green-700">
                        {item.equipment_status}
                      </span>
                    </div>

                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => editEquipment(item)}
                        className={secondaryButton}
                      >
                        <Pencil size={14} />
                        Edit
                      </button>

                      {item.equipment_status === 'Active' && (
                        <button
                          type="button"
                          disabled={resourceBusy}
                          onClick={() => deactivateEquipment(item)}
                          className={secondaryButton}
                        >
                          <Ban size={14} />
                          Deactivate
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* =================================
                TIMESLOTS
            ================================= */}

            <section className={sectionClass}>

              <div className="flex items-center gap-3">
                <div className="rounded-xl bg-purple-50 p-3 text-purple-700">
                  <CalendarDays size={22} />
                </div>

                <div>
                  <h3 className="text-lg font-extrabold">
                    Timeslot Management
                  </h3>

                  <p className="text-sm text-ink/55">
                    Create and maintain facility booking timeslots.
                  </p>
                </div>
              </div>

              <form onSubmit={saveSlot} className="grid gap-3 md:grid-cols-2">

                <input
                  className={inputClass}
                  placeholder="Facility ID (e.g. FAC-...)"
                  value={slotForm.facility_id}
                  onChange={e => setSlotForm({
                    ...slotForm,
                    facility_id: e.target.value
                  })}
                  disabled={Boolean(editingSlot)}
                  required={!editingSlot}
                />

                <input
                  className={inputClass}
                  type="date"
                  value={slotForm.booking_date}
                  onChange={e => setSlotForm({
                    ...slotForm,
                    booking_date: e.target.value
                  })}
                  required
                />

                <div>
                  <label className="mb-1 block text-xs font-bold text-ink/55">
                    Start time
                  </label>

                  <input
                    className={inputClass}
                    type="time"
                    value={slotForm.start_time}
                    onChange={e => setSlotForm({
                      ...slotForm,
                      start_time: e.target.value
                    })}
                    required
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-bold text-ink/55">
                    End time
                  </label>

                  <input
                    className={inputClass}
                    type="time"
                    value={slotForm.end_time}
                    onChange={e => setSlotForm({
                      ...slotForm,
                      end_time: e.target.value
                    })}
                    required
                  />
                </div>

                <select
                  className={inputClass}
                  value={slotForm.slot_status}
                  onChange={e => setSlotForm({
                    ...slotForm,
                    slot_status: e.target.value
                  })}
                >
                  <option value="Available">Available</option>
                  <option value="Unavailable">Unavailable</option>
                </select>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="submit"
                    disabled={resourceBusy}
                    className={primaryButton}
                  >
                    <Plus size={16} />
                    {editingSlot ? 'Update Timeslot' : 'Add Timeslot'}
                  </button>

                  {editingSlot && (
                    <button
                      type="button"
                      onClick={cancelSlotEdit}
                      className={secondaryButton}
                    >
                      Cancel
                    </button>
                  )}
                </div>
              </form>

              <div className="space-y-3">
                {slots.length === 0 ? (
                  <p className="text-sm text-ink/50">
                    No timeslots found.
                  </p>
                ) : slots.map(slot => (
                  <div
                    key={slot.slot_id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-ink/8 p-4"
                  >
                    <div>
                      <h4 className="font-bold">
                        {slot.facility_name || slot.facility_id}
                      </h4>

                      <p className="text-xs text-ink/50">
                        {String(slot.booking_date).slice(0, 10)}
                      </p>

                      <p className="text-sm">
                        {String(slot.start_time).slice(0, 5)}
                        {' – '}
                        {String(slot.end_time).slice(0, 5)}
                      </p>

                      <span className={`text-xs font-bold ${
                        slot.slot_status === 'Available'
                          ? 'text-green-700'
                          : 'text-amber-700'
                      }`}>
                        {slot.slot_status}
                      </span>
                    </div>

                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => editSlot(slot)}
                        className={secondaryButton}
                      >
                        <Pencil size={14} />
                        Edit
                      </button>

                      {slot.slot_status !== 'Unavailable' && (
                        <button
                          type="button"
                          disabled={resourceBusy}
                          onClick={() => deactivateSlot(slot)}
                          className={secondaryButton}
                        >
                          <Ban size={14} />
                          Unavailable
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </section>

          </>
        )}
      </div>
    </div>
  )
}

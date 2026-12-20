import { useState } from 'react'
import {
  AlertTriangle, ArrowLeft, ArrowRight, CalendarDays, Check, CheckCircle2,
  Clock3, MapPin, ShieldCheck, Users,
} from 'lucide-react'
import { useAuth } from '../auth.jsx'
import { E1, E3, errMsg } from '../api.js'

const SPORTS = ['Badminton', 'Tennis', 'Basketball', 'Volleyball', 'Squash', 'Football', 'Cricket']
const STEPS = ['Your request', 'Choose facility', 'Select a time', 'Equipment', 'Review']
const fieldClass = 'mt-2 h-12 w-full rounded-xl border border-ink/12 bg-white px-4 text-sm text-ink outline-none transition placeholder:text-ink/35 focus:border-court focus:ring-4 focus:ring-court/10'
const labelClass = 'block text-sm font-bold text-ink'
const optionClass = 'rounded-xl border border-ink/10 bg-white p-4 text-left transition hover:border-court/50 hover:shadow-sm disabled:cursor-wait disabled:opacity-60'

const label = (item) => item.facility_name
  ? `${item.facility_name}${item.capacity ? ` · holds ${item.capacity}` : ''}`
  : item.time_slot || item.equipment_name || JSON.stringify(item)

// API timeslots may contain start_time/end_time without a pre-built time_slot label.
const formatTime = (value) => {
  if (!value) return ''
  const match = String(value).trim().match(/^(\d{1,2}):(\d{2})(?::\d{2})?$/)
  if (!match) return String(value)
  const hours = Number(match[1])
  const minuteValue = Number(match[2])
  if (hours > 23 || minuteValue > 59) return 'Invalid time'
  const minutes = String(minuteValue).padStart(2, '0')
  const suffix = hours >= 12 ? 'PM' : 'AM'
  const displayHour = hours % 12 || 12
  return `${String(displayHour).padStart(2, '0')}:${minutes} ${suffix}`
}

const slotLabel = (item) => {
  if (item?.time_slot && String(item.time_slot).trim()) return item.time_slot
  const start = formatTime(item?.start_time)
  const end = formatTime(item?.end_time)
  if (start && end) return `${start} – ${end}`
  return start || end || 'Time not provided'
}

function Alternatives({ items, onPick }) {
  if (!items?.length) return null
  return (
    <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-4">
      <h3 className="font-bold text-ink">Other options to consider</h3>
      <p className="mt-1 text-sm text-ink/60">Choose an alternative if it works better for you.</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {items.map((item, index) => (
          <button key={index} type="button" className="rounded-lg border border-blue-200 bg-white px-3 py-2 text-sm font-semibold text-court transition hover:bg-blue-50" onClick={() => onPick(item)}>
            {label(item)}
          </button>
        ))}
      </div>
    </div>
  )
}

function SectionHeading({ eyebrow, title, description }) {
  return (
    <div>
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-court">{eyebrow}</p>
      <h2 className="mt-1 font-display text-xl font-extrabold text-ink">{title}</h2>
      {description && <p className="mt-1 text-sm leading-6 text-ink/55">{description}</p>}
    </div>
  )
}

export default function Booking() {
  const { user } = useAuth()
  const [step, setStep] = useState(0)
  const [req, setReq] = useState({ sport: '', participants: 4, booking_date: '' })
  const [facs, setFacs] = useState(null)
  const [fac, setFac] = useState(null)
  const [slots, setSlots] = useState(null)
  const [slot, setSlot] = useState(null)
  const [equip, setEquip] = useState(null)
  const [eq, setEq] = useState(null)
  const [qty, setQty] = useState(1)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [result, setResult] = useState(null)

  const run = async (fn) => {
    setBusy(true)
    setErr('')
    try {
      return await fn()
    } catch (error) {
      setErr(errMsg(error))
    } finally {
      setBusy(false)
    }
  }

 const now = new Date()

   const today = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, '0'),
    String(now.getDate()).padStart(2, '0')
    ].join('-')

  const findFacilities = async () => {
    const response = await run(() => E1.facilities({ ...req, participants: Number(req.participants) }))
    if (response) {
      setFacs(response)
      setFac(null)
      setSlot(null)
      setEq(null)
      setStep(1)
    }
  }

  const pickFacility = async (facility) => {
    const response = await run(() => E1.slots({ facility_id: facility.facility_id, booking_date: req.booking_date }))
    if (response) {
      setFac(facility)
      setSlots(response)
      setSlot(null)
      setEq(null)
      setResult(null)
      setStep(2)
    }
  }

  const pickSlot = async (selectedSlot) => {
    const response = await run(() => E1.equipment({ sport: req.sport, booking_date: req.booking_date, slot_id: selectedSlot.slot_id }))
    if (response) {
      setSlot(selectedSlot)
      setEquip(response)
      setEq(null)
      setQty(1)
      setStep(3)
    }
  }

  
const confirm = async () => {
  const response = await run(() => E3.confirm({
    user_id: user.user_id,
    request_id: crypto.randomUUID(),

    sport: req.sport,
    participants: Number(req.participants),

    facility_id: fac.facility_id,
    booking_date: req.booking_date,

    slot_id: slot.slot_id,
    start_time: slot.start_time,
    end_time: slot.end_time,

    equipment_id: eq?.equipment_id ?? null,
    equipment_quantity: eq ? Number(qty) : 0,
  }))

  if (response) setResult(response)
}


  const reset = () => {
    setStep(0)
    setResult(null)
    setFacs(null)
    setFac(null)
    setSlots(null)
    setSlot(null)
    setEq(null)
    setErr('')
  }

  if (['pending', 'confirmed'].includes(String(result?.status || '').toLowerCase())) {
    return (
      <div className="mx-auto max-w-2xl py-8">
        <div className="overflow-hidden rounded-3xl border border-ink/8 bg-white text-center shadow-[0_20px_60px_-40px_rgba(16,32,46,.35)]">
          <div className="bg-gradient-to-br from-[#eef8f2] to-white px-6 py-10 sm:px-12">
            <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-turf"><CheckCircle2 size={34}/></span>
            <p className="mt-5 text-xs font-bold uppercase tracking-[0.18em] text-turf">All set</p>
            <h1 className="mt-2 font-display text-3xl font-extrabold text-ink">{String(result.status).toLowerCase() === 'confirmed' ? 'Your booking is confirmed' : 'Your request has been submitted'}</h1>
            <p className="mt-2 text-sm text-ink/60">{String(result.status).toLowerCase() === 'confirmed' ? 'Your Coach booking has been confirmed.' : 'Your request is waiting for Faculty approval. You can track its status in My Bookings.'}</p>
          </div>
          <div className="mx-5 mb-5 rounded-2xl bg-[#f7f9fc] p-5 text-left sm:mx-8 sm:p-6">
            <div className="flex items-start justify-between gap-3">
              <div><p className="text-xs font-semibold uppercase tracking-wide text-ink/45">Facility</p><p className="mt-1 font-bold text-ink">{fac.facility_name}</p></div>
              <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700">{String(result.status).toLowerCase() === 'confirmed' ? 'Confirmed' : 'Pending approval'}</span>
            </div>
            <div className="mt-5 grid gap-4 border-t border-ink/8 pt-4 sm:grid-cols-2">
              <p className="flex items-center gap-2 text-sm text-ink/70"><CalendarDays size={17} className="text-court"/>{req.booking_date}</p>
              <p className="flex items-center gap-2 text-sm text-ink/70"><Clock3 size={17} className="text-court"/>{slotLabel(slot)}</p>
              {eq && <p className="text-sm text-ink/70">{qty} × {eq.equipment_name}</p>}
              <p className="text-sm text-ink/50">Booking ID: {result.booking_id}</p>
            </div>
          </div>
          <button className="mb-7 inline-flex items-center gap-2 rounded-xl bg-court px-5 py-3 text-sm font-bold text-white transition hover:bg-ink" onClick={reset}>
            Make another booking <ArrowRight size={17}/>
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-5xl pb-8">
      <div className="mb-7">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-court">Campus facilities</p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">Book your next game</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-ink/55 sm:text-base">Choose a sport, find an available facility, and submit your booking.</p>
      </div>

      <div className="mb-6 overflow-hidden rounded-2xl border border-ink/8 bg-white px-4 py-5 sm:px-7">
        <ol className="grid grid-cols-5 gap-2" aria-label="Booking progress">
          {STEPS.map((title, index) => {
            const complete = index < step
            const active = index === step
            return (
              <li key={title} aria-current={active ? 'step' : undefined} className="min-w-0">
                <div className={`mb-2 h-1.5 rounded-full ${complete || active ? 'bg-court' : 'bg-ink/8'}`} />
                <div className="flex items-center gap-1.5 sm:gap-2">
                  <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-extrabold ${complete ? 'bg-court text-white' : active ? 'bg-court/10 text-court' : 'bg-ink/5 text-ink/35'}`}>
                    {complete ? <Check size={13}/> : index + 1}
                  </span>
                  <span className={`truncate text-[10px] font-bold sm:text-xs ${active ? 'text-ink' : 'text-ink/45'}`}>{title}</span>
                </div>
              </li>
            )
          })}
        </ol>
      </div>

      {err && (
        <p role="alert" className="mb-5 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          <AlertTriangle size={18} className="mt-0.5 shrink-0"/><span>{err}</span>
        </p>
      )}

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_300px]">
        <section className="min-h-[400px] rounded-2xl border border-ink/8 bg-white p-5 shadow-sm sm:p-7">
          {step === 0 && (
            <div className="space-y-6">
              <SectionHeading eyebrow="Step 1 · Your request" title="Tell us what you need" description="We’ll show you facilities that fit your sport and group size."/>
              <div className="grid gap-5 sm:grid-cols-2">
                <label className={labelClass}>Sport
                  <select className={fieldClass} value={req.sport} onChange={event => setReq({ ...req, sport: event.target.value })}>
                    <option value="">Choose a sport</option>
                    {SPORTS.map(sport => <option key={sport}>{sport}</option>)}
                  </select>
                </label>
                <label className={labelClass}>Players
                  <input type="number" min="1" className={fieldClass} value={req.participants} onChange={event => setReq({ ...req, participants: event.target.value })}/>
                </label>
                <label className={`${labelClass} sm:col-span-2`}>Preferred date
                  <input type="date" min={today} className={fieldClass} value={req.booking_date} onChange={event => setReq({ ...req, booking_date: event.target.value })}/>
                </label>
              </div>
              <div className="flex flex-col-reverse gap-3 border-t border-ink/8 pt-5 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-xs text-ink/45">You can review your selection before confirming.</p>
                <button className="inline-flex items-center justify-center gap-2 rounded-xl bg-court px-5 py-3 text-sm font-bold text-white transition hover:bg-ink disabled:cursor-not-allowed disabled:opacity-40" disabled={busy || !req.sport || !(req.participants > 0) || !req.booking_date} onClick={findFacilities}>
                  {busy ? 'Finding facilities…' : 'Find facilities'} <ArrowRight size={17}/>
                </button>
              </div>
            </div>
          )}

          {step === 1 && facs && (
            <div className="space-y-5">
              <SectionHeading eyebrow="Step 2 · Choose facility" title="Find the right place" description={`${req.sport} · ${req.participants} players · ${req.booking_date}`}/>
              {facs.facilities?.length ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  {facs.facilities.map(facility => (
                    <button key={facility.facility_id} type="button" onClick={() => pickFacility(facility)} disabled={busy} className={optionClass}>
                      <span className="mb-4 flex h-10 w-10 items-center justify-center rounded-xl bg-court/8 text-court"><MapPin size={19}/></span>
                      <span className="block font-bold text-ink">{facility.facility_name}</span>
                      <span className="mt-1 block text-sm text-ink/55">{facility.facility_type} · capacity {facility.capacity}</span>
                      <span className="mt-2 block text-xs font-semibold text-ink/40">{facility.location}</span>
                    </button>
                  ))}
                </div>
              ) : (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
                  <p className="font-bold text-amber-950">No facility matches your request.</p>
                  {!!facs.conflicts?.length && <ul className="mt-2 list-inside list-disc space-y-1 text-sm text-amber-900">{facs.conflicts.map((conflict, index) => <li key={index}>{typeof conflict === 'string' ? conflict : JSON.stringify(conflict)}</li>)}</ul>}
                </div>
              )}
              {!!facs.conflicts?.length && !!facs.facilities?.length && <p className="text-sm text-ink/55">{facs.conflicts.join(' · ')}</p>}
              <Alternatives items={facs.alternatives} onPick={pickFacility}/>
              <button type="button" className="inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-bold text-ink/60 transition hover:bg-ink/5" onClick={() => setStep(0)}><ArrowLeft size={16}/> Edit request</button>
            </div>
          )}

          {step === 2 && slots && (
            <div className="space-y-5">
              <SectionHeading eyebrow="Step 3 · Select a time" title="Choose an available slot" description={`${fac.facility_name} · ${req.booking_date}. Unavailable times are hidden.`}/>
              {slots.available_slots?.length ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  {slots.available_slots.map(availableSlot => (
                    <button key={availableSlot.slot_id} type="button" className={`${optionClass} flex items-center gap-3`} disabled={busy} onClick={() => pickSlot(availableSlot)}>
                      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-court/8 text-court"><Clock3 size={19}/></span>
                      <span className="text-left"><span className="block font-bold text-ink">{slotLabel(availableSlot)}</span><span className="mt-1 block text-xs font-semibold text-turf">Available</span></span>
                      <ArrowRight size={17} className="ml-auto text-ink/30"/>
                    </button>
                  ))}
                </div>
              ) : <p className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm font-semibold text-amber-950">No free slots at this facility on this date.</p>}
              <Alternatives items={slots.alternatives} onPick={pickFacility}/>
              <button type="button" className="inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-bold text-ink/60 transition hover:bg-ink/5" onClick={() => setStep(1)}><ArrowLeft size={16}/> Back to facilities</button>
            </div>
          )}

          {step === 3 && equip && (
            <div className="space-y-5">
              <SectionHeading eyebrow="Step 4 · Optional" title="Need any equipment?" description={`${slotLabel(slot)} · Add equipment for your session, or continue without it.`}/>
              <div className="space-y-3">
                {(equip.available_equipment || []).map(item => (
                  <button key={item.equipment_id} type="button" aria-pressed={eq?.equipment_id === item.equipment_id} onClick={() => { setEq(item); setQty(1) }} className={`flex w-full items-center gap-3 rounded-xl border p-4 text-left transition ${eq?.equipment_id === item.equipment_id ? 'border-court bg-court/[0.04] ring-2 ring-court/10' : 'border-ink/10 hover:border-court/40'}`}>
                    <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${eq?.equipment_id === item.equipment_id ? 'bg-court text-white' : 'bg-ink/5 text-ink/50'}`}>{eq?.equipment_id === item.equipment_id ? <Check size={19}/> : <ShieldCheck size={19}/>}</span>
                    <span className="flex-1"><span className="block font-bold text-ink">{item.equipment_name}</span><span className="mt-1 block text-xs text-ink/50">{item.stock_left} available</span></span>
                    <span className="text-sm font-bold text-court">{eq?.equipment_id === item.equipment_id ? 'Selected' : 'Add'}</span>
                  </button>
                ))}
                {!equip.available_equipment?.length && <p className="rounded-xl bg-[#f7f9fc] p-4 text-sm text-ink/60">No equipment is available for this slot. You can continue without it.</p>}
              </div>
              {eq && <label className={`${labelClass} max-w-xs`}>Quantity
                <input type="number" min="1" max={eq.stock_left} className={fieldClass} value={qty} onChange={event => setQty(Math.max(1, Math.min(eq.stock_left, Number(event.target.value) || 1)))}/>
              </label>}
              <div className="flex flex-col-reverse gap-3 border-t border-ink/8 pt-5 sm:flex-row sm:items-center sm:justify-between">
                <button type="button" className="inline-flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-bold text-ink/60 transition hover:bg-ink/5" onClick={() => setStep(2)}><ArrowLeft size={16}/> Back</button>
                <button type="button" className="inline-flex items-center justify-center gap-2 rounded-xl bg-court px-5 py-3 text-sm font-bold text-white transition hover:bg-ink" onClick={() => { setResult(null); setStep(4) }}>
                  {eq ? 'Review booking' : 'Continue without equipment'} <ArrowRight size={17}/>
                </button>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-5">
              <SectionHeading eyebrow="Step 5 · Final check" title="Review your booking" description="Make sure everything looks right before you confirm."/>
              <dl className="divide-y divide-ink/8 rounded-xl border border-ink/8 bg-[#fbfcfe] px-4">
                {[
                  ['Sport', `${req.sport} · ${req.participants} players`],
                  ['Facility', fac.facility_name],
                  ['Date', req.booking_date],
                  ['Time', slotLabel(slot)],
                  ['Equipment', eq ? `${qty} × ${eq.equipment_name}` : 'None'],
                ].map(([title, value]) => (
                  <div key={title} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between">
                    <dt className="text-sm text-ink/50">{title}</dt><dd className="text-sm font-bold text-ink">{value}</dd>
                  </div>
                ))}
              </dl>
              {result?.status === 'rejected' && (
                <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
                  <p><b>Booking could not be confirmed.</b> {result.reason}</p>
                  <Alternatives items={result.alternatives} onPick={() => pickFacility(fac)}/>
                  <p className="mt-3">Choose another time to check what is currently available.</p>
                  <button type="button" className="mt-3 rounded-lg bg-white px-3 py-2 font-bold text-red-800 ring-1 ring-red-200 hover:bg-red-100" onClick={() => pickFacility(fac)}>Choose another slot</button>
                </div>
              )}
              <div className="flex flex-col-reverse gap-3 border-t border-ink/8 pt-5 sm:flex-row sm:items-center sm:justify-between">
                <button type="button" className="inline-flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-bold text-ink/60 transition hover:bg-ink/5" onClick={() => setStep(3)}><ArrowLeft size={16}/> Back</button>
                <button type="button" className="inline-flex items-center justify-center gap-2 rounded-xl bg-court px-5 py-3 text-sm font-bold text-white transition hover:bg-ink disabled:cursor-not-allowed disabled:opacity-40" disabled={busy || result?.status === 'rejected'} onClick={confirm}>
                  {busy ? 'Submitting…' : 'Submit booking request'} <Check size={17}/>
                </button>
              </div>
            </div>
          )}
        </section>

        <aside className="rounded-2xl border border-ink/8 bg-white p-5 shadow-sm">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-court/8 text-court"><CalendarDays size={20}/></span>
            <div><p className="font-bold text-ink">Booking summary</p><p className="text-xs text-ink/45">Your session details</p></div>
          </div>
          <div className="mt-5 space-y-4 border-t border-ink/8 pt-4 text-sm">
            <div className="flex items-start gap-3"><span className="mt-0.5 text-court"><Check size={15}/></span><div><p className="text-xs text-ink/45">Sport & group</p><p className="mt-0.5 font-semibold text-ink">{req.sport || 'Not selected'}{req.sport ? ` · ${req.participants} players` : ''}</p></div></div>
            <div className="flex items-start gap-3"><span className="mt-0.5 text-court"><MapPin size={15}/></span><div><p className="text-xs text-ink/45">Facility</p><p className="mt-0.5 font-semibold text-ink">{fac?.facility_name || 'Not selected'}</p></div></div>
            <div className="flex items-start gap-3"><span className="mt-0.5 text-court"><CalendarDays size={15}/></span><div><p className="text-xs text-ink/45">Date & time</p><p className="mt-0.5 font-semibold text-ink">{req.booking_date || 'Not selected'}{slot ? ` · ${slotLabel(slot)}` : ''}</p></div></div>
            <div className="flex items-start gap-3"><span className="mt-0.5 text-court"><Users size={15}/></span><div><p className="text-xs text-ink/45">Equipment</p><p className="mt-0.5 font-semibold text-ink">{eq ? `${qty} × ${eq.equipment_name}` : 'Optional'}</p></div></div>
          </div>
          <div className="mt-5 rounded-xl bg-[#f5f8ff] p-3.5">
            <p className="text-xs font-bold text-court">Good to know</p>
            <p className="mt-1 text-xs leading-5 text-ink/55">Your slot is only reserved once your booking is confirmed.</p>
          </div>
        </aside>
      </div>
    </div>
  )
}

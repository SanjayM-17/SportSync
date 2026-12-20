
import { useEffect, useState } from 'react'
import {
  CalendarDays,
  Clock3,
  MapPin,
  Package,
  RefreshCw,
  User,
  XCircle,
} from 'lucide-react'

import { useAuth } from '../auth.jsx'
import { E4, errMsg } from '../api.js'
import { normalizeRole, ROLES } from '../roles.js'


// ==========================================
// TIME FORMATTING
// ==========================================

function formatSingleTime(value) {
  if (value === null || value === undefined || value === '') {
    return 'Time unavailable'
  }

  let hours
  let minutes

  const input = String(value).trim()

  // Numeric seconds since midnight: 54000 = 03:00 PM
  if (/^\d+$/.test(input)) {
    const seconds = Number(input)

    if (!Number.isFinite(seconds) || seconds < 0 || seconds >= 86400) {
      return input
    }

    hours = Math.floor(seconds / 3600)
    minutes = Math.floor((seconds % 3600) / 60)
  } else {
    // SQL TIME format: 15:00:00
    const match = input.match(
      /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/
    )

    if (!match) return input

    hours = Number(match[1])
    minutes = Number(match[2])

    if (hours > 23 || minutes > 59) {
      return input
    }
  }

  const period = hours >= 12 ? 'PM' : 'AM'
  const displayHours = hours % 12 || 12

  return `${String(displayHours).padStart(2, '0')}:${String(minutes).padStart(2, '0')} ${period}`
}


function formatBookingTime(booking) {
  // Prefer separate start_time and end_time fields.
  if (
    booking.start_time !== null &&
    booking.start_time !== undefined &&
    booking.end_time !== null &&
    booking.end_time !== undefined
  ) {
    return `${formatSingleTime(booking.start_time)} – ${formatSingleTime(booking.end_time)}`
  }

  const value = booking.time_slot

  if (value === null || value === undefined || value === '') {
    return 'Time unavailable'
  }

  const input = String(value).trim()

  // Numeric range: 54000-57600
  const numericRange = input.match(
    /^(\d+)\s*[-–]\s*(\d+)$/
  )

  if (numericRange) {
    return `${formatSingleTime(numericRange[1])} – ${formatSingleTime(numericRange[2])}`
  }

  // SQL TIME range: 15:00:00-16:00:00
  const sqlRange = input.match(
    /^(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–]\s*(\d{1,2}:\d{2}(?::\d{2})?)$/
  )

  if (sqlRange) {
    return `${formatSingleTime(sqlRange[1])} – ${formatSingleTime(sqlRange[2])}`
  }

  return formatSingleTime(input)
}


// ==========================================
// FUTURE BOOKING CHECK
// ==========================================

function isFutureBooking(booking) {
  const date = String(booking.booking_date || '').slice(0, 10)

  if (!date || !booking.start_time) return false

  let timeValue = String(booking.start_time).trim()

  // Convert seconds since midnight into HH:MM:SS.
  if (/^\d+$/.test(timeValue)) {
    const seconds = Number(timeValue)

    if (seconds < 0 || seconds >= 86400) return false

    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    const secs = seconds % 60

    timeValue = [
      String(hours).padStart(2, '0'),
      String(minutes).padStart(2, '0'),
      String(secs).padStart(2, '0'),
    ].join(':')
  }

  const startDateTime = new Date(`${date}T${timeValue.slice(0, 8)}`)

  if (Number.isNaN(startDateTime.getTime())) return false

  return startDateTime > new Date()
}


// ==========================================
// HISTORY PAGE
// ==========================================

export default function HistoryPage() {
  const { user } = useAuth()

  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState('')
  const [success, setSuccess] = useState('')
  const [cancellingId, setCancellingId] = useState(null)

  const role = normalizeRole(user?.user_role)

  const coord = [
    ROLES.administrator,
    ROLES.faculty,
  ].includes(role)


  // ========================================
  // LOAD BOOKING HISTORY
  // ========================================

  const loadHistory = async () => {
    try {
      setLoading(true)
      setErr('')

      const response = await E4.history()

      const bookings = Array.isArray(response)
        ? response
        : response?.bookings || []

      setRows(bookings)
    } catch (error) {
      setErr(errMsg(error))
    } finally {
      setLoading(false)
    }
  }


  // ========================================
  // EXPORT CSV
  // ========================================

  const exportCsv = () => {
    const columns = [
      'booking_id',
      'user_id',
      'full_name',
      'facility_name',
      'sport_type',
      'booking_date',
      'start_time',
      'end_time',
      'participants',
      'equipment_name',
      'equipment_quantity',
      'booking_status',
    ]

    const quote = (value) =>
      `"${String(value ?? '').replaceAll('"', '""')}"`

    const csv = [
      columns.join(','),
      ...rows.map((row) =>
        columns.map((key) => quote(row[key])).join(',')
      ),
    ].join('\r\n')

    const blob = new Blob(
      [csv],
      { type: 'text/csv;charset=utf-8;' }
    )

    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')

    link.href = url
    link.download = 'sportsync-booking-report.csv'
    link.click()

    URL.revokeObjectURL(url)
  }


  // ========================================
  // CANCEL BOOKING
  // ========================================

  const handleCancel = async (booking) => {
    const bookingId = booking.booking_id

    if (!isFutureBooking(booking)) {
      setErr('Only future bookings can be cancelled.')
      return
    }

    const confirmed = window.confirm(
      `Are you sure you want to cancel booking ${bookingId}?`
    )

    if (!confirmed) return

    try {
      setCancellingId(bookingId)
      setErr('')
      setSuccess('')

      const response = await E4.cancel(bookingId)

      if (!response?.success) {
        throw new Error(
          response?.message || 'Unable to cancel booking.'
        )
      }

      setSuccess(
        response.message || 'Booking cancelled successfully.'
      )

      await loadHistory()
    } catch (error) {
      setErr(errMsg(error))
    } finally {
      setCancellingId(null)
    }
  }


  // ========================================
  // INITIAL LOAD
  // ========================================

  useEffect(() => {
    loadHistory()
  }, [])


  // ========================================
  // UI
  // ========================================

  return (
    <div className="mx-auto max-w-7xl pb-8">

      {/* Page heading */}

      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">

        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-court">
            Booking records
          </p>

          <h1 className="mt-2 text-3xl font-extrabold text-ink">
            {coord ? 'All Bookings' : 'My Bookings'}
          </h1>

          <p className="mt-2 text-sm text-ink/55">
            {coord
              ? 'View campus sports booking records.'
              : 'View your sports facility booking history.'}
          </p>
        </div>

        <div className="flex gap-2">

          {coord && (
            <button
              type="button"
              onClick={exportCsv}
              disabled={!rows.length}
              className="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-sm font-bold text-ink disabled:opacity-50"
            >
              Export CSV
            </button>
          )}

          <button
            type="button"
            onClick={loadHistory}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl border border-ink/10 bg-white px-4 py-2.5 text-sm font-bold text-ink hover:bg-ink/5 disabled:opacity-50"
          >
            <RefreshCw
              size={16}
              className={loading ? 'animate-spin' : ''}
            />
            Refresh
          </button>

        </div>
      </div>


      {/* Error message */}

      {err && (
        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {err}
        </div>
      )}


      {/* Success message */}

      {success && (
        <div className="mb-5 rounded-xl border border-green-200 bg-green-50 p-4 text-sm font-semibold text-green-800">
          {success}
        </div>
      )}


      {/* Loading */}

      {loading && (
        <p className="rounded-xl bg-white p-6 text-center text-sm text-ink/55">
          Loading booking history...
        </p>
      )}


      {/* Empty history */}

      {!loading && !err && rows.length === 0 && (
        <div className="rounded-2xl border border-ink/10 bg-white p-10 text-center">

          <CalendarDays
            size={35}
            className="mx-auto text-court"
          />

          <h2 className="mt-4 text-lg font-bold text-ink">
            No bookings found
          </h2>

          <p className="mt-2 text-sm text-ink/55">
            Book your first sports facility slot to see it here.
          </p>

        </div>
      )}


      {/* Booking table */}

      {!loading && rows.length > 0 && (
        <>
          <p className="mb-4 text-sm font-semibold text-ink/60">
            Total bookings: {rows.length}
          </p>

          <div className="overflow-x-auto rounded-2xl border border-ink/10 bg-white">

            <table className="w-full min-w-[1050px] text-left text-sm">

              <thead className="bg-[#f7f9fc] text-ink/60">
                <tr>
                  <th className="p-4">Booking ID</th>

                  {coord && (
                    <th className="p-4">User ID</th>
                  )}

                  <th className="p-4">Facility</th>
                  <th className="p-4">Sport</th>
                  <th className="p-4">Date</th>
                  <th className="p-4">Time</th>
                  <th className="p-4">Equipment</th>
                  <th className="p-4">Status</th>
                  <th className="p-4">Action</th>
                </tr>
              </thead>


              <tbody>

                {rows.map((booking) => {

                  const status =
                    booking.booking_status ||
                    booking.status ||
                    'Unknown'

                  const isConfirmed =
                    String(status).toLowerCase() === 'confirmed'

                  const canCancel =
                    ['pending', 'confirmed'].includes(
                      String(status).toLowerCase()
                    ) &&
                    isFutureBooking(booking) &&
                    !coord

                  const isCancelling =
                    cancellingId === booking.booking_id

                  return (
                    <tr
                      key={booking.booking_id}
                      className="border-t border-ink/5 hover:bg-[#fafbfd]"
                    >

                      <td className="p-4 font-semibold text-ink">
                        {booking.booking_id}
                      </td>


                      {coord && (
                        <td className="p-4">
                          <span className="flex items-center gap-1">
                            <User size={14} />
                            {booking.user_id}
                          </span>
                        </td>
                      )}


                      <td className="p-4">
                        <span className="flex items-center gap-1">
                          <MapPin size={14} className="text-court" />
                          {booking.facility_name || booking.facility_id}
                        </span>
                      </td>


                      <td className="p-4">
                        {booking.sport_type || '—'}
                      </td>


                      <td className="p-4">
                        {String(booking.booking_date || '').slice(0, 10)}
                      </td>


                      {/* CORRECTED TIME DISPLAY */}

                      <td className="p-4 whitespace-nowrap">
                        <span className="flex items-center gap-1">
                          <Clock3 size={14} />
                          {formatBookingTime(booking)}
                        </span>
                      </td>


                      <td className="p-4">
                        <span className="flex items-center gap-1">
                          <Package size={14} />

                          {booking.equipment_quantity > 0
                            ? `${booking.equipment_quantity} × ${
                                booking.equipment_name ||
                                booking.equipment_id
                              }`
                            : 'None'}
                        </span>
                      </td>


                      <td className="p-4">
                        <span
                          className={`rounded-full px-3 py-1 text-xs font-bold ${
                            isConfirmed
                              ? 'bg-emerald-50 text-emerald-700'
                              : String(status).toLowerCase() === 'cancelled'
                                ? 'bg-red-50 text-red-700'
                                : 'bg-gray-100 text-gray-600'
                          }`}
                        >
                          {status}
                        </span>
                      </td>


                      <td className="p-4">
                        {canCancel ? (
                          <button
                            type="button"
                            onClick={() => handleCancel(booking)}
                            disabled={
                              isCancelling || cancellingId !== null
                            }
                            className="inline-flex items-center gap-2 rounded-lg bg-red-50 px-3 py-2 text-xs font-bold text-red-700 hover:bg-red-100 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            <XCircle size={15} />

                            {isCancelling
                              ? 'Cancelling...'
                              : 'Cancel'}
                          </button>
                        ) : (
                          <span className="text-xs text-ink/40">
                            No action
                          </span>
                        )}
                      </td>

                    </tr>
                  )
                })}

              </tbody>
            </table>

          </div>
        </>
      )}

    </div>
  )
}

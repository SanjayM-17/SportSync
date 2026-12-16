
import axios from 'axios'
import { normalizeRole, PUBLIC_ROLES, ROLES } from './roles.js'


// ==========================================
// CONFIGURATION
// ==========================================

const mockSetting = String(import.meta.env.VITE_USE_MOCK ?? 'false')
  .trim()
  .toLowerCase()

export const USE_MOCK = ['true', '1', 'yes', 'on'].includes(mockSetting)

const http = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000',
  withCredentials: true,
})


// ==========================================
// TIME FORMATTING
// ==========================================

export const formatTime = (value) => {
  if (value === null || value === undefined || value === '') {
    return 'Time unavailable'
  }

  let hours
  let minutes

  // Seconds from midnight, e.g. 32400 = 09:00 AM
  if (typeof value === 'number' || /^\d+$/.test(String(value).trim())) {
    const totalSeconds = Number(value)

    if (!Number.isFinite(totalSeconds) || totalSeconds < 0 || totalSeconds >= 86400) {
      return String(value)
    }

    const totalMinutes = Math.floor(totalSeconds / 60)
    hours = Math.floor(totalMinutes / 60)
    minutes = totalMinutes % 60
  } else {
    // SQL time format, e.g. 09:00:00
    const match = String(value).trim().match(/^(\d{1,2}):(\d{2})(?::\d{2})?$/)

    if (!match) return String(value)

    hours = Number(match[1])
    minutes = Number(match[2])

    if (hours > 23 || minutes > 59) return String(value)
  }

  const period = hours >= 12 ? 'PM' : 'AM'
  const displayHours = hours % 12 || 12

  return `${String(displayHours).padStart(2, '0')}:${String(minutes).padStart(2, '0')} ${period}`
}


export const formatTimeRange = (start, end) => {
  if (
    start === null || start === undefined ||
    end === null || end === undefined
  ) {
    return 'Time unavailable'
  }

  return `${formatTime(start)} – ${formatTime(end)}`
}


export const normalizeTimeSlot = (item) => {
  if (
    item?.start_time !== null && item?.start_time !== undefined &&
    item?.end_time !== null && item?.end_time !== undefined
  ) {
    return formatTimeRange(item.start_time, item.end_time)
  }

  const rawSlot = item?.time_slot

  if (rawSlot === null || rawSlot === undefined || rawSlot === '') {
    return 'Time unavailable'
  }

  // Numeric seconds range, e.g. 32400-36000
  const numericRange = String(rawSlot).trim().match(/^(\d+)\s*[-–]\s*(\d+)$/)

  if (numericRange) {
    return formatTimeRange(Number(numericRange[1]), Number(numericRange[2]))
  }

  // SQL time range, e.g. 09:00:00-10:00:00
  const sqlRange = String(rawSlot).trim().match(
    /^(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–]\s*(\d{1,2}:\d{2}(?::\d{2})?)$/
  )

  if (sqlRange) {
    return formatTimeRange(sqlRange[1], sqlRange[2])
  }

  return String(rawSlot)
}


// ==========================================
// JWT TOKEN MANAGEMENT
// ==========================================

let accessToken = null

export const setAccessToken = (token) => {
  accessToken = token
}

http.interceptors.request.use((config) => {
  config.headers = config.headers ?? {}

  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }

  return config
})


// ==========================================
// BACKEND API ENDPOINTS
// ==========================================

export const ENDPOINTS = {
  login: {
    method: 'post',
    path: '/auth/login'
  },

  register: {
    method: 'post',
    path: '/auth/register'
  },

  forgotPassword: {
    method: 'post',
    path: '/auth/forgot-password'
  },

  logout: {
    method: 'post',
    path: '/auth/logout'
  },

  session: {
    method: 'get',
    path: '/auth/me'
  },

  facilities: {
    method: 'post',
    path: '/facilities'
  },

  slots: {
    method: 'post',
    path: '/slots'
  },

  equipment: {
    method: 'post',
    path: '/equipment'
  },

  confirm: {
    method: 'post',
    path: '/bookings/confirm'
  },

  history: {
    method: 'get',
    path: '/bookings'
  },
}


// ==========================================
// AXIOS API CALL
// ==========================================

const call = async (key, data) => {
  const endpoint = ENDPOINTS[key]

  if (!endpoint) {
    throw new Error(`Unknown API endpoint: ${key}`)
  }

  const response = await http.request({
    url: endpoint.path,
    method: endpoint.method,
    [endpoint.method === 'get' ? 'params' : 'data']: data,
  })

  return response.data
}


// ==========================================
// ERROR MESSAGE HANDLING
// ==========================================

export const errMsg = (error) => {
  const detail =
    error?.response?.data?.detail ??
    error?.response?.data?.message

  if (typeof detail === 'string') {
    return detail
  }

  if (Array.isArray(detail)) {
    return detail
      .map((item) => item?.msg || JSON.stringify(item))
      .join('; ')
  }

  if (detail != null) {
    return JSON.stringify(detail)
  }

  return error?.message || 'Something went wrong'
}


// ==========================================
// MOCK DATA: DEMO MODE ONLY
// ==========================================

const FAC = [
  {
    facility_id: 1,
    facility_name: 'Badminton Court 1',
    facility_type: 'Court',
    sport_type: 'Badminton',
    capacity: 4,
    location: 'Indoor Hall',
    facility_status: 'Active',
  },
]


const SLOTS = [
  {
    slot_id: 1,
    time_slot: '07:00-08:00',
  },
]


const EQ = [
  {
    equipment_id: 1,
    equipment_name: 'Racket set',
    sport: 'Badminton',
    quantity_available: 10,
  },
]


const bookings = []

const wait = (value) =>
  new Promise((resolve) => setTimeout(() => resolve(value), 250))


const mockUsers = new Map()


// ==========================================
// MOCK API FUNCTIONS
// ==========================================

const MOCK = {

  login: ({ user_id, password, role }) => {
    const account = mockUsers.get(user_id.trim().toLowerCase())

    if (!account || account.password !== password) {
      throw new Error('Invalid user ID or password.')
    }

    const selectedRole = normalizeRole(role)
    const actualRole = normalizeRole(account.user.user_role)

    const roleAllowed =
      selectedRole === ROLES.student
        ? [ROLES.student, ROLES.team].includes(actualRole)
        : selectedRole === actualRole

    if (!roleAllowed) {
      throw new Error(
        'The selected role does not match this account.'
      )
    }

    return {
      user: account.user,
      access_token: null,
    }
  },


  register: (data) => {
    const role = normalizeRole(data.user_role)

    if (!PUBLIC_ROLES.includes(role)) {
      throw new Error(
        'Administrator accounts must be created by an existing administrator.'
      )
    }

    const userKey = data.user_id.trim().toLowerCase()
    const emailKey = data.email.trim().toLowerCase()

    if (
      [...mockUsers.values()].some(
        (account) =>
          account.user.user_id.toLowerCase() === userKey ||
          account.user.email.toLowerCase() === emailKey
      )
    ) {
      throw new Error(
        'An account already exists with this user ID or college email.'
      )
    }

    const user = {
      ...data,
      user_role: role,
    }

    delete user.password

    mockUsers.set(userKey, {
      user,
      password: data.password,
    })

    return {
      message: 'Registration successful.',
    }
  },


  forgotPassword: () => ({
    message:
      'If an account matches those details, password reset instructions will be sent.',
  }),


  logout: () => ({
    message: 'Logged out.',
  }),


  session: () => {
    throw new Error('Mock session restoration is not configured.')
  },


  facilities: ({ sport, participants }) => ({
    success: true,

    facilities: FAC.filter(
      (facility) =>
        facility.sport_type === sport &&
        facility.capacity >= participants
    ),
  }),


  slots: () => ({
    success: true,
    available_slots: SLOTS,
  }),


  equipment: () => ({
    success: true,

    available_equipment: EQ.map((item) => ({
      ...item,
      stock_left: item.quantity_available,
    })),
  }),


  confirm: () => ({
    status: 'rejected',
    reason: 'Mock confirmation is disabled in this simplified demo.',
  }),


  history: ({ user_id, role }) =>
    bookings.filter(
      (booking) =>
        normalizeRole(role) === ROLES.administrator ||
        booking.user_id === user_id
    ),


  cancel: (bookingId) => {
    const booking = bookings.find(
      (item) => item.booking_id === bookingId
    )

    if (!booking) {
      throw new Error('Booking not found.')
    }

    if (booking.status === 'Cancelled') {
      throw new Error('This booking is already cancelled.')
    }

    booking.status = 'Cancelled'
    booking.booking_status = 'Cancelled'

    return {
      success: true,
      message: 'Booking cancelled successfully.',
      booking_id: bookingId,
      booking_status: 'Cancelled',
    }
  },
}


// ==========================================
// COMMON API FUNCTION
// ==========================================

const go = (key) => async (data) => {
  if (USE_MOCK) {
    return wait(MOCK[key](data))
  }

  return call(key, data)
}


// ==========================================
// FRONTEND ENGINE CONNECTIONS
// ==========================================

export const E4 = {

  // Authentication
  login: go('login'),
  register: go('register'),
  forgotPassword: go('forgotPassword'),
  logout: go('logout'),
  session: go('session'),


  // BOOKING HISTORY
  history: async (data) => {
    const response = await go('history')(data)

    const rows = Array.isArray(response)
      ? response
      : response?.bookings

    if (!Array.isArray(rows)) {
      throw new Error(
        'The server returned an invalid booking history.'
      )
    }

    return rows.map((booking) => ({
      ...booking,

      status: booking.status ?? booking.booking_status,

      time_slot: normalizeTimeSlot(booking),
    }))
  },


  // CANCEL BOOKING
  cancel: async (bookingId) => {
    if (USE_MOCK) {
      return wait(MOCK.cancel(bookingId))
    }

    const response = await http.delete(
      `/bookings/${encodeURIComponent(bookingId)}`
    )

    return response.data
  },
}


// ==========================================
// E1: DSA ENGINE
// ==========================================

export const E1 = {

  facilities: async (data) => {
    const response = await go('facilities')(data)
    return response
  },


  slots: async (data) => {
    const response = await go('slots')(data)

    return {
      ...response,

      available_slots: (
        response.available_slots ??
        response.timeslots ??
        []
      ).map((item) => ({
        ...item,
        time_slot: normalizeTimeSlot(item),
      })),
    }
  },


  equipment: async (data) => {
    const response = await go('equipment')(data)

    return {
      ...response,

      available_equipment: (
        response.available_equipment ??
        response.equipment ??
        []
      ).map((item) => ({
        ...item,

        stock_left:
          item.stock_left ??
          item.available_quantity ??
          0,
      })),
    }
  },
}


// ==========================================
// E3: OS ENGINE
// ==========================================

export const E3 = {

  confirm: async (data) => {
    const response = await go('confirm')(data)

    if (response?.success === true) {
      return {
        ...response,
        status: response.booking_status?.toLowerCase() || 'pending',
      }
    }

    if (response?.success === false) {
      return {
        ...response,
        status: 'rejected',
        reason:
          response.message ||
          'Booking could not be confirmed.',
      }
    }

    return response
  },
}


// ==========================================
// ADMINISTRATOR + FACULTY WORKFLOWS
// ==========================================

export const adminApi = {
  overview: async () => (await http.get('/admin/overview')).data,
  conflicts: async () => (await http.get('/admin/conflicts')).data,
  utilization: async () => (await http.get('/admin/utilization')).data,
  sports: async () => (await http.get('/admin/sports')).data,

  createSport: async (payload) =>
    (await http.post('/admin/sports', payload)).data,

  updateSport: async (id, payload) =>
    (await http.put(`/admin/sports/${encodeURIComponent(id)}`, payload)).data,

  deactivateSport: async (id) =>
    (await http.put(`/admin/sports/${encodeURIComponent(id)}/deactivate`)).data,

  users: async () => (await http.get('/admin/users')).data,

  setUserStatus: async (id, account_status) =>
    (await http.patch(
      `/admin/users/${encodeURIComponent(id)}/status`,
      { account_status }
    )).data,

  pendingFaculty: async () =>
    (await http.get('/admin/faculty/pending')).data,

  reviewFaculty: async (id, payload) =>
    (await http.post(
      `/admin/faculty/${encodeURIComponent(id)}/review`,
      payload
    )).data,

  facilities: async () => (await http.get('/resources/facilities')).data,
  slots: async () => (await http.get('/resources/slots')).data,
  equipment: async () => (await http.get('/resources/equipment')).data,

  createFacility: async (payload) =>
    (await http.post('/resources/facilities', payload)).data,

  updateFacility: async (id, payload) =>
    (await http.put(`/resources/facilities/${encodeURIComponent(id)}`, payload)).data,

  deactivateFacility: async (id) =>
    (await http.delete(`/resources/facilities/${encodeURIComponent(id)}`)).data,

  createSlot: async (payload) =>
    (await http.post('/resources/slots', payload)).data,

  updateSlot: async (id, payload) =>
    (await http.put(`/resources/slots/${encodeURIComponent(id)}`, payload)).data,

  deleteSlot: async (id) =>
    (await http.delete(`/resources/slots/${encodeURIComponent(id)}`)).data,

  createEquipment: async (payload) =>
    (await http.post('/resources/equipment', payload)).data,

  updateEquipment: async (id, payload) =>
    (await http.put(`/resources/equipment/${encodeURIComponent(id)}`, payload)).data,

  deactivateEquipment: async (id) =>
    (await http.delete(`/resources/equipment/${encodeURIComponent(id)}`)).data,
}


export const facultyApi = {
  pendingBookings: async () =>
    (await http.get('/bookings/pending')).data,

  reviewBooking: async (id, payload) =>
    (await http.post(
      `/bookings/${encodeURIComponent(id)}/review`,
      payload
    )).data,
}

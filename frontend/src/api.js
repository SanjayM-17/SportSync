
import axios from 'axios'
import { normalizeRole, PUBLIC_ROLES, ROLES } from './roles.js'


// ==========================================
// CONFIGURATION
// ==========================================

// Real backend is the default.
// Set VITE_USE_MOCK=true to use demo data.

const mockSetting = String(import.meta.env.VITE_USE_MOCK ?? 'false')
  .trim()
  .toLowerCase()

export const USE_MOCK = ['true', '1', 'yes', 'on'].includes(mockSetting)


const http = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000',
  withCredentials: true,
})


// ==========================================
// JWT TOKEN MANAGEMENT
// ==========================================

let accessToken = null

export const setAccessToken = (token) => {
  accessToken = token
}


// Automatically attach JWT token to backend requests.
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

  // ----------------------------------------
  // MOCK LOGIN
  // ----------------------------------------

  login: ({ user_id, password, role }) => {

    const account = mockUsers.get(user_id.trim().toLowerCase())

    if (!account || account.password !== password) {
      throw new Error('Invalid user ID or password.')
    }

    const selectedRole = normalizeRole(role)
    const actualRole = normalizeRole(account.user.user_role)

    const roleAllowed = selectedRole === actualRole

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


  // ----------------------------------------
  // MOCK REGISTRATION
  // ----------------------------------------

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


  // ----------------------------------------
  // MOCK FORGOT PASSWORD
  // ----------------------------------------

  forgotPassword: () => ({
    message:
      'If an account matches those details, password reset instructions will be sent.',
  }),


  // ----------------------------------------
  // MOCK LOGOUT
  // ----------------------------------------

  logout: () => ({
    message: 'Logged out.',
  }),


  // ----------------------------------------
  // MOCK SESSION
  // ----------------------------------------

  session: () => {
    throw new Error('Mock session restoration is not configured.')
  },


  // ----------------------------------------
  // MOCK FACILITIES
  // ----------------------------------------

  facilities: ({ sport, participants }) => ({
    success: true,

    facilities: FAC.filter(
      (facility) =>
        facility.sport_type === sport &&
        facility.capacity >= participants
    ),
  }),


  // ----------------------------------------
  // MOCK SLOTS
  // ----------------------------------------

  slots: () => ({
    success: true,
    available_slots: SLOTS,
  }),


  // ----------------------------------------
  // MOCK EQUIPMENT
  // ----------------------------------------

  equipment: () => ({
    success: true,

    available_equipment: EQ.map((item) => ({
      ...item,
      stock_left: item.quantity_available,
    })),
  }),


  // ----------------------------------------
  // MOCK BOOKING CONFIRMATION
  // ----------------------------------------

  confirm: () => ({
    status: 'rejected',
    reason: 'Mock confirmation is disabled in this simplified demo.',
  }),


  // ----------------------------------------
  // MOCK BOOKING HISTORY
  // ----------------------------------------

  history: ({ user_id, role }) =>
    bookings.filter(
      (booking) =>
        normalizeRole(role) === ROLES.administrator ||
        booking.user_id === user_id
    ),


  // ----------------------------------------
  // MOCK BOOKING CANCELLATION
  // ----------------------------------------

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


  // ----------------------------------------
  // BOOKING HISTORY
  // ----------------------------------------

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

      time_slot:
        booking.time_slot ??
        (
          booking.start_time && booking.end_time
            ? `${booking.start_time}-${booking.end_time}`
            : undefined
        ),
    }))
  },


  // ----------------------------------------
  // CANCEL BOOKING
  // ----------------------------------------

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

      available_slots:
        response.available_slots ??
        response.timeslots ??
        [],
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

// ==========================================
// RESOURCE MANAGEMENT — FACULTY + ADMIN
// ==========================================

const resourceRequest = async (method, path, data) => {
  const response = await http.request({
    method,
    url: path,
    ...(data !== undefined ? { data } : {}),
  })

  return response.data
}

export const resourceApi = {
  // SPORTS
  getSports: () =>
    resourceRequest('get', '/resources/sports'),

  addSport: (data) =>
    resourceRequest('post', '/resources/sports', data),

  updateSport: (id, data) =>
    resourceRequest(
      'put',
      `/resources/sports/${encodeURIComponent(id)}`,
      data
    ),

  deleteSport: (id) =>
    resourceRequest(
      'delete',
      `/resources/sports/${encodeURIComponent(id)}`
    ),

  // FACILITIES
  getFacilities: () =>
    resourceRequest('get', '/resources/facilities'),

  addFacility: (data) =>
    resourceRequest('post', '/resources/facilities', data),

  updateFacility: (id, data) =>
    resourceRequest(
      'put',
      `/resources/facilities/${encodeURIComponent(id)}`,
      data
    ),

  deleteFacility: (id) =>
    resourceRequest(
      'delete',
      `/resources/facilities/${encodeURIComponent(id)}`
    ),

  // EQUIPMENT
  getEquipment: () =>
    resourceRequest('get', '/resources/equipment'),

  addEquipment: (data) =>
    resourceRequest('post', '/resources/equipment', data),

  updateEquipment: (id, data) =>
    resourceRequest(
      'put',
      `/resources/equipment/${encodeURIComponent(id)}`,
      data
    ),

  deleteEquipment: (id) =>
    resourceRequest(
      'delete',
      `/resources/equipment/${encodeURIComponent(id)}`
    ),

  // TIMESLOTS
  getSlots: (params = {}) =>
    resourceRequest(
      'get',
      `/resources/slots${params.facility_id || params.booking_date
        ? `?${new URLSearchParams(params)}`
        : ''}`
    ),

  addSlot: (data) =>
    resourceRequest('post', '/resources/slots', data),

  updateSlot: (id, data) =>
    resourceRequest(
      'put',
      `/resources/slots/${encodeURIComponent(id)}`,
      data
    ),

  deleteSlot: (id) =>
    resourceRequest(
      'delete',
      `/resources/slots/${encodeURIComponent(id)}`
    ),
}

// ==========================================
// ADMINISTRATOR WORKFLOWS
// ==========================================

export const adminApi = {
  pendingFaculty: async () =>
    (await http.get('/admin/faculty/pending')).data,

  reviewFaculty: async (id, payload) =>
    (await http.post(
      `/admin/faculty/${encodeURIComponent(id)}/review`,
      payload
    )).data,
}

// ==========================================
// FACULTY WORKFLOWS
// ==========================================

export const facultyApi = {
  pendingBookings: async () =>
    (await http.get('/bookings/pending')).data,

  reviewBooking: async (id, payload) =>
    (await http.post(
      `/bookings/${encodeURIComponent(id)}/review`,
      payload
    )).data,
}
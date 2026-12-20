export const ROLES = {
  student: 'Student',
  coach: 'Coach',
  faculty: 'Faculty',
  administrator: 'Administrator',
}

export const PUBLIC_ROLES = [ROLES.student, ROLES.coach, ROLES.faculty]
export const LOGIN_ROLES = [...PUBLIC_ROLES, ROLES.administrator]

export function normalizeRole(role) {
  const value = String(role || '').trim().toLowerCase().replace(/[_-]+/g, ' ')
  if (value === 'student') return ROLES.student
  if (value === 'coach') return ROLES.coach
  if (value === 'faculty') return ROLES.faculty
  if (['administrator', 'admin'].includes(value)) return ROLES.administrator
  return ''
}

export function dashboardPathForRole(role) {
  const normalized = normalizeRole(role)
  if (normalized === ROLES.administrator) return '/admin'
  if (normalized === ROLES.faculty) return '/faculty'
  return '/home'
}

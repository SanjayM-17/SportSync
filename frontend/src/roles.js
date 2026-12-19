export const ROLES = {
  student: 'Student',
  coach: 'Coach',
  faculty: 'Faculty',
  administrator: 'Administrator',
}

export const PUBLIC_ROLES = [ROLES.student, ROLES.coach, ROLES.faculty]
export const LOGIN_ROLES = [...PUBLIC_ROLES, ROLES.administrator]

export function normalizeRole(role) {
  const normalized = String(role || '').trim().toLowerCase().replace(/[_-]+/g, ' ').replace(/\s+/g, ' ')
  // Legacy Team/club rows are treated as Student accounts; club_name remains profile data.
  if (normalized === 'student' || ['team', 'club', 'sports club / team', 'sports club/team'].includes(normalized)) return ROLES.student
  if (['coach', 'coach / pe staff', 'coach/pe staff', 'pe staff'].includes(normalized)) return ROLES.coach
  if (normalized === 'faculty') return ROLES.faculty
  if (['sports / resource administrator', 'sports/resource administrator', 'administrator', 'admin', 'sports coordinator'].includes(normalized)) return ROLES.administrator
  return ''
}

export function dashboardPathForRole(role) {
  const normalized = normalizeRole(role)
  if (normalized === ROLES.administrator) return '/admin'
  if (normalized === ROLES.faculty) return '/faculty'
  if (normalized === ROLES.coach) return '/coach'
  return '/home'
}

export const ROLES = {
  student: 'Student',
  team: 'Sports Club / Team',
  coach: 'Coach / PE Staff',
  administrator: 'Sports / Resource Administrator',
}

export const PUBLIC_ROLES = [ROLES.student, ROLES.team, ROLES.coach]
export const LOGIN_ROLES = [...PUBLIC_ROLES, ROLES.administrator]

export function normalizeRole(role) {
  const normalized = String(role || '').trim().toLowerCase().replace(/[_-]+/g, ' ')
  if (normalized === 'student') return ROLES.student
  if (['sports club / team', 'sports club/team', 'team', 'club'].includes(normalized)) return ROLES.team
  if (['coach / pe staff', 'coach/pe staff', 'coach', 'faculty', 'pe staff'].includes(normalized)) return ROLES.coach
  if (['sports / resource administrator', 'sports/resource administrator', 'administrator', 'admin', 'sports coordinator'].includes(normalized)) return ROLES.administrator
  return ''
}

export function dashboardPathForRole(role) {
  return normalizeRole(role) === ROLES.administrator ? '/admin' : '/home'
}

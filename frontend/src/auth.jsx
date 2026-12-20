
import { createContext, useContext, useEffect, useState } from 'react'
import { E4, errMsg, setAccessToken, USE_MOCK } from './api.js'
import { normalizeRole } from './roles.js'

const STORAGE_KEY = 'sportsync.auth'

const Ctx = createContext(null)

export const useAuth = () => useContext(Ctx)


// ==========================================
// READ SAVED AUTHENTICATION
// ==========================================

function readAuth() {
  for (const storage of [localStorage, sessionStorage]) {
    try {
      const saved = storage.getItem(STORAGE_KEY)

      if (saved) {
        const parsed = JSON.parse(saved)

        if (parsed?.token && parsed?.user) {
          return parsed
        }

        storage.removeItem(STORAGE_KEY)
      }
    } catch {
      storage.removeItem(STORAGE_KEY)
    }
  }

  return null
}


// ==========================================
// AUTH PROVIDER
// ==========================================

export function AuthProvider({ children }) {

  const [auth, setAuth] = useState(() => {
    const saved = readAuth()
    setAccessToken(saved?.token || null)
    return saved
  })

  const [authNotice, setAuthNotice] = useState('')
  const [ready, setReady] = useState(false)

  const user = auth?.user || null


  // ==========================================
  // RESTORE SESSION
  // ==========================================

  useEffect(() => {

    if (USE_MOCK) {
      setReady(true)
      return
    }

    const saved = readAuth()

    if (!saved?.token) {
      setAuth(null)
      setAccessToken(null)
      setReady(true)
      return
    }

    let active = true

    E4.session()
      .then((response) => {

        const sessionUser = response?.user || response

        const role = normalizeRole(
          sessionUser?.user_role || sessionUser?.role
        )

        if (!sessionUser?.user_id || !role) {
          throw new Error('The server returned an invalid session.')
        }

        const nextAuth = {
          user: {
            ...sessionUser,
            user_role: role
          },
          token: saved.token
        }

        const storage = localStorage.getItem(STORAGE_KEY)
          ? localStorage
          : sessionStorage

        storage.setItem(
          STORAGE_KEY,
          JSON.stringify(nextAuth)
        )

        setAccessToken(nextAuth.token)

        if (active) {
          setAuth(nextAuth)
          setAuthNotice('')
        }

      })
      .catch((error) => {

        localStorage.removeItem(STORAGE_KEY)
        sessionStorage.removeItem(STORAGE_KEY)

        setAccessToken(null)

        if (active) {
          setAuth(null)

          if (
            error?.response?.status !== 401 &&
            error?.response?.status !== 403
          ) {
            setAuthNotice(
              `Could not verify your session: ${errMsg(error)}`
            )
          }
        }

      })
      .finally(() => {

        if (active) {
          setReady(true)
        }

      })

    return () => {
      active = false
    }

  }, [])


  // ==========================================
  // LOGIN
  // ==========================================

  const login = (nextUser, token, rememberMe = false) => {

    if (!nextUser || (!token && !USE_MOCK)) {
       throw new Error('User information and authentication token are required.')
    }

    const role = normalizeRole(
      nextUser.user_role || nextUser.role
    )

    if (!role) {
      throw new Error('Invalid user role received from server.')
    }

    const nextAuth = {
      user: {
        ...nextUser,
        user_role: role
      },
      token
    }

    const storage = rememberMe
      ? localStorage
      : sessionStorage

    localStorage.removeItem(STORAGE_KEY)
    sessionStorage.removeItem(STORAGE_KEY)

    storage.setItem(
      STORAGE_KEY,
      JSON.stringify(nextAuth)
    )

    setAccessToken(token)
    setAuth(nextAuth)
    setAuthNotice('')
    setReady(true)
  }


  // ==========================================
  // LOGOUT
  // ==========================================

  const logout = async () => {

    let logoutError = ''

    try {
      await E4.logout()
    } catch (error) {
      logoutError = errMsg(error)
    }

    localStorage.removeItem(STORAGE_KEY)
    sessionStorage.removeItem(STORAGE_KEY)

    setAccessToken(null)
    setAuth(null)

    setAuthNotice(
      logoutError
        ? `Signed out locally, but the server sign-out request failed: ${logoutError}`
        : ''
    )

    setReady(true)
  }


  // ==========================================
  // CONTEXT PROVIDER
  // ==========================================

  return (
    <Ctx.Provider
      value={{
        user,
        login,
        logout,
        authNotice,
        ready
      }}
    >
      {children}
    </Ctx.Provider>
  )
}

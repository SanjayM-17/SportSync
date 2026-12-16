
import { useState } from 'react'
import { Navigate, useNavigate, Link } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Eye,
  EyeOff,
  LockKeyhole,
  ShieldCheck,
  UserRound,
} from 'lucide-react'

import { useAuth } from '../auth.jsx'
import { E4, errMsg, USE_MOCK } from '../api.js'
import {
  dashboardPathForRole,
  LOGIN_ROLES,
  normalizeRole,
  PUBLIC_ROLES,
  ROLES,
} from '../roles.js'


// ==========================================
// ACADEMIC YEAR AND SEMESTER CONFIGURATION
// ==========================================

const YEAR_OPTIONS = [
  { label: '1st Year', value: 1 },
  { label: '2nd Year', value: 2 },
  { label: '3rd Year', value: 3 },
  { label: '4th Year', value: 4 },
]

const SEMESTERS_BY_YEAR = {
  1: [1, 2],
  2: [3, 4],
  3: [5, 6],
  4: [7, 8],
}


// ==========================================
// LOGIN ROLE TABS
// ==========================================

const LOGIN_TABS = [
  { label: 'Student', value: ROLES.student },
  { label: 'Faculty', value: ROLES.coach },
  { label: 'Administrator', value: ROLES.administrator },
]


// ==========================================
// INITIAL REGISTRATION DATA
// ==========================================

const initialRegistration = {
  full_name: '',
  email: '',
  mobile_number: '',
  user_id: '',
  password: '',
  confirm_password: '',

  college_name: '',
  department: '',

  academic_year: '',
  year: '',
  semester: '',

  user_role: ROLES.student,

  club_name: '',
  sport_type: '',

  staff_id: '',
  designation: '',
}


const SPORTS = [
  'Badminton',
  'Basketball',
  'Cricket',
  'Football',
  'Tennis',
  'Volleyball',
  'Other',
]


// ==========================================
// STYLING
// ==========================================

const inputClass =
  'h-12 w-full rounded-xl border border-ink/15 bg-white px-4 text-sm text-ink outline-none transition placeholder:text-ink/35 focus:border-court focus:ring-4 focus:ring-court/10 disabled:opacity-60'

const labelClass =
  'mb-1.5 block text-sm font-semibold text-ink'


// ==========================================
// INPUT FIELD
// ==========================================

function Field({
  label,
  id,
  type = 'text',
  value,
  onChange,
  placeholder,
  autoComplete,
  required = true,
  ...props
}) {
  return (
    <div>
      <label htmlFor={id} className={labelClass}>
        {label}
      </label>

      <input
        id={id}
        name={id}
        type={type}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        autoComplete={autoComplete}
        required={required}
        className={inputClass}
        {...props}
      />
    </div>
  )
}


// ==========================================
// PASSWORD FIELD
// ==========================================

function PasswordField({
  label,
  id,
  value,
  onChange,
  autoComplete,
  visible,
  onToggle,
  minLength,
}) {
  return (
    <div>
      <label htmlFor={id} className={labelClass}>
        {label}
      </label>

      <div className="relative">
        <input
          id={id}
          name={id}
          type={visible ? 'text' : 'password'}
          value={value}
          onChange={onChange}
          autoComplete={autoComplete}
          required
          minLength={minLength}
          className={`${inputClass} pr-12`}
        />

        <button
          type="button"
          onClick={onToggle}
          aria-label={visible ? 'Hide password' : 'Show password'}
          className="absolute inset-y-0 right-0 flex w-12 items-center justify-center text-ink/45 hover:text-ink"
        >
          {visible ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
    </div>
  )
}


// ==========================================
// ERROR MESSAGE
// ==========================================

function ErrorMessage({ children }) {
  if (!children) return null

  return (
    <p
      role="alert"
      className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
    >
      {children}
    </p>
  )
}


// ==========================================
// MAIN LOGIN COMPONENT
// ==========================================

export default function Login() {

  const nav = useNavigate()

  const {
    user,
    login,
    authNotice,
    ready,
  } = useAuth()


  const [mode, setMode] = useState('login')
  const [forgot, setForgot] = useState(false)

  const [userId, setUserId] = useState('')
  const [password, setPassword] = useState('')

  const [role, setRole] = useState(ROLES.student)

  const [remember, setRemember] = useState(false)

  const [registration, setRegistration] =
    useState(initialRegistration)

  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState(false)

  const [showLoginPassword, setShowLoginPassword] =
    useState(false)

  const [showRegistrationPassword, setShowRegistrationPassword] =
    useState(false)

  const [showConfirmPassword, setShowConfirmPassword] =
    useState(false)


  // ==========================================
  // COMMON HELPERS
  // ==========================================

  const resetMessages = () => {
    setError('')
    setSuccess('')
  }


  const updateRegistration = (key) => (event) => {

    setRegistration((current) => ({
      ...current,
      [key]: event.target.value,
    }))

    resetMessages()
  }


  const switchMode = (nextMode) => {

    setMode(nextMode)
    setForgot(false)
    resetMessages()
  }


  // ==========================================
  // LOGIN USER
  // ==========================================

  const submitLogin = async (event) => {

    event.preventDefault()

    resetMessages()
    setBusy(true)

    try {

      const response = await E4.login({
        user_id: userId.trim(),
        password,
        role,
        remember_me: remember,
      })


      const resultUser = response?.user || response


      const actualRole = normalizeRole(
        resultUser?.user_role ||
        resultUser?.role ||
        response?.role
      )


      if (!actualRole) {
        throw new Error(
          'The server returned an invalid account role.'
        )
      }


      // Student tab accepts Student and Team accounts.

      const validRole =
        actualRole === role ||
        (
          role === ROLES.student &&
          actualRole === ROLES.team
        )


      if (!validRole) {
        throw new Error(
          'The selected login category does not match your registered role.'
        )
      }


      const authenticatedUser = {
        ...resultUser,
        user_role: actualRole,
      }


      if (!authenticatedUser.user_id) {
        authenticatedUser.user_id = userId.trim()
      }


      // Save user and JWT token in AuthContext.

      login(
        authenticatedUser,
        response?.access_token || response?.token,
        remember
      )


      nav(
        dashboardPathForRole(actualRole),
        { replace: true }
      )

    } catch (requestError) {

      setError(errMsg(requestError))

    } finally {

      setBusy(false)

    }
  }


  // ==========================================
  // REGISTER USER
  // ==========================================

  const submitRegistration = async (event) => {

    event.preventDefault()

    resetMessages()


    const isStudent = registration.user_role === ROLES.student

    const requiredFields = [
      'full_name',
      'email',
      'mobile_number',
      'user_id',
      'college_name',
      'department',
    ]

    if (isStudent) {
      requiredFields.push(
        'academic_year',
        'year',
        'semester'
      )
    }


    if (
      requiredFields.some(
        (field) => !String(registration[field]).trim()
      )
    ) {
      setError(
        'Complete all required personal and college details.'
      )
      return
    }


    // Validate mobile number.

    const mobileDigits =
      registration.mobile_number.replace(/\D/g, '')

    if (
      mobileDigits.length < 8 ||
      mobileDigits.length > 15
    ) {
      setError(
        'Enter a valid mobile number with 8 to 15 digits.'
      )
      return
    }


    // Validate registration role.

    if (!PUBLIC_ROLES.includes(registration.user_role)) {
      setError(
        'Administrator accounts must be created or authorized by an existing administrator.'
      )
      return
    }


    // Validate academic year and semester only for Students.

    const selectedYear = isStudent
      ? Number(registration.year)
      : null

    const selectedSemester = isStudent
      ? Number(registration.semester)
      : null

    if (isStudent) {
      const validSemesters =
        SEMESTERS_BY_YEAR[selectedYear] || []

      if (!validSemesters.includes(selectedSemester)) {
        setError(
          'Please select a valid semester for your academic year.'
        )
        return
      }
    }


    // Validate password.

    if (registration.password.length < 8) {
      setError(
        'Use a password with at least 8 characters.'
      )
      return
    }


    if (
      registration.password !==
      registration.confirm_password
    ) {
      setError('The passwords do not match.')
      return
    }


    // Validate Team details.

    if (
      registration.user_role === ROLES.team &&
      (
        !registration.club_name.trim() ||
        !registration.sport_type
      )
    ) {
      setError(
        'Enter your club or team name and sport.'
      )
      return
    }


    // Validate Faculty details.

    if (
      registration.user_role === ROLES.coach &&
      (
        !registration.staff_id.trim() ||
        !registration.designation.trim()
      )
    ) {
      setError(
        'Enter your staff ID and designation.'
      )
      return
    }


    setBusy(true)

    try {

      // Send academic details only for Student accounts.

      const payload = {
        ...registration,
        academic_year: isStudent
          ? registration.academic_year
          : null,
        year: selectedYear,
        semester: selectedSemester,
      }


      delete payload.confirm_password


      await E4.register(payload)


      setUserId(registration.user_id.trim())


      // Team users use the Student login tab.

      setRole(
        registration.user_role === ROLES.team
          ? ROLES.student
          : registration.user_role
      )


      setPassword('')
      setRegistration(initialRegistration)

      setMode('login')


      setSuccess(
        'Your account has been created. Sign in with your user ID and password.'
      )

    } catch (requestError) {

      setError(errMsg(requestError))

    } finally {

      setBusy(false)

    }
  }


  // ==========================================
  // FORGOT PASSWORD
  // ==========================================

  const submitForgotPassword = async (event) => {

    event.preventDefault()

    resetMessages()
    setBusy(true)

    try {

      const response = await E4.forgotPassword({
        user_id: userId.trim(),
        role,
      })


      setSuccess(
        response?.message ||
        'If an account matches those details, password reset instructions will be sent.'
      )

      setForgot(false)

    } catch (requestError) {

      setError(errMsg(requestError))

    } finally {

      setBusy(false)

    }
  }


  // ==========================================
  // SESSION LOADING
  // ==========================================

  if (!ready) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#f3f8ff] text-sm font-semibold text-ink/60">
        Checking your SportSync session…
      </main>
    )
  }


  // ==========================================
  // EXISTING SESSION
  // ==========================================

  if (user) {
    return (
      <Navigate
        to={dashboardPathForRole(user.user_role)}
        replace
      />
    )
  }


  // ==========================================
  // MAIN UI
  // ==========================================

  return (
    <main className="relative min-h-screen overflow-hidden bg-gradient-to-br from-[#eef5ff] via-[#f8fbff] to-white px-4 py-6 sm:px-8 sm:py-10">

      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-32 -top-32 h-96 w-96 rounded-full border-[48px] border-blue-100/70"
      />

      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-40 -left-32 h-[28rem] w-[28rem] rounded-full border-[60px] border-sky-100/60"
      />


      {/* HEADER */}

      <header className="relative z-10 mx-auto flex w-full max-w-6xl items-center justify-between">

        <Link
          to="/login"
          className="flex items-center gap-3 text-ink no-underline"
        >

          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-court text-white shadow-lg shadow-court/20">
            <CalendarDays size={23} strokeWidth={2.5} />
          </span>

          <span className="font-display text-2xl font-extrabold tracking-tight">
            Sport<span className="text-court">Sync</span>
          </span>

        </Link>


        <div className="hidden items-center gap-2 rounded-full border border-blue-100 bg-white/70 px-4 py-2 text-xs font-medium text-ink/55 sm:flex">
          <ShieldCheck size={15} className="text-turf" />
          Campus sports, in sync
        </div>

      </header>


      {/* LOGIN CARD */}

      <section className="relative z-10 mx-auto flex max-w-6xl items-center justify-center py-8 sm:py-12">

        <div className="grid w-full max-w-5xl overflow-hidden rounded-[28px] border border-white/80 bg-white shadow-[0_28px_90px_-35px_rgba(16,54,112,0.28)] lg:grid-cols-[0.88fr_1.12fr]">


          {/* LEFT SIDE */}

          <aside className="relative hidden min-h-[680px] overflow-hidden bg-gradient-to-br from-[#123c99] via-court to-[#54a8ee] p-10 text-white lg:flex lg:flex-col lg:justify-between">

            <div
              aria-hidden="true"
              className="absolute -right-16 top-20 h-64 w-64 rounded-full border-[35px] border-white/10"
            />

            <div
              aria-hidden="true"
              className="absolute -bottom-24 -left-16 h-72 w-72 rounded-full bg-white/10"
            />

            <div
              aria-hidden="true"
              className="absolute right-16 top-1/2 h-16 w-16 rotate-12 rounded-2xl border-2 border-whistle/70"
            />


            <div className="relative z-10">

              <p className="text-xs font-bold uppercase tracking-[0.24em] text-blue-100">
                One campus. Every game.
              </p>

              <h1 className="mt-5 font-display text-5xl font-extrabold leading-[1.05]">
                Make room
                <br />
                for your
                <br />
                <span className="text-[#ffe17b]">
                  next game.
                </span>
              </h1>

              <p className="mt-6 max-w-xs text-base leading-7 text-white/80">
                Find the right court, equipment, and time — all in one place.
              </p>

            </div>


            <div className="relative z-10 grid grid-cols-2 gap-3">

              <div className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-sm">

                <CalendarDays size={20} className="mb-3 text-[#ffe17b]" />

                <p className="font-bold">
                  Smarter scheduling
                </p>

                <p className="mt-1 text-xs text-white/70">
                  See available slots
                </p>

              </div>


              <div className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-sm">

                <UserRound size={20} className="mb-3 text-[#ffe17b]" />

                <p className="font-bold">
                  For every team
                </p>

                <p className="mt-1 text-xs text-white/70">
                  Students to staff
                </p>

              </div>

            </div>

          </aside>


          {/* RIGHT SIDE */}

          <section className="p-5 sm:p-9 lg:px-12 lg:py-10">

            <div className="mb-7 lg:hidden">

              <p className="text-sm font-semibold text-court">
                Your campus sports hub
              </p>

              <h1 className="mt-2 font-display text-3xl font-extrabold text-ink">
                Make room for your next game.
              </h1>

            </div>


            {/* LOGIN / SIGNUP TABS */}

            {!forgot && (

              <div
                className="mb-7 grid grid-cols-2 rounded-xl bg-[#f1f5fb] p-1.5"
                role="tablist"
                aria-label="Account access"
              >

                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === 'login'}
                  onClick={() => switchMode('login')}
                  className={`rounded-lg py-2.5 text-sm font-bold transition ${
                    mode === 'login'
                      ? 'bg-white text-court shadow-sm'
                      : 'text-ink/50 hover:text-ink'
                  }`}
                >
                  Log in
                </button>


                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === 'signup'}
                  onClick={() => switchMode('signup')}
                  className={`rounded-lg py-2.5 text-sm font-bold transition ${
                    mode === 'signup'
                      ? 'bg-white text-court shadow-sm'
                      : 'text-ink/50 hover:text-ink'
                  }`}
                >
                  Sign up
                </button>

              </div>

            )}


            {/* FORGOT PASSWORD */}

            {forgot ? (

              <div>

                <button
                  type="button"
                  onClick={() => {
                    setForgot(false)
                    resetMessages()
                  }}
                  className="mb-6 inline-flex items-center gap-2 text-sm font-semibold text-court hover:text-ink"
                >
                  <ArrowLeft size={16} />
                  Back to login
                </button>


                <h2 className="font-display text-3xl font-extrabold text-ink">
                  Reset your password
                </h2>


                <p className="mb-6 mt-2 text-sm leading-6 text-ink/55">
                  Enter your user ID and role. If your account matches, we’ll send reset instructions.
                </p>


                <form
                  onSubmit={submitForgotPassword}
                  className="space-y-4"
                >

                  <Field
                    label="User ID / College ID"
                    id="forgot-user-id"
                    value={userId}
                    onChange={(event) => setUserId(event.target.value)}
                    autoComplete="username"
                    placeholder="Enter your college ID"
                  />


                  <div>

                    <label htmlFor="forgot-role" className={labelClass}>
                      Role
                    </label>

                    <select
                      id="forgot-role"
                      value={role}
                      onChange={(event) => setRole(event.target.value)}
                      className={inputClass}
                    >

                      {LOGIN_ROLES.map((option) => (
                        <option key={option} value={option}>
                          {option}
                        </option>
                      ))}

                    </select>

                  </div>


                  <ErrorMessage>
                    {error}
                  </ErrorMessage>


                  <button
                    disabled={busy}
                    className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-court font-bold text-white transition hover:bg-[#183da8] disabled:opacity-60"
                  >

                    {busy
                      ? 'Sending…'
                      : <>Send reset instructions <ArrowRight size={17} /></>
                    }

                  </button>

                </form>

              </div>


            ) : mode === 'login' ? (


              // ==========================================
              // LOGIN FORM
              // ==========================================

              <div>

                <p className="text-xs font-bold uppercase tracking-[0.2em] text-court">
                  Welcome back
                </p>


                <h2 className="mt-2 font-display text-3xl font-extrabold text-ink">
                  Log in to your account
                </h2>


                <p className="mb-6 mt-2 text-sm text-ink/55">
                  Use your college credentials to continue.
                </p>


                {authNotice && (

                  <p
                    role="alert"
                    className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"
                  >
                    {authNotice}
                  </p>

                )}


                <form
                  onSubmit={submitLogin}
                  className="space-y-4"
                >

                  <Field
                    label="Username (Registration Number)"
                    id="login-user-id"
                    value={userId}
                    onChange={(event) => setUserId(event.target.value)}
                    autoComplete="username"
                    placeholder="Enter your registration number"
                  />


                  <PasswordField
                    label="Password"
                    id="login-password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    autoComplete="current-password"
                    visible={showLoginPassword}
                    onToggle={() => setShowLoginPassword(!showLoginPassword)}
                  />


                  {/* THREE ROLE TABS */}

                  <div>

                    <label className={labelClass}>
                      Login as
                    </label>


                    <div
                      className="grid grid-cols-3 gap-1 rounded-xl bg-[#f1f5fb] p-1.5"
                      role="tablist"
                      aria-label="Login role"
                    >

                      {LOGIN_TABS.map((tab) => (

                        <button
                          key={tab.value}
                          type="button"
                          role="tab"
                          aria-selected={role === tab.value}
                          onClick={() => {
                            setRole(tab.value)
                            resetMessages()
                          }}
                          className={`rounded-lg px-1 py-3 text-xs font-bold transition sm:text-sm ${
                            role === tab.value
                              ? 'bg-white text-court shadow-sm'
                              : 'text-ink/50 hover:text-ink'
                          }`}
                        >
                          {tab.label}
                        </button>

                      ))}

                    </div>

                  </div>


                  <div className="flex flex-wrap items-center justify-between gap-3 py-1 text-sm">

                    <label className="inline-flex cursor-pointer items-center gap-2 text-ink/65">

                      <input
                        type="checkbox"
                        checked={remember}
                        onChange={(event) => setRemember(event.target.checked)}
                        className="h-4 w-4 rounded border-ink/25 accent-court"
                      />

                      Remember me

                    </label>


                    <button
                      type="button"
                      onClick={() => {
                        resetMessages()
                        setForgot(true)
                      }}
                      className="font-semibold text-court hover:underline"
                    >
                      Forgot password?
                    </button>

                  </div>


                  <ErrorMessage>
                    {error}
                  </ErrorMessage>


                  {success && (

                    <p
                      role="status"
                      className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
                    >
                      {success}
                    </p>

                  )}


                  <button
                    disabled={busy}
                    className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-court font-bold text-white shadow-lg shadow-court/20 transition hover:bg-[#183da8] disabled:cursor-not-allowed disabled:opacity-60"
                  >

                    {busy
                      ? <>
                          <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/35 border-t-white" />
                          Logging in…
                        </>
                      : <>Log in <ArrowRight size={17} /></>
                    }

                  </button>

                </form>


                <p className="mt-6 text-center text-sm text-ink/55">
                  Don’t have an account?{' '}

                  <button
                    type="button"
                    onClick={() => switchMode('signup')}
                    className="font-bold text-court hover:underline"
                  >
                    Sign up
                  </button>

                </p>


                {USE_MOCK && (

                  <p className="mt-4 text-center text-xs leading-5 text-ink/45">
                    Demo mode: create an account first. Demo credentials are not saved after a page refresh.
                  </p>

                )}

              </div>


            ) : (


              // ==========================================
              // REGISTRATION FORM
              // ==========================================

              <div>

                <p className="text-xs font-bold uppercase tracking-[0.2em] text-court">
                  Join SportSync
                </p>


                <h2 className="mt-2 font-display text-3xl font-extrabold text-ink">
                  Create your account
                </h2>


                <p className="mb-5 mt-2 text-sm text-ink/55">
                  Register with your college details to get started.
                </p>


                {success && (

                  <p
                    role="status"
                    className="mb-4 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
                  >
                    <CheckCircle2 size={17} className="mt-0.5 shrink-0" />
                    {success}
                  </p>

                )}


                <form
                  onSubmit={submitRegistration}
                  className="space-y-5"
                >


                  {/* PERSONAL DETAILS */}

                  <fieldset>

                    <legend className="mb-3 text-sm font-bold text-ink">
                      Personal details
                    </legend>


                    <div className="grid gap-3 sm:grid-cols-2">

                      <Field
                        label="Full name"
                        id="full_name"
                        value={registration.full_name}
                        onChange={updateRegistration('full_name')}
                        placeholder="Your full name"
                        autoComplete="name"
                      />


                      <Field
                        label="College email"
                        id="email"
                        type="email"
                        value={registration.email}
                        onChange={updateRegistration('email')}
                        placeholder="you@college.edu"
                        autoComplete="email"
                      />


                      <Field
                        label="Mobile number"
                        id="mobile_number"
                        type="tel"
                        value={registration.mobile_number}
                        onChange={updateRegistration('mobile_number')}
                        placeholder="+91 98765 43210"
                        autoComplete="tel"
                      />


                      <Field
                        label="College USN / Student ID"
                        id="user_id"
                        value={registration.user_id}
                        onChange={updateRegistration('user_id')}
                        placeholder="Your college ID"
                      />

                    </div>

                  </fieldset>


                  {/* COLLEGE DETAILS */}

                  <fieldset>

                    <legend className="mb-3 text-sm font-bold text-ink">
                      College details
                    </legend>


                    <div className="grid gap-3 sm:grid-cols-2">

                      <Field
                        label="College name"
                        id="college_name"
                        value={registration.college_name}
                        onChange={updateRegistration('college_name')}
                        placeholder="College or university"
                      />


                      <Field
                        label="Department / Branch"
                        id="department"
                        value={registration.department}
                        onChange={updateRegistration('department')}
                        placeholder="e.g. Computer Science"
                      />


                      {registration.user_role === ROLES.student && (
                        <>
                          {/* ACADEMIC YEAR */}

                          <div>

                        <label htmlFor="academic_year" className={labelClass}>
                          Academic year
                        </label>


                        <select
                          id="academic_year"
                          value={registration.year}
                          onChange={(event) => {

                            const selectedYear = Number(event.target.value)

                            const selectedOption = YEAR_OPTIONS.find(
                              (option) => option.value === selectedYear
                            )


                            setRegistration((current) => ({
                              ...current,
                              year: selectedYear || '',
                              academic_year: selectedOption?.label || '',
                              semester: '',
                            }))


                            resetMessages()
                          }}
                          className={inputClass}
                          required
                        >

                          <option value="">
                            Select year
                          </option>


                          {YEAR_OPTIONS.map((option) => (

                            <option
                              key={option.value}
                              value={option.value}
                            >
                              {option.label}
                            </option>

                          ))}

                        </select>

                      </div>


                      {/* DYNAMIC SEMESTER */}

                      <div>

                        <label htmlFor="semester" className={labelClass}>
                          Semester
                        </label>


                        <select
                          id="semester"
                          value={registration.semester}
                          onChange={updateRegistration('semester')}
                          className={inputClass}
                          disabled={!registration.year}
                          required
                        >

                          <option value="">
                            Select semester
                          </option>


                          {(
                            SEMESTERS_BY_YEAR[registration.year] || []
                          ).map((semester) => (

                            <option
                              key={semester}
                              value={semester}
                            >
                              Semester {semester}
                            </option>

                          ))}

                        </select>

                          </div>
                        </>
                      )}

                    </div>

                  </fieldset>


                  {/* ACCOUNT ROLE */}

                  <fieldset>

                    <legend className="mb-3 text-sm font-bold text-ink">
                      Account role
                    </legend>


                    <label
                      htmlFor="registration-role"
                      className="sr-only"
                    >
                      Choose your role
                    </label>


                    <select
                      id="registration-role"
                      value={registration.user_role}
                      onChange={(event) => {

                        setRegistration((current) => ({
                          ...current,
                          user_role: event.target.value,
                        }))

                        resetMessages()
                      }}
                      className={inputClass}
                    >

                      {PUBLIC_ROLES.map((option) => (

                        <option key={option} value={option}>
                          {option}
                        </option>

                      ))}

                    </select>


                    {/* TEAM DETAILS */}

                    {registration.user_role === ROLES.team && (

                      <div className="mt-3 grid gap-3 sm:grid-cols-2">

                        <Field
                          label="Club / team name"
                          id="club_name"
                          value={registration.club_name}
                          onChange={updateRegistration('club_name')}
                          placeholder="Team name"
                        />


                        <div>

                          <label htmlFor="sport_type" className={labelClass}>
                            Sport type
                          </label>


                          <select
                            id="sport_type"
                            value={registration.sport_type}
                            onChange={updateRegistration('sport_type')}
                            className={inputClass}
                            required
                          >

                            <option value="">
                              Choose a sport
                            </option>


                            {SPORTS.map((sport) => (

                              <option key={sport} value={sport}>
                                {sport}
                              </option>

                            ))}

                          </select>

                        </div>

                      </div>

                    )}


                    {/* FACULTY DETAILS */}

                    {registration.user_role === ROLES.coach && (

                      <div className="mt-3 grid gap-3 sm:grid-cols-2">

                        <Field
                          label="Staff ID"
                          id="staff_id"
                          value={registration.staff_id}
                          onChange={updateRegistration('staff_id')}
                          placeholder="Your staff ID"
                        />


                        <Field
                          label="Designation"
                          id="designation"
                          value={registration.designation}
                          onChange={updateRegistration('designation')}
                          placeholder="e.g. Coach"
                        />

                      </div>

                    )}

                  </fieldset>


                  {/* PASSWORD */}

                  <fieldset>

                    <legend className="mb-3 text-sm font-bold text-ink">
                      Set a password
                    </legend>


                    <div className="grid gap-3 sm:grid-cols-2">

                      <PasswordField
                        label="Password (8+ characters)"
                        id="registration-password"
                        value={registration.password}
                        onChange={updateRegistration('password')}
                        autoComplete="new-password"
                        visible={showRegistrationPassword}
                        onToggle={() =>
                          setShowRegistrationPassword(!showRegistrationPassword)
                        }
                        minLength={8}
                      />


                      <PasswordField
                        label="Confirm password"
                        id="confirm_password"
                        value={registration.confirm_password}
                        onChange={updateRegistration('confirm_password')}
                        autoComplete="new-password"
                        visible={showConfirmPassword}
                        onToggle={() =>
                          setShowConfirmPassword(!showConfirmPassword)
                        }
                        minLength={8}
                      />

                    </div>

                  </fieldset>


                  {USE_MOCK && (

                    <p className="rounded-lg bg-blue-50 px-3 py-2 text-xs leading-5 text-blue-800">
                      Demo mode stores registrations only in memory. Connect the auth API for database-backed accounts and secure password hashing.
                    </p>

                  )}


                  <ErrorMessage>
                    {error}
                  </ErrorMessage>


                  <button
                    disabled={busy}
                    className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-court font-bold text-white shadow-lg shadow-court/20 transition hover:bg-[#183da8] disabled:cursor-not-allowed disabled:opacity-60"
                  >

                    {busy
                      ? 'Creating account…'
                      : <>Create account <ArrowRight size={17} /></>
                    }

                  </button>

                </form>


                <p className="mt-5 text-center text-sm text-ink/55">
                  Already have an account?{' '}

                  <button
                    type="button"
                    onClick={() => switchMode('login')}
                    className="font-bold text-court hover:underline"
                  >
                    Log in
                  </button>

                </p>

              </div>

            )}

          </section>

        </div>

      </section>


      {/* FOOTER */}

      <footer className="relative z-10 mx-auto flex max-w-6xl items-center justify-center gap-2 pb-3 text-center text-xs text-ink/40">

        <LockKeyhole size={13} />

        Secure access for your campus community


        {USE_MOCK && (

          <span className="ml-1 rounded-full bg-blue-100 px-2 py-0.5 text-blue-700">
            Demo mode
          </span>

        )}

      </footer>

    </main>
  )
}

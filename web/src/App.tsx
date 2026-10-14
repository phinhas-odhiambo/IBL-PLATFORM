import { useEffect, useState } from 'react';
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { Button } from './components/UI';
import { Icon } from './components/Icon';
import { api, ApiError, describeApiError } from './api';
import {
  AnalyticsPage,
  ApplicationDetailPage,
  ApplicationsPage,
  AssessmentsPage,
  AttendanceDetailPage,
  AttendancePage,
  DashboardPage,
  DocumentsPage,
  LogbookDetailPage,
  LogbooksPage,
  MapsPage,
  NotificationsPage,
  PlacementDetailPage,
  PlacementsPage,
  ReportsPage,
  ProfilePage,
  SettingsPage,
  StudentDetailPage,
  StudentsPage,
  SupervisionPage,
} from './pages';
import {
  clearLocalSession,
  getLocalSession,
  normalizeEmail,
  saveLocalSession,
  validateAccountInput,
  type AccountFieldErrors,
  type AccountInput,
  type LocalDashboardSession,
} from './localAuth';

const emptyAccount: AccountInput = {
  fullName: '',
  email: '',
  phone: '',
  password: '',
  confirmPassword: '',
};

function PasswordInput({
  id,
  name,
  label,
  value,
  onChange,
  autoComplete,
}: {
  id: string;
  name: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete: string;
}) {
  const [visible, setVisible] = useState(false);

  return (
    <label>
      {label}
      <div className="password-input">
        <input
          id={id}
          name={name}
          type={visible ? 'text' : 'password'}
          value={value}
          onChange={event => onChange(event.target.value)}
          autoComplete={autoComplete}
        />
        <button
          type="button"
          className="password-toggle"
          onClick={() => setVisible(current => !current)}
          aria-label={
            visible
              ? `Hide ${label.toLowerCase()}`
              : `Show ${label.toLowerCase()}`
          }
        >
          {visible ? 'Hide' : 'Show'}
        </button>
      </div>
    </label>
  );
}

function Login({
  onLogin,
}: {
  onLogin: (session: LocalDashboardSession) => void;
}) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError('');
    setBusy(true);

    try {
      await api.csrf();

      const result = await api.login(
        normalizeEmail(email),
        password,
      );

      if (!result.authenticated || !result.user) {
        throw new Error('Invalid email or password.');
      }

      const session: LocalDashboardSession = {
        accountId: result.user.id,
        fullName: result.user.fullName || result.user.email,
        email: result.user.email,
        phone: result.user.phone || '',
        role: result.user.role,
        authenticated: true,
      };

      saveLocalSession(session);
      onLogin(session);
      navigate('/dashboard');
    } catch (value) {
      clearLocalSession();

      if (value instanceof ApiError && value.status >= 500) {
        setError(
          'The IBL Platform server is unavailable. Please try again.',
        );
      } else {
        setError('Invalid email or password.');
      }
    } finally {
      setPassword('');
      setBusy(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-visual">
        <div className="brand">
          <div className="brand-mark">IBL</div>
          <div className="brand-copy">
            <strong>IBL Platform</strong>
            <span>Industrial learning</span>
          </div>
        </div>

        <div className="login-message">
          <span className="eyebrow">INSTITUTIONAL WORKSPACE</span>
          <h1>Make every placement count.</h1>
          <p>
            One connected view for applications, placements, attendance and
            the evidence of student learning.
          </p>

          <div className="login-stat-row">
            <span>
              <strong>01</strong>
              <small>student journey</small>
            </span>
            <span>
              <strong>08</strong>
              <small>workflow signals</small>
            </span>
            <span>
              <strong>24/7</strong>
              <small>visibility</small>
            </span>
          </div>
        </div>

        <div className="login-orbit">
          <span />
          <span />
          <span />
        </div>
      </div>

      <div className="login-card">
        <div className="login-card-head">
          <div className="brand-mark small-mark">IBL</div>
          <span>Faculty dashboard access</span>
        </div>

        <h2>Welcome back</h2>
        <p>Sign in with your registered staff account.</p>

        <form onSubmit={submit}>
          <label>
            Staff email
            <input
              id="staff-email"
              name="email"
              type="email"
              required
              value={email}
              onChange={event => setEmail(event.target.value)}
              placeholder="faculty@university.ac.ke"
              autoComplete="username"
            />
          </label>

          <PasswordInput
            id="staff-password"
            name="password"
            label="Password"
            value={password}
            onChange={setPassword}
            autoComplete="current-password"
          />

          {error && (
            <div className="form-error" role="alert">
              <Icon name="warning" />
              {error}
            </div>
          )}

          <Button type="submit" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in to dashboard'}
            <Icon name="arrow" />
          </Button>
        </form>

        <button
          className="text-action"
          type="button"
          onClick={() => navigate('/create-account')}
        >
          Create Account
        </button>

        <small className="login-foot">
          Dashboard sessions are stored locally on this browser. Django
          remains authoritative for account authentication and API permissions.
        </small>
      </div>
    </div>
  );
}

function FieldError({ message }: { message?: string }) {
  return message ? (
    <small className="field-error" role="alert">
      {message}
    </small>
  ) : null;
}

function CreateAccount() {
  const [input, setInput] = useState(emptyAccount);
  const [errors, setErrors] = useState<AccountFieldErrors>({});
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState(false);
  const navigate = useNavigate();

  const update = (field: keyof AccountInput, value: string) => {
    setInput(current => ({
      ...current,
      [field]: value,
    }));

    setErrors(current => ({
      ...current,
      [field]: undefined,
    }));

    setError('');
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();

    const validation = validateAccountInput(input);

    setErrors(validation);
    setError('');
    setSuccess(false);

    if (Object.keys(validation).length) return;

    setBusy(true);

    try {
      await api.csrf();

      await api.createFacultyAccount({
        fullName: input.fullName.trim(),
        email: normalizeEmail(input.email),
        phone: input.phone.trim(),
        password: input.password,
        passwordConfirmation: input.confirmPassword,
      });

      setInput(emptyAccount);
      setErrors({});
      setSuccess(true);

      window.setTimeout(() => navigate('/login'), 900);
    } catch (value) {
      if (
        value instanceof ApiError &&
        value.status === 409
      ) {
        setError('An account with this email already exists.');
      } else if (
        value instanceof ApiError &&
        value.fields
      ) {
        setError(describeApiError(value));
      } else if (value instanceof Error) {
        setError(value.message);
      } else {
        setError('Unable to create the account.');
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-visual">
        <div className="brand">
          <div className="brand-mark">IBL</div>
          <div className="brand-copy">
            <strong>IBL Platform</strong>
            <span>Industrial learning</span>
          </div>
        </div>

        <div className="login-message">
          <span className="eyebrow">FACULTY WORKSPACE</span>
          <h1>Create dashboard access.</h1>
          <p>
            Create a faculty account that is managed by the IBL Platform
            backend and can be used to sign in to the dashboard.
          </p>
        </div>

        <div className="login-orbit">
          <span />
          <span />
          <span />
        </div>
      </div>

      <div className="login-card account-card">
        <div className="login-card-head">
          <div className="brand-mark small-mark">IBL</div>
          <span>Dashboard account</span>
        </div>

        <h2>Create Account</h2>
        <p>Register a new faculty dashboard account.</p>

        <form onSubmit={submit} noValidate>
          <label>
            Full name
            <input
              id="faculty-full-name"
              name="fullName"
              required
              value={input.fullName}
              onChange={event =>
                update('fullName', event.target.value)
              }
              placeholder="Dr. Jane Mwangi"
              autoComplete="name"
            />
            <FieldError message={errors.fullName} />
          </label>

          <label>
            Staff email address
            <input
              id="faculty-email"
              name="email"
              type="email"
              required
              value={input.email}
              onChange={event =>
                update('email', event.target.value)
              }
              placeholder="jane.mwangi@university.ac.ke"
              autoComplete="email"
            />
            <FieldError message={errors.email} />
          </label>

          <label>
            Phone number
            <input
              id="faculty-phone"
              name="phone"
              type="tel"
              required
              value={input.phone}
              onChange={event =>
                update('phone', event.target.value)
              }
              placeholder="+254 700 000 000"
              autoComplete="tel"
            />
            <FieldError message={errors.phone} />
          </label>

          <PasswordInput
            id="faculty-password"
            name="password"
            label="Password"
            value={input.password}
            onChange={value => update('password', value)}
            autoComplete="new-password"
          />
          <FieldError message={errors.password} />

          <PasswordInput
            id="faculty-password-confirmation"
            name="passwordConfirmation"
            label="Confirm password"
            value={input.confirmPassword}
            onChange={value =>
              update('confirmPassword', value)
            }
            autoComplete="new-password"
          />
          <FieldError message={errors.confirmPassword} />

          {error && (
            <div className="form-error" role="alert">
              <Icon name="warning" />
              {error}
            </div>
          )}

          {success && (
            <div className="form-success" role="status">
              <Icon name="check" />
              Account created. You can now sign in.
            </div>
          )}

          <Button type="submit" disabled={busy}>
            {busy ? 'Creating account…' : 'Create Account'}
            <Icon name="arrow" />
          </Button>
        </form>

        <button
          className="text-action"
          type="button"
          onClick={() => navigate('/login')}
        >
          Back to Login
        </button>
      </div>
    </div>
  );
}

export default function App() {
  const [session, setSession] =
    useState<LocalDashboardSession | null>(() => getLocalSession());

  const [checkingSession, setCheckingSession] = useState(() =>
    Boolean(getLocalSession()),
  );

  const clearSession = () => {
    clearLocalSession();
    setSession(null);
  };

  const logout = async () => {
    try {
      await api.logout();
    } finally {
      clearSession();
    }
  };

  useEffect(() => {
    const expire = () => clearSession();

    window.addEventListener('ibl:unauthorized', expire);

    if (!session) {
      setCheckingSession(false);

      return () =>
        window.removeEventListener('ibl:unauthorized', expire);
    }

    let active = true;

    api
      .csrf()
      .then(result => {
        if (active && !result.authenticated) {
          clearSession();
        }
      })
      .catch(() => undefined)
      .finally(() => {
        if (active) setCheckingSession(false);
      });

    return () => {
      active = false;
      window.removeEventListener('ibl:unauthorized', expire);
    };
  }, [session]);

  if (checkingSession) {
    return (
      <div className="session-check" role="status">
        Verifying dashboard session…
      </div>
    );
  }

  return (
    <Routes>
      <Route
        path="/login"
        element={
          session ? (
            <Navigate to="/dashboard" replace />
          ) : (
            <Login onLogin={setSession} />
          )
        }
      />

      <Route
        path="/create-account"
        element={
          session ? (
            <Navigate to="/dashboard" replace />
          ) : (
            <CreateAccount />
          )
        }
      />

      <Route
        element={
          session ? (
            <AppShell session={session} onLogout={logout} />
          ) : (
            <Navigate to="/login" replace />
          )
        }
      >
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/applications" element={<ApplicationsPage />} />
        <Route
          path="/applications/:id"
          element={<ApplicationDetailPage />}
        />
        <Route path="/students" element={<StudentsPage />} />
        <Route
          path="/students/:id"
          element={<StudentDetailPage />}
        />
        <Route path="/placements" element={<PlacementsPage />} />
        <Route
          path="/placements/:id"
          element={<PlacementDetailPage />}
        />
        <Route path="/maps" element={<MapsPage />} />
        <Route path="/attendance" element={<AttendancePage />} />
        <Route
          path="/attendance/:id"
          element={<AttendanceDetailPage />}
        />
        <Route path="/logbooks" element={<LogbooksPage />} />
        <Route
          path="/logbooks/:id"
          element={<LogbookDetailPage />}
        />
        <Route
          path="/supervision"
          element={<SupervisionPage />}
        />
        <Route
          path="/supervision/:id"
          element={<SupervisionPage />}
        />
        <Route
          path="/assessments"
          element={<AssessmentsPage />}
        />
        <Route
          path="/assessments/:id"
          element={<AssessmentsPage />}
        />
        <Route path="/documents" element={<DocumentsPage />} />
        <Route
          path="/documents/:id"
          element={<DocumentsPage />}
        />
        <Route path="/final-reports" element={<ReportsPage />} />
        <Route
          path="/final-reports/:id"
          element={<ReportsPage />}
        />
        <Route path="/reports" element={<ReportsPage />} />
        <Route
          path="/reports/:id"
          element={<ReportsPage />}
        />
        <Route
          path="/notifications"
          element={<NotificationsPage />}
        />
        <Route path="/profile" element={<ProfilePage session={session!} />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route
          path="/settings"
          element={<SettingsPage onLogout={logout} />}
        />

        <Route
          path="*"
          element={<Navigate to="/dashboard" replace />}
        />
      </Route>
    </Routes>
  );
}

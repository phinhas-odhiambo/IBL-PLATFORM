export interface LocalDashboardSession {
  accountId: string;
  fullName: string;
  email: string;
  phone: string;
  role?: string;
  authenticated: true;
}

export interface AccountInput {
  fullName: string;
  email: string;
  phone: string;
  password: string;
  confirmPassword: string;
}

export type AccountFieldErrors = Partial<Record<keyof AccountInput, string>>;

export const SESSION_STORAGE_KEY = 'ibl-dashboard-local-session';

export function normalizeEmail(value: string) {
  return value.trim().toLowerCase();
}

export function validateAccountInput(input: AccountInput): AccountFieldErrors {
  const errors: AccountFieldErrors = {};

  if (!input.fullName.trim()) {
    errors.fullName = 'Full name is required.';
  } else if (input.fullName.trim().length < 2) {
    errors.fullName = 'Enter your full name.';
  }

  if (!input.email.trim()) {
    errors.email = 'Staff email is required.';
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizeEmail(input.email))) {
    errors.email = 'Enter a valid staff email address.';
  }

  const phoneDigits = input.phone.replace(/\D/g, '');

  if (!input.phone.trim()) {
    errors.phone = 'Phone number is required.';
  } else if (
    !/^\+?[0-9 ()-]{7,20}$/.test(input.phone.trim()) ||
    phoneDigits.length < 7
  ) {
    errors.phone = 'Enter a valid phone number.';
  }

  if (!input.password) {
    errors.password = 'Password is required.';
  } else if (input.password.length < 8) {
    errors.password = 'Use at least 8 characters.';
  }

  if (!input.confirmPassword) {
    errors.confirmPassword = 'Please confirm your password.';
  } else if (input.password !== input.confirmPassword) {
    errors.confirmPassword = 'Passwords do not match.';
  }

  return errors;
}

function storageOrDefault(storage?: Storage) {
  return storage || window.localStorage;
}

export function saveLocalSession(
  session: LocalDashboardSession,
  storage?: Storage,
) {
  storageOrDefault(storage).setItem(
    SESSION_STORAGE_KEY,
    JSON.stringify(session),
  );
}

export function getLocalSession(
  storage?: Storage,
): LocalDashboardSession | null {
  try {
    const session = JSON.parse(
      storageOrDefault(storage).getItem(SESSION_STORAGE_KEY) || 'null',
    );

    return session?.authenticated ? session : null;
  } catch {
    return null;
  }
}

export function clearLocalSession(storage?: Storage) {
  storageOrDefault(storage).removeItem(SESSION_STORAGE_KEY);
}

import type { Application, Assessment, Attendance, Document, Faculty360, Logbook, Notification, Organization, Overview, Placement, Report, Student, SupervisionVisit, SupervisorAssignment } from './types';

export const apiBaseUrl = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');
export class ApiError extends Error { constructor(public status: number, message: string, public fields?: Record<string, unknown>) { super(message); } }
let csrfToken = '';
function validationMessages(fields: Record<string, unknown>) {
  return Object.entries(fields).flatMap(([field, value]) => {
    const values = Array.isArray(value) ? value : [value];
    return values
      .filter(item => typeof item === 'string' && item.trim())
      .map(item => `${field}: ${item}`);
  });
}
export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.fields) {
      const messages = validationMessages(error.fields);
      if (messages.length) return messages.join(' ');
    }
    if (error.status === 401) return 'Your Django API session has expired. Please sign in to the faculty API session again.';
    if (error.status === 403) return /csrf|non-JSON response/i.test(error.message) ? 'The security token expired or was not accepted. Refresh the page and try again.' : /authentication credentials/i.test(error.message) ? 'A valid Django faculty API session is required to load this data.' : 'You do not have permission to access this data.';
    if (error.status === 404 || error.status === 405) return 'This dashboard capability is not currently exposed by the backend.';
    if (error.status >= 500) return 'The server encountered an error while loading this data.';
    return error.message || `Request failed (${error.status}).`;
  }
  if (error instanceof TypeError) return 'Unable to reach the IBL Platform API.';
  return 'Unable to load data from the IBL Platform API.';
}
function cookieCsrf() { return document.cookie.split('; ').find(value => value.startsWith('csrftoken='))?.split('=')[1] || ''; }
async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (!apiBaseUrl) throw new ApiError(0, 'The dashboard API URL is not configured.');
  const method = options.method || 'GET';
  const headers = new Headers(options.headers); headers.set('Accept', 'application/json');
  if (method !== 'GET') { headers.set('Content-Type', 'application/json'); const token = csrfToken || cookieCsrf(); if (token) headers.set('X-CSRFToken', decodeURIComponent(token)); }
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, { ...options, headers, credentials: 'include' });
  } catch {
    throw new ApiError(0, 'Unable to reach the IBL Platform API.');
  }
  const raw = await response.text();
  const contentType = response.headers.get('content-type') || '';
  let payload: unknown = null;
  if (raw && contentType.toLowerCase().includes('application/json')) {
    try { payload = JSON.parse(raw); } catch { /* handled below */ }
  }
  if (!response.ok) {
    const body = payload && typeof payload === 'object' ? payload as Record<string, unknown> : {};
    const message = typeof body.detail === 'string'
      ? body.detail
      : payload === null
        ? `The API returned a non-JSON response (HTTP ${response.status}).`
        : `Request failed (${response.status}).`;
    if ((response.status === 401 || (response.status === 403 && /authentication credentials/i.test(message))) && !path.includes('/faculty/session/')) window.dispatchEvent(new Event('ibl:unauthorized'));
    throw new ApiError(response.status, message, body);
  }
  if (response.status === 204 || !raw) return undefined as T;
  if (payload === null) throw new ApiError(response.status, 'The API returned a non-JSON response.');
  return payload as T;
}
export const api = {
  csrf: async () => { const result = await request<{ csrfToken: string; authenticated: boolean; user: { id: string; email: string; fullName?: string; phone?: string; role?: string } | null }>('/faculty/session/'); csrfToken = result.csrfToken || csrfToken; return result; },
  login: (email: string, password: string) => request<{ authenticated: boolean; user: { id: string; email: string; fullName?: string; phone?: string; role?: string } }>('/faculty/session/', { method: 'POST', body: JSON.stringify({ email, password }) }),
  createFacultyAccount: (payload: { fullName: string; email: string; phone: string; password: string; passwordConfirmation: string }) => request<{ id: string; fullName: string; email: string; phone: string; role: string }>('/faculty/accounts/', { method: 'POST', body: JSON.stringify(payload) }),
  logout: () => request<void>('/faculty/session/', { method: 'DELETE' }),
  overview: () => request<Overview>('/faculty/dashboard/overview/'),
  applications: () => request<Application[]>('/applications/'),
  application: (id: Id) => request<Application>(`/applications/${id}/`),
  reviewApplication: (id: Id, decision: string, reason?: string) => request<Application>(`/applications/${id}/review/`, { method: 'POST', body: JSON.stringify({ decision, reason }) }),
  students: () => request<Student[]>('/faculty/students/'),
  student360: (id: Id) => request<Faculty360>(`/faculty/students/${id}/360/`),
  placements: () => request<Placement[]>('/placements/'),
  placement: (id: Id) => request<Placement>(`/placements/${id}/`),
  reviewPlacement: (id: Id, decision: string, reason?: string) => request<Placement>(`/placements/${id}/review/`, { method: 'POST', body: JSON.stringify({ decision, reason }) }),
  supervisors: (id: Id) => request<SupervisorAssignment[]>(`/placements/${id}/supervisors/`),
  attendance: () => request<Attendance[]>('/faculty/attendance/'),
  attendanceDetail: (id: Id) => request<Attendance>(`/faculty/attendance/${id}/`),
  logbooks: () => request<Logbook[]>('/faculty/logbooks/'),
  logbook: (id: Id) => request<Logbook>(`/logbooks/${id}/`),
  reviewLogbook: (id: Id, decision: string, reviewerComments = '', revisionNotes = '') => request<Logbook>(`/faculty/logbooks/${id}/review/`, { method: 'POST', body: JSON.stringify({ decision, reviewerComments, revisionNotes }) }),
  documents: () => request<Document[]>('/faculty/documents/'),
  document: (id: Id) => request<Document>(`/documents/${id}/`),
  reports: () => request<Report[]>('/reports/'),
  facultyReports: () => request<Report[]>('/faculty/reports/'),
  facultyNotifications: () => request<Notification[]>('/faculty/notifications/'),
  supervision: () => request<SupervisionVisit[]>('/faculty/supervision/'),
  assessments: () => request<Assessment[]>('/faculty/assessments/'),
  notifications: () => request<Notification[]>('/notifications/'),
  markNotificationRead: (id: Id) => request<Notification>('/notifications/', { method: 'POST', body: JSON.stringify({ id }) }),
  organizations: () => request<Organization[]>('/organizations/'),
};
export type Id = string;

import { ApiClient } from './apiClient';
import { EnrollmentRequest, EnrollmentResponse } from './apiContracts';
import { clearStudentSession, clearSyncCredentials, getOrCreateInstallationId, setStudentSession, setSyncCredentials } from './storage';

export async function enrollMobileStudent(client: ApiClient, input: Omit<EnrollmentRequest, 'installationId'>): Promise<EnrollmentResponse> {
  const installationId = await getOrCreateInstallationId();
  const response = await client.request<EnrollmentResponse>('/sync/enroll/', { method: 'POST', body: { ...input, installationId }, includeSyncToken: false });
  await setSyncCredentials({ syncToken: response.syncToken, expiresAt: response.expiresAt, installationId });
  await setStudentSession(response.student);
  return response;
}

export async function loginMobileStudent(client: ApiClient, input: { email: string; registrationNumber: string }): Promise<EnrollmentResponse> {
  const installationId = await getOrCreateInstallationId();
  const response = await client.request<EnrollmentResponse>('/sync/login/', {
    method: 'POST', body: { ...input, installationId }, includeSyncToken: false,
  });
  await setSyncCredentials({ syncToken: response.syncToken, expiresAt: response.expiresAt, installationId });
  await setStudentSession(response.student);
  return response;
}

export async function loginStudentWithPassword(client: ApiClient, input: { email: string; password: string }): Promise<EnrollmentResponse> {
  const installationId = await getOrCreateInstallationId();
  const response = await client.request<EnrollmentResponse>('/students/login/', {
    method: 'POST', body: { ...input, installationId }, includeSyncToken: false,
  });
  await setSyncCredentials({ syncToken: response.syncToken, expiresAt: response.expiresAt, installationId });
  await setStudentSession(response.student);
  return response;
}

export async function registerStudent(client: ApiClient, input: {
  fullName: string; registrationNumber: string; email: string; phoneNumber: string;
  department: string; programme: string; yearOfStudy: number; password: string; passwordConfirmation: string;
}): Promise<EnrollmentResponse> {
  const installationId = await getOrCreateInstallationId();
  const response = await client.request<EnrollmentResponse>('/students/register/', {
    method: 'POST', body: { ...input, installationId }, includeSyncToken: false,
  });
  return response;
}

export async function revokeMobileSession(client: ApiClient): Promise<void> {
  try { await client.request<void>('/sync/revoke/', { method: 'POST' }); }
  finally { await clearSyncCredentials(); await clearStudentSession(); }
}

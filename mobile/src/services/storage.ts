import AsyncStorage from '@react-native-async-storage/async-storage';

const KEY = 'ibl-mobile-demo-state-v1';
const SYNC_KEY = 'ibl-mobile-sync-credentials-v1';
const INSTALLATION_KEY = 'ibl-mobile-installation-id-v1';
const STUDENT_KEY = 'ibl-mobile-student-session-v1';
export interface SyncCredentials {
  syncToken: string;
  expiresAt?: string;
  installationId: string;
}
export interface StudentSession {
  id: string;
  fullName?: string;
  email?: string;
  registrationNumber: string;
  phoneNumber?: string;
  department: string;
  programme: string;
  yearOfStudy?: number | string;
}
export async function readState<T>(): Promise<T | null> {
  const value = await AsyncStorage.getItem(KEY);
  return value ? JSON.parse(value) as T : null;
}
export async function writeState<T>(value: T): Promise<void> {
  await AsyncStorage.setItem(KEY, JSON.stringify(value));
}
export async function getSyncCredentials(): Promise<SyncCredentials | null> {
  const value = await AsyncStorage.getItem(SYNC_KEY);
  return value ? JSON.parse(value) as SyncCredentials : null;
}
export async function setSyncCredentials(value: SyncCredentials): Promise<void> {
  await AsyncStorage.setItem(SYNC_KEY, JSON.stringify(value));
}
export async function clearSyncCredentials(): Promise<void> {
  await AsyncStorage.removeItem(SYNC_KEY);
}
export async function getOrCreateInstallationId(): Promise<string> {
  const existing = await AsyncStorage.getItem(INSTALLATION_KEY);
  if (existing) return existing;
  const value = `ibl-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
  await AsyncStorage.setItem(INSTALLATION_KEY, value);
  return value;
}
export async function getStudentSession(): Promise<StudentSession | null> {
  const value = await AsyncStorage.getItem(STUDENT_KEY);
  return value ? JSON.parse(value) as StudentSession : null;
}
export async function setStudentSession(value: StudentSession): Promise<void> {
  await AsyncStorage.setItem(STUDENT_KEY, JSON.stringify(value));
}
export async function clearStudentSession(): Promise<void> {
  await AsyncStorage.removeItem(STUDENT_KEY);
}
export function isSyncTokenExpired(value: SyncCredentials | null, now = Date.now()): boolean {
  return !value || !value.expiresAt || new Date(value.expiresAt).getTime() <= now;
}

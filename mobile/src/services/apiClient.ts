import { clearSyncCredentials, getSyncCredentials } from './storage';
import * as FileSystem from 'expo-file-system/legacy';

export type HttpMethod = 'GET' | 'POST' | 'PATCH' | 'DELETE';
export type LocalFile = { uri: string; name: string; type: string };
export type ApiErrorShape = Record<string, unknown>;
const REQUEST_TIMEOUT_MS = 15000;

function formatErrorValue(value: unknown): string {
  if (Array.isArray(value)) return value.map(formatErrorValue).join(', ');
  if (typeof value === 'string') return value;
  if (value && typeof value === 'object') return Object.entries(value as Record<string, unknown>).map(([key, nested]) => `${key}: ${formatErrorValue(nested)}`).join('; ');
  return String(value);
}

function describeApiPayload(payload: ApiErrorShape): string | undefined {
  if (typeof payload.detail === 'string') return payload.detail;
  const fields = Object.entries(payload).map(([key, value]) => `${key}: ${formatErrorValue(value)}`).filter(Boolean);
  return fields.length ? fields.join('; ') : undefined;
}

export class ApiError extends Error {
  readonly status?: number;
  readonly code: string;
  readonly fields?: ApiErrorShape;
  constructor(message: string, code: string, status?: number, fields?: ApiErrorShape) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
    this.fields = fields;
  }
}

export function normalizeApiBaseUrl(value = ''): string {
  const input = value.trim().replace(/\/+$/, '');
  if (!input) return '';
  if (/\/api\/v1$/i.test(input)) return input;
  if (/\/api$/i.test(input)) return `${input}/v1`;
  return `${input}/api/v1`;
}

export function buildApiPath(path: string, baseUrl = process.env.EXPO_PUBLIC_API_URL || ''): string {
  const normalizedPath = path.replace(/^\/+/, '');
  return `${normalizeApiBaseUrl(baseUrl)}/${normalizedPath}`;
}

type FetchLike = typeof fetch;
export class ApiClient {
  private readonly baseUrl: string;
  private readonly fetchImpl: FetchLike;
  private readonly credentialsProvider: () => Promise<{ syncToken?: string } | null>;

  constructor(options: {
    baseUrl?: string;
    fetchImpl?: FetchLike;
    credentialsProvider?: () => Promise<{ syncToken?: string } | null>;
  } = {}) {
    this.baseUrl = normalizeApiBaseUrl(options.baseUrl ?? process.env.EXPO_PUBLIC_API_URL ?? '');
    this.fetchImpl = options.fetchImpl ?? fetch;
    this.credentialsProvider = options.credentialsProvider ?? getSyncCredentials;
  }

  async request<T>(path: string, options: {
    method?: HttpMethod;
    body?: unknown;
    headers?: Record<string, string>;
    includeSyncToken?: boolean;
    signal?: AbortSignal;
  } = {}): Promise<T> {
    const credentials = options.includeSyncToken === false ? null : await this.credentialsProvider();
    const headers = new Headers(options.headers);
    headers.set('Accept', 'application/json');
    if (credentials?.syncToken) headers.set('X-IBL-Sync-Token', credentials.syncToken);
    let body: BodyInit | undefined;
    if (options.body !== undefined) {
      headers.set('Content-Type', 'application/json');
      body = JSON.stringify(options.body);
    }
    return this.send<T>(path, { method: options.method ?? 'GET', headers, body, signal: options.signal });
  }

  async upload<T>(path: string, fields: Record<string, string>, file: LocalFile): Promise<T> {
    const credentials = await this.credentialsProvider();
    const form = new FormData();
    Object.entries(fields).forEach(([key, value]) => form.append(key, value));
    form.append('file', file as unknown as Blob);
    const headers = new Headers({ Accept: 'application/json' });
    if (credentials?.syncToken) headers.set('X-IBL-Sync-Token', credentials.syncToken);
    return this.send<T>(path, { method: 'POST', headers, body: form });
  }

  async download(path: string, signal?: AbortSignal): Promise<Response> {
    const credentials = await this.credentialsProvider();
    const headers = new Headers({ Accept: '*/*' });
    if (credentials?.syncToken) headers.set('X-IBL-Sync-Token', credentials.syncToken);
    return this.sendResponse(path, { method: 'GET', headers, signal });
  }

  async downloadToFile(path: string, destination: string): Promise<void> {
    const credentials = await this.credentialsProvider();
    const response = await FileSystem.downloadAsync(`${this.baseUrl}/${path.replace(/^\/+/, '')}`, destination, {
      headers: credentials?.syncToken ? { 'X-IBL-Sync-Token': credentials.syncToken } : {},
    });
    if (response.status < 200 || response.status >= 300) {
      throw new ApiError(`Download failed with status ${response.status}.`, response.status === 401 ? 'AUTHENTICATION_EXPIRED' : 'HTTP_ERROR', response.status);
    }
  }

  private async send<T>(path: string, init: RequestInit): Promise<T> {
    const response = await this.sendResponse(path, init);
    if (response.status === 204) return undefined as T;
    try {
      return await response.json() as T;
    } catch {
      const contentType = response.headers.get('content-type') || 'unknown content type';
      throw new ApiError(`The API returned an invalid JSON response from ${path} (${contentType}).`, 'MALFORMED_RESPONSE', response.status);
    }
  }

  private async sendResponse(path: string, init: RequestInit): Promise<Response> {
    if (!this.baseUrl) throw new ApiError('API base URL is not configured.', 'CONFIGURATION');
    let response: Response;
    let timedOut = false;
    const timeoutController = new AbortController();
    const timeoutId = init.signal ? undefined : setTimeout(() => {
      timedOut = true;
      timeoutController.abort();
    }, REQUEST_TIMEOUT_MS);
    try {
      response = await this.fetchImpl(`${this.baseUrl}/${path.replace(/^\/+/, '')}`, {
        ...init,
        signal: init.signal ?? timeoutController.signal,
      });
    } catch (error) {
      if (timedOut) throw new ApiError(`The API request timed out after ${REQUEST_TIMEOUT_MS / 1000} seconds.`, 'TIMEOUT');
      throw new ApiError('Unable to reach the IBL API. Check that the phone is on the same LAN and the server is listening.', 'NETWORK');
    } finally {
      if (timeoutId) clearTimeout(timeoutId);
    }
    if (response.ok) return response;
    let payload: ApiErrorShape = {};
    try { payload = await response.json() as ApiErrorShape; } catch { /* non-JSON error */ }
    if (response.status === 401) await clearSyncCredentials();
    const detail = describeApiPayload(payload) || `The API returned HTTP ${response.status}.`;
    throw new ApiError(`HTTP ${response.status}: ${detail}`, response.status === 401 ? 'AUTHENTICATION_EXPIRED' : 'HTTP_ERROR', response.status, payload);
  }
}

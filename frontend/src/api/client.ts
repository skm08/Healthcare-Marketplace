import type { Page } from '../types';

export class ApiError extends Error {
  status: number;
  constructor(status: number, body: unknown) {
    super(describeError(body));
    this.name = 'ApiError';
    this.status = status;
  }
}

export function describeError(body: unknown): string {
  if (typeof body === 'string') return body;
  if (Array.isArray(body)) return body.map(describeError).join(' ');
  if (body && typeof body === 'object') {
    return Object.entries(body)
      .map(([key, value]) => `${key === 'detail' ? '' : `${key.replaceAll('_', ' ')}: `}${describeError(value)}`)
      .join(' ');
  }
  return 'The request could not be completed.';
}

function csrfCookie() {
  const cookie = document.cookie.split('; ').find(value => value.startsWith('csrftoken='));
  return cookie ? decodeURIComponent(cookie.slice('csrftoken='.length)) : '';
}

async function readResponse<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const body: unknown = await response.json().catch(() => ({ detail: 'The server is unavailable. Please try again.' }));
  if (!response.ok) throw new ApiError(response.status, body);
  return body as T;
}

export interface AuthConfiguration { csrfToken: string; email_verification_required: boolean }

export async function bootstrapCsrf(): Promise<AuthConfiguration> {
  return readResponse<AuthConfiguration>(await fetch('/api/v1/auth/csrf/', { credentials: 'include' }));
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers);
  const mutating = !['GET', 'HEAD', 'OPTIONS'].includes(method);
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  if (mutating) {
    // Read the current cookie for every request: Django rotates it after login.
    const token = csrfCookie() || (await bootstrapCsrf()).csrfToken;
    if (!token) throw new ApiError(403, { detail: 'Could not establish a secure session. Please reload the page.' });
    headers.set('X-CSRFToken', token);
  }
  const response = await fetch(`/api/v1/${path}`, { ...options, method, headers, credentials: 'include' });
  return readResponse<T>(response);
}

export const send = <T>(path: string, body: unknown = {}, method = 'POST') =>
  api<T>(path, { method, body: body instanceof FormData ? body : JSON.stringify(body) });
export const list = <T>(value: Page<T> | T[] | undefined): T[] => Array.isArray(value) ? value : value?.results || [];

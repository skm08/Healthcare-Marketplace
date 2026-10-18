import { describe, expect, it, vi } from 'vitest';
import { api, ApiError, describeError, send } from './client';
import { json } from '../test/render';

describe('same-origin session API client', () => {
  it('bootstraps CSRF before an anonymous login and includes session credentials', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(json({ csrfToken: 'bootstrap-token', email_verification_required: false })).mockResolvedValueOnce(json({ id: 1 }));
    vi.stubGlobal('fetch', fetcher);
    await send('auth/login/', { email: 'patient@example.test', password: 'a-long-password' });
    expect(fetcher).toHaveBeenNthCalledWith(1, '/api/v1/auth/csrf/', { credentials: 'include' });
    const request = fetcher.mock.calls[1][1] as RequestInit;
    expect(fetcher.mock.calls[1][0]).toBe('/api/v1/auth/login/');
    expect(request.credentials).toBe('include');
    expect(new Headers(request.headers).get('X-CSRFToken')).toBe('bootstrap-token');
    expect(new Headers(request.headers).get('Content-Type')).toBe('application/json');
  });

  it('uses the rotated CSRF cookie for subsequent requests', async () => {
    const fetcher = vi.fn().mockResolvedValue(json(null, 204));
    vi.stubGlobal('fetch', fetcher);
    document.cookie = 'csrftoken=first-token; path=/';
    await send('auth/login/', {});
    document.cookie = 'csrftoken=rotated-token; path=/';
    await send('auth/logout/');
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(new Headers(fetcher.mock.calls[1][1].headers).get('X-CSRFToken')).toBe('rotated-token');
  });

  it('does not submit a mutation when CSRF bootstrap fails', async () => {
    const fetcher = vi.fn().mockResolvedValue(json({ detail: 'Unavailable' }, 503));
    vi.stubGlobal('fetch', fetcher);
    await expect(send('auth/register/', {})).rejects.toMatchObject({ status: 503 });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it('rejects a bootstrap response without a CSRF token', async () => {
    const fetcher = vi.fn().mockResolvedValue(json({}));
    vi.stubGlobal('fetch', fetcher);
    await expect(send('auth/login/', {})).rejects.toMatchObject({ status: 403 });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it('lets the browser supply multipart boundaries and keeps cookies', async () => {
    document.cookie = 'csrftoken=token; path=/';
    const fetcher = vi.fn().mockResolvedValue(json({ id: 1 }));
    vi.stubGlobal('fetch', fetcher);
    const form = new FormData(); form.set('full_name', 'A Patient');
    await send('auth/me/', form, 'PATCH');
    const request = fetcher.mock.calls[0][1] as RequestInit;
    expect(request.body).toBe(form);
    expect(new Headers(request.headers).has('Content-Type')).toBe(false);
  });

  it('does not make a CSRF bootstrap for read-only requests', async () => {
    const fetcher = vi.fn().mockResolvedValue(json({ id: 1 }));
    vi.stubGlobal('fetch', fetcher);
    expect(await api('auth/me/')).toEqual({ id: 1 });
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls[0][1].credentials).toBe('include');
  });

  it('preserves structured validation errors without interpreting HTML', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ full_name: ['<script>bad</script>'] }, 400)));
    await expect(api('auth/me/')).rejects.toBeInstanceOf(ApiError);
    expect(describeError({ full_name: ['Required.'] })).toBe('full name: Required.');
  });
});

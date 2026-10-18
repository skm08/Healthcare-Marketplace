import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Route, Routes, useLocation } from 'react-router-dom';
import { QueryClient } from '@tanstack/react-query';
import Auth, { safeReturnPath } from './Auth';
import { Protected } from './context';
import LogoutButton from './LogoutButton';
import { json, patient, renderWithApp } from '../../test/render';
import { useI18n } from '../../i18n';

function setup(path: string, handler?: (url: string, init?: RequestInit) => Response) {
  const fetcher = vi.fn(async (input: string, init?: RequestInit) => {
    if (input.endsWith('/auth/me/')) return json({ detail: 'Authentication required' }, 403);
    if (input.endsWith('/auth/csrf/')) {
      document.cookie = 'csrftoken=test-token; path=/';
      return json({ csrfToken: 'test-token', email_verification_required: true });
    }
    return handler?.(input, init) || json(null, 204);
  });
  vi.stubGlobal('fetch', fetcher);
  renderWithApp(<Routes><Route path="/dashboard" element={<h1>Patient dashboard</h1>} /><Route path="*" element={<Auth />} /></Routes>, path);
  return fetcher;
}

describe('authentication interfaces', () => {
  it('registers only one of three marketplace roles and directs to explicit login', async () => {
    const fetcher = setup('/register', () => json(patient, 201));
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/Email address/), patient.email);
    await user.type(screen.getByLabelText(/^Password/), 'correct-horse-2026');
    await user.type(screen.getByLabelText(/Full name/), patient.full_name);
    await user.type(screen.getByLabelText(/Mobile number/), '01712345678');
    await user.selectOptions(screen.getByLabelText(/Account type/), 'patient');
    expect(screen.getAllByRole('option')).toHaveLength(4);
    await user.click(screen.getByRole('button', { name: 'Create account' }));
    await screen.findByRole('button', { name: 'Log in' });
    const request = fetcher.mock.calls.find(([url]) => url.endsWith('/register/'));
    expect(JSON.parse(String(request?.[1]?.body))).toEqual({ email: patient.email, password: 'correct-horse-2026', full_name: patient.full_name, phone: '01712345678', role: 'patient' });
    expect(fetcher.mock.calls.some(([url]) => url.endsWith('/login/'))).toBe(false);
    expect(screen.getByRole('status')).toHaveTextContent('Account created');
  });

  it('submits login and routes to the dashboard on success', async () => {
    const fetcher = setup('/login', () => json(patient));
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/Email address/), patient.email);
    await user.type(screen.getByLabelText(/^Password/), 'correct-horse-2026');
    await user.click(screen.getByRole('button', { name: 'Log in' }));
    await screen.findByRole('heading', { name: 'Patient dashboard' });
    expect(fetcher.mock.calls.find(([url]) => url.endsWith('/login/'))?.[1]?.credentials).toBe('include');
  });

  it('displays backend authentication errors without navigating', async () => {
    setup('/login', () => json({ detail: 'Invalid credentials or account unavailable.' }, 400));
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/Email address/), patient.email);
    await user.type(screen.getByLabelText(/^Password/), 'wrong-password');
    await user.click(screen.getByRole('button', { name: 'Log in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid credentials');
    expect(screen.getByRole('button', { name: 'Log in' })).toBeEnabled();
  });

  it('keeps recovery response non-enumerating', async () => {
    const fetcher = setup('/password-reset');
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/Email address/), 'unknown@example.test');
    await user.click(screen.getByRole('button', { name: 'Reset password' }));
    expect(await screen.findByRole('status')).toHaveTextContent('If this account is eligible');
    expect(fetcher.mock.calls.some(([url]) => url.endsWith('/password-reset/'))).toBe(true);
  });

  it('accepts the exact password reset URL emitted by Django', async () => {
    const fetcher = setup('/reset-password?uid=MQ&token=reset-token');
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/New password/), 'New-strong-password-52');
    await user.click(screen.getByRole('button', { name: 'Reset password' }));
    expect(await screen.findByRole('status')).toHaveTextContent('Password reset successfully');
    const request = fetcher.mock.calls.find(([url]) => url.endsWith('/password-reset-confirm/'));
    expect(JSON.parse(String(request?.[1]?.body))).toEqual({ uid: 'MQ', token: 'reset-token', new_password: 'New-strong-password-52' });
  });

  it('rejects incomplete recovery links before submitting', async () => {
    const fetcher = setup('/reset-password?uid=MQ');
    expect(await screen.findByRole('alert')).toHaveTextContent('link is incomplete');
    expect(screen.queryByRole('button', { name: 'Reset password' })).not.toBeInTheDocument();
    expect(fetcher.mock.calls.some(([url]) => url.endsWith('/password-reset-confirm/'))).toBe(false);
  });

  it('verifies email through an explicit CSRF-protected action', async () => {
    const fetcher = setup('/verify-email?token=signed-token');
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Verify email' }));
    expect(await screen.findByRole('status')).toHaveTextContent('Email verified');
    const request = fetcher.mock.calls.find(([url]) => url.endsWith('/verify-email/'));
    expect(JSON.parse(String(request?.[1]?.body))).toEqual({ token: 'signed-token' });
    expect(new Headers(request?.[1]?.headers).get('X-CSRFToken')).toBe('test-token');
  });

  it('can request a replacement verification email', async () => {
    const fetcher = setup('/resend-verification');
    fireEvent.change(screen.getByLabelText(/Email address/), { target: { value: patient.email } });
    fireEvent.click(screen.getByRole('button', { name: 'Resend verification email' }));
    await screen.findByRole('status');
    expect(fetcher.mock.calls.some(([url]) => url.endsWith('/resend-verification/'))).toBe(true);
  });

  it.each(['https://evil.test', '//evil.test', '/\\evil.test', null, 22])('rejects unsafe return destination %s', value => {
    expect(safeReturnPath(value)).toBe('/dashboard');
  });

  it('retains a safe internal return URL', () => {
    expect(safeReturnPath('/appointments?page=2')).toBe('/appointments?page=2');
  });
});

function Destination() { const location = useLocation(); return <p>Login destination: {location.state?.from}</p>; }

describe('protected sessions', () => {
  it('redirects unauthenticated users and preserves the intended page', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ detail: 'Authentication required' }, 403)));
    renderWithApp(<Routes><Route path="/records" element={<Protected><p>Private records</p></Protected>} /><Route path="/login" element={<Destination />} /></Routes>, '/records?page=2');
    expect(await screen.findByText('Login destination: /records?page=2')).toBeInTheDocument();
    expect(screen.queryByText('Private records')).not.toBeInTheDocument();
  });

  it('shows an authenticated user the protected content', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json(patient)));
    renderWithApp(<Protected><h1>Private records</h1></Protected>);
    expect(await screen.findByRole('heading', { name: 'Private records' })).toBeInTheDocument();
  });

  it('does not mistake an unavailable API for a logged-out session', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ detail: 'Unavailable' }, 503)));
    renderWithApp(<Protected><p>Private records</p></Protected>);
    expect(await screen.findByRole('alert')).toHaveTextContent('Your session could not be checked');
    expect(screen.queryByText('Private records')).not.toBeInTheDocument();
  });

  it('clears private cached data after confirmed logout', async () => {
    document.cookie = 'csrftoken=token; path=/';
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(['private-records'], [{ summary: 'private' }]);
    vi.stubGlobal('fetch', vi.fn(async (url: string) => url.endsWith('/me/') ? json(patient) : json(null, 204)));
    renderWithApp(<LogoutButton />, '/', client);
    await userEvent.setup().click(screen.getByRole('button', { name: 'Log out' }));
    await waitFor(() => expect(client.getQueryData(['private-records'])).toBeUndefined());
    expect(client.getQueryData(['me'])).toBeNull();
  });

  it('keeps account data when logout fails and shows the failure', async () => {
    document.cookie = 'csrftoken=token; path=/';
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(['private-records'], ['private']);
    vi.stubGlobal('fetch', vi.fn(async (url: string) => url.endsWith('/me/') ? json(patient) : json({ detail: 'Logout failed' }, 503)));
    renderWithApp(<LogoutButton />, '/', client);
    await userEvent.setup().click(screen.getByRole('button', { name: 'Log out' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Logout failed');
    expect(client.getQueryData(['private-records'])).toEqual(['private']);
  });
});

function LanguageSwitch() { const { toggle } = useI18n(); return <button onClick={toggle}>বাংলা</button>; }

it('translates primary authentication fields and actions into Bangla', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url.endsWith('/csrf/') ? json({ csrfToken: 'token', email_verification_required: true }) : json({}, 403)));
  renderWithApp(<><LanguageSwitch /><Auth /></>, '/register');
  await userEvent.setup().click(screen.getByRole('button', { name: 'বাংলা' }));
  expect(screen.getByLabelText(/ইমেইল ঠিকানা/)).toBeInTheDocument();
  expect(screen.getByLabelText(/পূর্ণ নাম/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'অ্যাকাউন্ট খুলুন' })).toBeInTheDocument();
  expect(document.documentElement.lang).toBe('bn');
});

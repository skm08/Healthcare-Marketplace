import { fireEvent, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import Profile from './Profile';
import { Protected } from '../auth/context';
import { json, patient, renderWithApp } from '../../test/render';

describe('account profile', () => {
  it('updates only editable fields and sends null for a cleared birth date', async () => {
    document.cookie = 'csrftoken=token; path=/';
    const fetcher = vi.fn(async (url: string, init?: RequestInit) => url.endsWith('/districts/') ? json({ districts: ['Dhaka', 'Khulna'] }) : init?.method === 'PATCH' ? json(patient) : json(patient));
    vi.stubGlobal('fetch', fetcher);
    renderWithApp(<Protected><Profile /></Protected>);
    await screen.findByDisplayValue(patient.full_name);
    fireEvent.change(screen.getByLabelText(/Full name/), { target: { value: 'Updated Patient' } });
    fireEvent.change(screen.getByLabelText('Gender'), { target: { value: 'undisclosed' } });
    fireEvent.click(screen.getAllByRole('button', { name: 'Save changes' })[0]);
    await waitFor(() => expect(fetcher.mock.calls.some(([, init]) => init?.method === 'PATCH')).toBe(true));
    const body = JSON.parse(String(fetcher.mock.calls.find(([, init]) => init?.method === 'PATCH')?.[1]?.body));
    expect(body.full_name).toBe('Updated Patient');
    expect(body.gender).toBe('undisclosed');
    expect(body.date_of_birth).toBeNull();
    expect(body).not.toHaveProperty('role');
    expect(body).not.toHaveProperty('email_verified');
    expect(body).not.toHaveProperty('avatar');
  });

  it('submits a password change using the documented endpoint and fields', async () => {
    document.cookie = 'csrftoken=token; path=/';
    const fetcher = vi.fn(async (url: string) => url.endsWith('/districts/') ? json({ districts: ['Dhaka'] }) : url.endsWith('/password-change/') ? json(null, 204) : json(patient));
    vi.stubGlobal('fetch', fetcher);
    renderWithApp(<Protected><Profile /></Protected>);
    await screen.findByDisplayValue(patient.full_name);
    fireEvent.change(screen.getByLabelText(/Current password/), { target: { value: 'old-password-12' } });
    fireEvent.change(screen.getByLabelText(/New password/), { target: { value: 'new-password-12' } });
    fireEvent.click(screen.getAllByRole('button', { name: 'Save changes' })[1]);
    await waitFor(() => expect(fetcher.mock.calls.some(([url]) => url.endsWith('/password-change/'))).toBe(true));
  });
});

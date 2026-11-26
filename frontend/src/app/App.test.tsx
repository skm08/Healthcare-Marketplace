import { screen, within } from '@testing-library/react';
import { QueryClient } from '@tanstack/react-query';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { json, patient, renderWithApp } from '../test/render';

beforeEach(() => vi.spyOn(window, 'scrollTo').mockImplementation(() => {}));

async function renderRole(role: 'patient' | 'doctor' | 'center') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  client.setQueryData(['me'], { ...patient, role, full_name: 'Fictional Account' });
  vi.stubGlobal('fetch', vi.fn(async (input: string) => {
    if (input.endsWith('/dashboard/')) return json({});
    if (input.endsWith('/appointments/')) return json({ count: 0, next: null, previous: null, results: [] });
    return json({ count: 0, next: null, previous: null, results: [] });
  }));
  renderWithApp(<App/>, '/dashboard', client);
  return within(await screen.findByRole('navigation', { name: 'Account navigation' }));
}

describe('role-specific account navigation', () => {
  it('shows patient services without provider management', async () => {
    const nav = await renderRole('patient');
    expect(nav.getByRole('link', { name: 'Medical history' })).toBeInTheDocument();
    expect(nav.getByRole('link', { name: 'Diagnostic bookings' })).toBeInTheDocument();
    expect(nav.queryByRole('link', { name: 'Provider workspace' })).not.toBeInTheDocument();
  });

  it('shows doctor work tools and omits diagnostic-center booking navigation', async () => {
    const nav = await renderRole('doctor');
    expect(nav.getByRole('link', { name: 'Provider workspace' })).toBeInTheDocument();
    expect(nav.getByRole('link', { name: 'Medical history' })).toBeInTheDocument();
    expect(nav.queryByRole('link', { name: 'Diagnostic bookings' })).not.toBeInTheDocument();
  });

  it('keeps clinical history and doctor appointments off the center navigation', async () => {
    const nav = await renderRole('center');
    expect(nav.getByRole('link', { name: 'Diagnostic bookings' })).toBeInTheDocument();
    expect(nav.getByRole('link', { name: 'Provider workspace' })).toBeInTheDocument();
    expect(nav.queryByRole('link', { name: 'Medical history' })).not.toBeInTheDocument();
    expect(nav.queryByRole('link', { name: 'Appointments' })).not.toBeInTheDocument();
  });
});

it('keeps protected deep links routed through the existing login flow', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => json({ detail: 'Authentication required' }, 403)));
  renderWithApp(<App/>, '/records?appointment=9');
  expect(await screen.findByLabelText(/Email address/)).toBeInTheDocument();
});

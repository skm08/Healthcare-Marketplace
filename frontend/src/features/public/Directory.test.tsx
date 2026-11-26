import { fireEvent, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import Directory from './Directory';
import { json, renderWithApp } from '../../test/render';

describe('provider directory redesign', () => {
  it('asks the API for verified providers and renders real rating metadata', async () => {
    const fetcher = vi.fn(async (input: string) => {
      if (input.endsWith('/auth/me/')) return json({ detail: 'Authentication required' }, 403);
      if (input.endsWith('/districts/')) return json({ districts: ['Dhaka', 'Sylhet'] });
      if (input.includes('/providers/')) return json({
        count: 1, next: null, previous: null, results: [{ id: 8, user: 12, name: 'Dr. Example', role: 'doctor', verification: 'approved', title: 'Consultant', specialty: 'Cardiology', district: 'Dhaka', address: '', avatar: null, average_rating: 4.5, review_count: 2 }],
      });
      return json([]);
    });
    vi.stubGlobal('fetch', fetcher);

    renderWithApp(<Directory kind="doctor"/>, '/doctors');

    expect(await screen.findByRole('link', { name: 'Dr. Example' })).toBeInTheDocument();
    expect(screen.getByText('4.5')).toBeInTheDocument();
    await waitFor(() => expect(fetcher.mock.calls.some(([url]) => url.includes('verified=true'))).toBe(true));
  });

  it('provides a keyboard-operable filter disclosure and keeps query filters in the URL', async () => {
    const fetcher = vi.fn(async (input: string) => {
      if (input.endsWith('/auth/me/')) return json({ detail: 'Authentication required' }, 403);
      if (input.endsWith('/districts/')) return json({ districts: ['Dhaka', 'Sylhet'] });
      if (input.includes('/providers/')) return json({ count: 0, next: null, previous: null, results: [] });
      return json([]);
    });
    vi.stubGlobal('fetch', fetcher);
    renderWithApp(<Directory kind="doctor"/>, '/doctors');

    fireEvent.click(screen.getByRole('button', { name: 'Filters' }));
    expect(screen.getByRole('button', { name: 'Filters' })).toHaveAttribute('aria-expanded', 'true');
    await screen.findByRole('option', { name: 'Dhaka' });
    fireEvent.change(screen.getByLabelText('District'), { target: { value: 'Dhaka' } });
    fireEvent.click(screen.getByRole('button', { name: /apply filters/i }));

    await waitFor(() => expect(fetcher.mock.calls.some(([url]) => url.includes('district=Dhaka') && url.includes('verified=true'))).toBe(true));
  });
});

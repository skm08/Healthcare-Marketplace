import { fireEvent, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import TestsDirectory from './TestsDirectory';
import { json, renderWithApp } from '../../test/render';

describe('diagnostic test catalog', () => {
  it('shows published test details from the API and searches through the supported endpoint', async () => {
    const fetcher = vi.fn(async (input: string) => {
      if (input.endsWith('/auth/me/')) return json({ detail: 'Authentication required' }, 403);
      if (input.includes('/providers/')) return json({ count: 1, next: null, previous: null, results: [{ id: 7, user: 70, name: 'Example Diagnostic Centre', role: 'center', verification: 'approved', district: 'Dhaka' }] });
      if (input.includes('/tests/')) return json({ count: 1, next: null, previous: null, results: [{ id: 3, provider: 7, name: 'Complete Blood Count', category: 'Hematology', price: '850.00', turnaround_hours: 24, preparation: 'No preparation needed.', available: true }] });
      return json([]);
    });
    vi.stubGlobal('fetch', fetcher);
    renderWithApp(<TestsDirectory/>, '/tests');

    expect(await screen.findByRole('heading', { name: 'Complete Blood Count' })).toBeInTheDocument();
    expect(screen.getByText('Example Diagnostic Centre')).toBeInTheDocument();
    expect(screen.getByText(/24 hours/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Test name or category/), { target: { value: 'thyroid' } });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    await waitFor(() => expect(fetcher.mock.calls.some(([url]) => url.includes('search=thyroid'))).toBe(true));
    expect(await screen.findByRole('link', { name: /View center and book/ })).toHaveAttribute('href', '/centers/7');
  });
});

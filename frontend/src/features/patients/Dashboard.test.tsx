import { screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import Dashboard from './Dashboard';
import { json, patient, renderWithApp } from '../../test/render';

function setup(role: 'patient' | 'doctor' | 'center') {
  vi.stubGlobal('fetch', vi.fn(async (input: string) => {
    if (input.endsWith('/auth/me/')) return json({ ...patient, role, full_name: 'Fictional Account' });
    if (input.endsWith('/dashboard/')) return json({
      appointments: { requested: 3, confirmed: 2 },
      diagnostic_bookings: { requested: 4, confirmed: 2, completed: 1 },
      completed_consultations: 8,
      unique_patients: 6,
      completed_tests: 5,
      upcoming_appointments: 2,
      active_chambers: 1,
      active_tests: 7,
      unread_messages: 2,
      waiting: 1,
      average_rating: 4.5,
    });
    return json({ count: 0, next: null, previous: null, results: [] });
  }));
  renderWithApp(<Dashboard/>, '/dashboard');
}

describe('role-aware marketplace dashboard', () => {
  it('shows care-focused actions and patient appointment counts', async () => {
    setup('patient');
    expect(await screen.findByRole('heading', { name: 'Welcome, Fictional.' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Browse diagnostic tests/ })).toHaveAttribute('href', '/tests');
    expect(screen.getByRole('link', { name: /Medical history/ })).toHaveAttribute('href', '/records');
    expect(within(screen.getByText('Queue status').parentElement!).getByText('1')).toBeInTheDocument();
    expect(within(screen.getByText('Pending appointment requests').parentElement!).getByText('3')).toBeInTheDocument();
  });

  it('shows doctor activity from consultation and unique-patient totals', async () => {
    setup('doctor');
    expect(await screen.findByRole('heading', { name: 'Your practice at a glance' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Manage chambers and availability/ })).toHaveAttribute('href', '/manage');
    expect(within(screen.getByText('Unique patients').parentElement!).getByText('6')).toBeInTheDocument();
    expect(screen.getByText('4.5 / 5').parentElement).toHaveTextContent('Average approved patient rating:');
  });

  it('shows center test and booking operations without doctor-only counts', async () => {
    setup('center');
    expect(await screen.findByRole('heading', { name: 'Your center at a glance' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Review diagnostic bookings/ })).toHaveAttribute('href', '/bookings');
    expect(within(screen.getByText('Completed tests').parentElement!).getByText('5')).toBeInTheDocument();
    expect(screen.queryByText('Unique patients')).not.toBeInTheDocument();
  });
});

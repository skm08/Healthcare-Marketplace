import { render } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import type { ReactNode } from 'react';
import { LanguageProvider } from '../i18n';
import { AuthProvider } from '../features/auth/context';

export function renderWithApp(children: ReactNode, path = '/', client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })) {
  const rendered = render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><LanguageProvider><AuthProvider>{children}</AuthProvider></LanguageProvider></MemoryRouter></QueryClientProvider>);
  return { ...rendered, client };
}

export function json(body: unknown, status = 200) {
  return new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

export const patient = { id: 1, email: 'patient@example.test', full_name: 'Fictional Patient', role: 'patient', phone: '+8801712345678', district: 'Dhaka', address: '', date_of_birth: null, gender: 'undisclosed', avatar: null, email_verified: false };

import { createContext, useContext } from 'react';
import type { ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Navigate, useLocation } from 'react-router-dom';
import { api, ApiError, send } from '../../api/client';
import { useI18n } from '../../i18n';
import type { User } from '../../types';

interface Authentication {
  user: User | null;
  loading: boolean;
  error: Error | null;
  refresh: () => Promise<void>;
  logout: () => Promise<void>;
}

const Context = createContext<Authentication>({
  user: null, loading: true, error: null, refresh: async () => {}, logout: async () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try { return await api<User>('auth/me/'); }
      catch (error) {
        if (error instanceof ApiError && [401, 403].includes(error.status)) return null;
        throw error;
      }
    },
    retry: false,
    staleTime: 60000,
  });
  return <Context.Provider value={{
    user: query.data ?? null, loading: query.isLoading, error: query.error,
    refresh: async () => { await client.invalidateQueries({ queryKey: ['me'] }); },
    logout: async () => {
      await send('auth/logout/');
      await client.cancelQueries();
      client.clear();
      client.setQueryData(['me'], null);
    },
  }}>{children}</Context.Provider>;
}

export const useAuth = () => useContext(Context);

export function Protected({ children }: { children: ReactNode }) {
  const { user, loading, error, refresh } = useAuth();
  const { t } = useI18n();
  const location = useLocation();
  if (loading) return <p role="status">{t('loading')}</p>;
  if (error) return <div className="notice error" role="alert">{t('sessionUnavailable')} <button className="button secondary small" onClick={() => void refresh()}>{t('retry')}</button></div>;
  if (!user) return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />;
  return children;
}

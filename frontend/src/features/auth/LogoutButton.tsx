import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from './context';
import { useI18n } from '../../i18n';

export default function LogoutButton() {
  const { logout } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  return <div>
    <button className="button small secondary" disabled={busy} onClick={async () => {
      setBusy(true); setError('');
      try { await logout(); navigate('/', { replace: true }); }
      catch (e) { setError(e instanceof Error ? e.message : t('sessionUnavailable')); }
      finally { setBusy(false); }
    }}>{busy ? t('loading') : t('logout')}</button>
    {error && <span role="alert" className="logout-error">{error}</span>}
  </div>;
}

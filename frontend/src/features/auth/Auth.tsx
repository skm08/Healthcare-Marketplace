import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck } from 'lucide-react';
import { bootstrapCsrf, send } from '../../api/client';
import { Form } from '../../components/Form';
import type { Field } from '../../components/Form';
import { ErrorNotice, Success } from '../../components/ui';
import { useAuth } from './context';
import { useI18n } from '../../i18n';

export function safeReturnPath(value: unknown): string {
  return typeof value === 'string' && value.startsWith('/') && !value.startsWith('//') && !value.includes('\\')
    ? value : '/dashboard';
}

export default function Auth() {
  const { t } = useI18n();
  const location = useLocation();
  const navigate = useNavigate();
  const { refresh } = useAuth();
  const client = useQueryClient();
  const params = useParams();
  const [search] = useSearchParams();
  const [notice, setNotice] = useState('');
  const [verified, setVerified] = useState(false);
  const configuration = useQuery({ queryKey: ['auth-configuration'], queryFn: bootstrapCsrf, staleTime: 60000 });
  const register = location.pathname === '/register';
  const reset = location.pathname === '/password-reset';
  const confirm = location.pathname === '/reset-password' || location.pathname.startsWith('/reset/');
  const verify = location.pathname === '/verify-email';
  const resend = location.pathname === '/resend-verification';
  const token = search.get('token') || params.token;
  const uid = search.get('uid') || params.uid;
  const invalidLink = (confirm && (!uid || !token)) || (verify && !token);
  const title = register ? t('register') : verify ? t('verifyEmail') : resend ? t('resendVerification') : reset || confirm ? t('reset') : t('login');
  const fields: Field[] = verify ? [] : confirm ? [
    { name: 'new_password', label: t('newPassword'), type: 'password', required: true, autoComplete: 'new-password', minLength: 10, help: t('passwordHelp') },
  ] : [
    { name: 'email', label: t('email'), type: 'email', required: true, autoComplete: 'email' },
    ...(!reset && !resend ? [{ name: 'password', label: t('password'), type: 'password', required: true, autoComplete: register ? 'new-password' : 'current-password', ...(register ? { minLength: 10, help: t('passwordHelp') } : {}) }] : []),
  ];
  if (register) fields.push(
    { name: 'full_name', label: t('full_name'), required: true, autoComplete: 'name' },
    { name: 'phone', label: t('phone'), type: 'tel', required: true, autoComplete: 'tel', help: t('phoneHelp') },
    { name: 'role', label: t('role'), required: true, options: ['patient', 'doctor', 'center'].map(value => ({ value, label: t(value as 'patient' | 'doctor' | 'center') })) },
  );
  return <div className="container auth-layout">
    <aside className="auth-aside"><span className="eyebrow">{t('authEyebrow')}</span><h1>{t('authHeadline')}</h1><p>{t('authDescription')}</p><div className="trust-line"><ShieldCheck />{t('privateRecords')}</div></aside>
    <section className="card auth-card"><h2>{title}</h2>
      <p>{register ? t('freeAccount') : reset || resend ? t('recoveryDescription') : verify ? t('verificationDescription') : confirm ? t('choosePassword') : t('welcomeBack')}</p>
      {register && configuration.data?.email_verification_required && <p>{t('verificationRequired')}</p>}
      <ErrorNotice error={configuration.error || (invalidLink ? t('invalidRecoveryLink') : null)} />
      {(notice || location.state?.registered) && <Success>{notice || t('registrationSuccess')}</Success>}
      {!invalidLink && !verified && <Form key={location.pathname} fields={fields} submitLabel={title} showSuccess={false} onSubmit={async values => {
        setNotice('');
        if (verify) {
          await send('auth/verify-email/', { token });
          setVerified(true);
          setNotice(t('verificationSuccess'));
        } else if (resend || reset) {
          await send(`auth/${resend ? 'resend-verification' : 'password-reset'}/`, values);
          setNotice(t('recoverySent'));
        } else if (confirm) {
          await send('auth/password-reset-confirm/', { ...values, uid, token });
          setVerified(true);
          setNotice(t('passwordResetSuccess'));
        } else if (register) {
          await send('auth/register/', values);
          navigate('/login', { replace: true, state: { registered: true } });
        } else {
          await send('auth/login/', values);
          await client.cancelQueries();
          client.removeQueries({ predicate: query => !['me', 'auth-configuration'].includes(String(query.queryKey[0])) });
          await refresh();
          navigate(safeReturnPath(location.state?.from), { replace: true });
        }
      }} />}
      <div className="auth-links"><Link to={register || reset || resend || verify || confirm ? '/login' : '/register'}>{register || reset || resend || verify || confirm ? t('login') : t('register')}</Link>{!reset && !confirm && !verify && !resend && <Link to="/password-reset">{t('forgot')}</Link>}</div>
      {!register && <p className="small"><Link className="text-link" to="/resend-verification">{t('resendVerification')}</Link></p>}
    </section>
  </div>;
}


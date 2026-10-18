import { useQuery } from '@tanstack/react-query';
import { api, send } from '../../api/client';
import { Form } from '../../components/Form';
import { Heading, QueryState } from '../../components/ui';
import { useAuth } from '../auth/context';
import { useI18n } from '../../i18n';

export default function Profile() {
  const { user, refresh } = useAuth();
  const { t } = useI18n();
  const districts = useQuery({ queryKey: ['districts'], queryFn: () => api<{ districts: string[] }>('districts/'), staleTime: Infinity });
  return <div className="container section narrow">
    <Heading title={t('profile')}>{t('profileDescription')}</Heading>
    <section className="card"><QueryState query={districts}><Form initial={user as unknown as Record<string, unknown>} fields={[
      { name: 'full_name', label: t('full_name'), required: true, autoComplete: 'name' },
      { name: 'phone', label: t('phone'), type: 'tel', required: true, autoComplete: 'tel', help: t('phoneHelp') },
      { name: 'district', label: t('district'), options: districts.data?.districts.map(d => ({ value: d, label: d })) },
      { name: 'address', label: t('address'), autoComplete: 'street-address' },
      { name: 'date_of_birth', label: t('dateOfBirth'), type: 'date', autoComplete: 'bday' },
      { name: 'gender', label: t('gender'), options: ['female', 'male', 'other', 'undisclosed'].map(value => ({ value, label: t(value as 'female' | 'male' | 'other' | 'undisclosed') })) },
      { name: 'avatar', label: t('profilePhoto'), type: 'file', accept: 'image/png,image/jpeg,image/webp' },
    ]} onSubmit={async (values, form) => {
      const avatar = form.get('avatar');
      if (avatar instanceof File && avatar.size > 0) {
        await send('auth/me/', form, 'PATCH');
      } else {
        const { avatar: omitted, ...profile } = values;
        void omitted;
        await send('auth/me/', { ...profile, date_of_birth: profile.date_of_birth || null }, 'PATCH');
      }
      await refresh();
    }} /></QueryState></section>
    <section className="card"><h2>{t('changePassword')}</h2><Form fields={[
      { name: 'old_password', label: t('currentPassword'), type: 'password', required: true, autoComplete: 'current-password' },
      { name: 'new_password', label: t('newPassword'), type: 'password', required: true, autoComplete: 'new-password', minLength: 10, help: t('passwordHelp') },
    ]} onSubmit={values => send('auth/password-change/', values)} /></section>
  </div>;
}

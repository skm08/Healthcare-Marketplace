import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ArrowUpRight, CalendarDays, CheckCircle2, Clock3, FlaskConical, MessageCircle, Stethoscope, Users } from 'lucide-react';
import { api, list } from '../../api/client';
import type { Page, Row } from '../../types';
import { Badge, Empty, Heading, QueryState } from '../../components/ui';
import { useAuth } from '../auth/context';
import { useI18n } from '../../i18n';
import { dateTime, human } from '../../utils/format';

type DashboardStats = {
  appointments?: Record<string, number>;
  diagnostic_bookings?: Record<string, number>;
  completed_consultations?: number;
  unique_patients?: number;
  completed_tests?: number;
  upcoming_appointments?: number;
  active_chambers?: number;
  active_tests?: number;
  post_count?: number;
  unread_messages?: number;
  average_rating?: number | null;
  waiting?: number;
};

function count(value: unknown) { return typeof value === 'number' && Number.isFinite(value) ? value : 0; }
function statusCount(statuses: Record<string, number> | undefined, status: string) { return count(statuses?.[status]); }

export default function Dashboard() {
  const { user } = useAuth();
  const { t } = useI18n();
  const role = user?.role || 'patient';
  const isPatient = role === 'patient';
  const isDoctor = role === 'doctor';
  const query = useQuery({ queryKey: ['dashboard'], queryFn: () => api<DashboardStats>('dashboard/') });
  const activity = useQuery({ queryKey: ['dashboard-activity', role], queryFn: () => api<Page<Row>>(role === 'center' ? 'diagnostic-bookings/' : 'appointments/') });
  const data = query.data;
  const upcoming = isPatient ? count(data?.upcoming_appointments) : isDoctor ? count(data?.upcoming_appointments) : statusCount(data?.diagnostic_bookings, 'confirmed');
  const title = isPatient ? `Welcome, ${user?.full_name.split(' ')[0] || 'there'}.` : isDoctor ? 'Your practice at a glance' : 'Your center at a glance';
  const subtitle = isPatient ? 'Your upcoming care, bookings, and helpful next steps.' : isDoctor ? 'A clear view of your appointments, patients, and practice activity.' : 'A clear view of your services, bookings, and center activity.';

  const metrics = isPatient ? [
    { label: 'Upcoming appointments', value: upcoming, icon: CalendarDays },
    { label: 'Pending appointment requests', value: statusCount(data?.appointments, 'requested'), icon: Clock3 },
    { label: 'Diagnostic bookings', value: Object.values(data?.diagnostic_bookings || {}).reduce((sum, value) => sum + count(value), 0), icon: FlaskConical },
    { label: t('queues'), value: count(data?.waiting), icon: Users },
    { label: 'Unread messages', value: count(data?.unread_messages), icon: MessageCircle },
  ] : isDoctor ? [
    { label: 'Pending requests', value: statusCount(data?.appointments, 'requested'), icon: Clock3 },
    { label: 'Upcoming appointments', value: upcoming, icon: CalendarDays },
    { label: 'Completed consultations', value: count(data?.completed_consultations), icon: CheckCircle2 },
    { label: 'Unique patients', value: count(data?.unique_patients), icon: Users },
    { label: 'Active chambers', value: count(data?.active_chambers), icon: Stethoscope },
    { label: 'Unread messages', value: count(data?.unread_messages), icon: MessageCircle },
  ] : [
    { label: 'Pending bookings', value: statusCount(data?.diagnostic_bookings, 'requested'), icon: Clock3 },
    { label: 'Confirmed bookings', value: upcoming, icon: CalendarDays },
    { label: 'Completed tests', value: count(data?.completed_tests), icon: CheckCircle2 },
    { label: 'Active listed tests', value: count(data?.active_tests), icon: FlaskConical },
    { label: 'Patients waiting', value: count(data?.waiting), icon: Users },
    { label: 'Unread messages', value: count(data?.unread_messages), icon: MessageCircle },
  ];

  const actions = isPatient ? [
    { to: '/doctors', label: 'Find a doctor', icon: Stethoscope },
    { to: '/tests', label: 'Browse diagnostic tests', icon: FlaskConical },
    { to: '/appointments', label: 'View appointments', icon: CalendarDays },
    { to: '/records', label: t('records'), icon: CheckCircle2 },
    { to: '/messages', label: t('messages'), icon: MessageCircle },
  ] : isDoctor ? [
    { to: '/appointments', label: 'Review appointment requests', icon: CalendarDays },
    { to: '/manage', label: 'Manage chambers and availability', icon: Stethoscope },
    { to: '/queues', label: 'Manage today’s queue', icon: Clock3 },
    { to: '/messages', label: t('messages'), icon: MessageCircle },
  ] : [
    { to: '/bookings', label: 'Review diagnostic bookings', icon: CalendarDays },
    { to: '/manage', label: 'Manage tests and center profile', icon: FlaskConical },
    { to: '/queues', label: 'Manage today’s queue', icon: Clock3 },
    { to: '/messages', label: t('messages'), icon: MessageCircle },
  ];

  return <div className="container section dashboard-page">
    <div className="dashboard-intro"><div><span className="eyebrow">{isPatient ? 'YOUR CARE AT A GLANCE' : isDoctor ? 'DOCTOR WORKSPACE' : 'DIAGNOSTIC WORKSPACE'}</span><Heading title={title}>{subtitle}</Heading></div><Link className="button secondary" to="/profile">{t('profile')} <ArrowUpRight size={16}/></Link></div>
    <QueryState query={query}><div className={`dashboard-stat-grid ${isPatient ? 'patient-stats' : ''}`}>{metrics.map(metric => { const Icon = metric.icon; return <article className="card dashboard-stat" key={metric.label}><span className="dashboard-stat-icon"><Icon size={19}/></span><div><small>{metric.label}</small><strong>{metric.value.toLocaleString()}</strong></div></article>; })}</div></QueryState>
    <div className="dashboard-lower-grid">
      <section className="card dashboard-panel"><div className="dashboard-panel-heading"><div><span className="eyebrow">{isPatient ? 'YOUR NEXT STEPS' : 'WORKSPACE SHORTCUTS'}</span><h2>{isPatient ? 'Plan your care' : 'Quick actions'}</h2></div></div><div className="dashboard-action-grid">{actions.map(action => { const Icon = action.icon; return <Link className="dashboard-action" key={action.to} to={action.to}><span className="dashboard-action-icon"><Icon size={19}/></span><strong>{action.label}</strong><ArrowUpRight size={17}/></Link>; })}</div></section>
      <section className="card dashboard-panel"><div className="dashboard-panel-heading"><div><span className="eyebrow">{isPatient ? 'RECENT CARE' : 'RECENT ACTIVITY'}</span><h2>{isPatient ? 'Appointment activity' : role === 'center' ? 'Diagnostic bookings' : 'Appointments'}</h2></div><Link className="text-link" to={role === 'center' ? '/bookings' : '/appointments'}>View all</Link></div><QueryState query={activity}>{list(activity.data).length ? <div className="dashboard-activity-list">{list(activity.data).slice(0, 5).map(item => <div key={item.id} className="dashboard-activity-row"><span className="activity-mark"><CalendarDays size={16}/></span><div className="dashboard-activity-main"><strong>{role === 'center' ? String(item.test_name || item.test || `Booking #${item.id}`) : `Appointment #${item.id}`}</strong><small>{dateTime(item.starts_at || item.preferred_at || item.created_at)}</small></div><Badge status={String(item.status || '')}/></div>)}</div> : <Empty title={isPatient ? 'No appointments to show' : 'No recent activity'}>{isPatient ? 'Requests you make with providers will appear here.' : 'New platform bookings will appear here.'}</Empty>}</QueryState></section>
    </div>
    {isDoctor && data?.average_rating !== null && data?.average_rating !== undefined && <p className="dashboard-rating-note">Average approved patient rating: <strong>{count(data.average_rating).toFixed(1)} / 5</strong></p>}
    {!isPatient && <p className="small muted dashboard-data-note">{human(role)} dashboard values reflect records stored on the platform.</p>}
  </div>;
}

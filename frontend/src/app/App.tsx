import { lazy, Suspense, useEffect, useState } from 'react';
import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom';
import {
  Activity, ArrowUpRight, CalendarDays, ClipboardList, FileHeart, LayoutDashboard,
  Menu, MessageCircle, Search, Settings2, Stethoscope, TestTubes, UserRound, UsersRound, X,
} from 'lucide-react';
import LogoutButton from '../features/auth/LogoutButton';
import { useAuth, Protected } from '../features/auth/context';
import { useI18n } from '../i18n';

const Home = lazy(() => import('../features/public/Home'));
const Directory = lazy(() => import('../features/public/Directory'));
const TestsDirectory = lazy(() => import('../features/public/TestsDirectory'));
const Detail = lazy(() => import('../features/public/Detail'));
const Auth = lazy(() => import('../features/auth/Auth'));
const Dashboard = lazy(() => import('../features/patients/Dashboard'));
const Profile = lazy(() => import('../features/patients/Profile'));
const Visits = lazy(() => import('../features/appointments/Visits'));
const Queues = lazy(() => import('../features/queues/Queues'));
const Messages = lazy(() => import('../features/messaging/Messages'));
const Records = lazy(() => import('../features/patients/Records'));
const Manage = lazy(() => import('../features/doctors/Manage'));
const Feed = lazy(() => import('../features/content/Feed'));
const Info = lazy(() => import('../features/public/Info'));

const paths = {
  patient: [
    { to: '/dashboard', label: 'dashboard', icon: LayoutDashboard },
    { to: '/doctors', label: 'doctors', icon: Search },
    { to: '/appointments', label: 'appointments', icon: CalendarDays },
    { to: '/bookings', label: 'bookings', icon: TestTubes },
    { to: '/queues', label: 'queues', icon: ClipboardList },
    { to: '/records', label: 'records', icon: FileHeart },
    { to: '/messages', label: 'messages', icon: MessageCircle },
    { to: '/feed', label: 'feed', icon: UsersRound },
    { to: '/profile', label: 'profile', icon: UserRound },
  ],
  doctor: [
    { to: '/dashboard', label: 'dashboard', icon: LayoutDashboard },
    { to: '/appointments', label: 'appointments', icon: CalendarDays },
    { to: '/queues', label: 'queues', icon: ClipboardList },
    { to: '/records', label: 'records', icon: FileHeart },
    { to: '/messages', label: 'messages', icon: MessageCircle },
    { to: '/feed', label: 'feed', icon: UsersRound },
    { to: '/manage', label: 'manage', icon: Settings2 },
    { to: '/profile', label: 'profile', icon: UserRound },
  ],
  center: [
    { to: '/dashboard', label: 'dashboard', icon: LayoutDashboard },
    { to: '/bookings', label: 'bookings', icon: TestTubes },
    { to: '/queues', label: 'queues', icon: ClipboardList },
    { to: '/messages', label: 'messages', icon: MessageCircle },
    { to: '/manage', label: 'manage', icon: Settings2 },
    { to: '/profile', label: 'profile', icon: UserRound },
  ],
} as const;

function AccountNavigation({ role }: { role: 'patient' | 'doctor' | 'center' }) {
  const { t } = useI18n();
  return <nav className="workspace-sidebar" aria-label="Account navigation">
    <span className="sidebar-label">{t('yourCare')}</span>
    {paths[role].map(({ to, label, icon: Icon }) => <NavLink end={to === '/dashboard'} key={to} to={to}>
      <Icon size={18} aria-hidden="true"/><span>{t(label)}</span>
    </NavLink>)}
    <div className="sidebar-help"><Stethoscope size={18}/><strong>{t('needCare')}</strong><span>{t('findProviderHelp')}</span><Link to="/doctors">{t('exploreCare')} <ArrowUpRight size={15}/></Link></div>
  </nav>;
}

export default function App() {
  const { user } = useAuth();
  const { t, toggle, lang } = useI18n();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const workspacePaths = ['/dashboard', '/profile', '/appointments', '/bookings', '/queues', '/messages', '/records', '/manage'];
  const workspace = workspacePaths.some(path => location.pathname === path);
  useEffect(() => {
    window.scrollTo(0, 0);
    const page = location.pathname === '/' ? 'Care, closer to you' : location.pathname.split('/')[1].replaceAll('-', ' ');
    document.title = `${page} · Shustho`;
    setOpen(false);
  }, [location.pathname]);
  const protect = (node: React.ReactNode, roles?: readonly ('patient' | 'doctor' | 'center')[]) => <Protected>{roles && user && !roles.includes(user.role) ? <Navigate to="/dashboard" replace/> : node}</Protected>;

  return <>
    <a className="skip-link" href="#main">{t('skipContent')}</a>
    <div className="topbar"><span>{t('topMessage')}</span><span>{t('noFees')}</span></div>
    <header className="header">
      <Link className="brand" to="/" aria-label="Shustho home"><span className="brand-mark"><Activity size={21}/></span><span>shustho<span className="brand-dot">.</span></span></Link>
      <button className="menu-toggle" aria-label={open ? t('closeMenu') : t('openMenu')} aria-expanded={open} aria-controls="primary-navigation" onClick={() => setOpen(!open)}>{open ? <X/> : <Menu/>}</button>
      <nav id="primary-navigation" aria-label={t('mainNavigation')} className={open ? 'nav open' : 'nav'} onClick={() => setOpen(false)}>
        <NavLink to="/doctors">{t('doctors')}</NavLink><NavLink to="/centers">{t('centers')}</NavLink><NavLink to="/feed">{t('feed')}</NavLink>
        {user && <NavLink to="/dashboard">{t('dashboard')}</NavLink>}
      </nav>
      <div className="header-actions"><button className="language" onClick={toggle} aria-label={lang === 'en' ? 'Switch language to Bangla' : 'Switch language to English'}>{lang === 'en' ? 'বাংলা' : 'English'}</button>{user ? <><span className="header-user"><span className="avatar small">{user.full_name[0]}</span><span>{user.full_name.split(' ')[0]}</span></span><LogoutButton/></> : <Link className="button small" to="/login">{t('login')} <ArrowUpRight size={15}/></Link>}</div>
    </header>
    <main id="main" className={workspace ? 'main-workspace' : ''}>
      <Suspense fallback={<div className="container skeleton" role="status">{t('loading')}</div>}>
        {workspace ? <div className={user ? 'workspace-frame' : 'workspace-frame workspace-anonymous'}>{user && <AccountNavigation role={user.role}/>}<div className="workspace-content"><Routes>
          <Route path="/dashboard" element={protect(<Dashboard/>)} /><Route path="/profile" element={protect(<Profile/>)} />
          <Route path="/appointments" element={protect(<Visits kind="appointments"/>, ['patient','doctor'])} /><Route path="/bookings" element={protect(<Visits kind="diagnostic-bookings"/>, ['patient','center'])} />
          <Route path="/queues" element={protect(<Queues/>)} /><Route path="/messages" element={protect(<Messages/>)} />
          <Route path="/records" element={protect(<Records/>, ['patient','doctor'])} /><Route path="/manage" element={protect(<Manage/>, ['doctor','center'])} />
        </Routes></div></div> : <Routes>
          <Route path="/" element={<Home/>}/><Route path="/doctors" element={<Directory kind="doctor"/>}/><Route path="/centers" element={<Directory kind="center"/>}/>
          <Route path="/doctors/:id" element={<Detail/>}/><Route path="/centers/:id" element={<Detail/>}/><Route path="/tests" element={<TestsDirectory/>}/>
          <Route path="/feed" element={<Feed/>}/>{['login','register','password-reset','reset-password','verify-email','resend-verification','reset/:uid/:token'].map(path=><Route key={path} path={`/${path}`} element={<Auth key={location.pathname}/>}/>)}
          {['about','contact','privacy','terms'].map(path=><Route key={path} path={`/${path}`} element={<Info page={path}/>}/>)}
          <Route path="*" element={<div className="container section"><h1>{t('pageNotFound')}</h1><Link to="/" className="text-link">{t('returnHome')}</Link></div>}/>
        </Routes>}
      </Suspense>
    </main>
    <footer><div className="container footer-inner"><div className="footer-brand"><Link className="brand" to="/">shustho<span className="brand-dot">.</span></Link><p>{t('footerDescription')}</p><small>{t('emergencyDisclaimer')}</small></div><div className="footer-links"><div><strong>{t('explore')}</strong><Link to="/doctors">{t('doctors')}</Link><Link to="/centers">{t('centers')}</Link><Link to="/feed">{t('feed')}</Link></div><div><strong>{t('platform')}</strong>{(['about','contact','privacy','terms'] as const).map(key=><Link key={key} to={`/${key}`}>{t(key)}</Link>)}</div></div><small className="copyright">© {new Date().getFullYear()} Shustho · Bangladesh</small></div></footer>
  </>;
}

import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, CalendarDays, Check, Clock3, HeartPulse, MapPin, Search, ShieldCheck, Stethoscope, TestTubes } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api, list } from '../../api/client';
import type { DiagnosticTest, Page, Provider } from '../../types';
import { ProviderCard, QueryState, Empty } from '../../components/ui';
import { useI18n } from '../../i18n';
import Ads from './Ads';

export default function Home() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const doctors = useQuery({ queryKey: ['home-doctors'], queryFn: () => api<Page<Provider>>('providers/?role=doctor&verified=true') });
  const centers = useQuery({ queryKey: ['home-centers'], queryFn: () => api<Page<Provider>>('providers/?role=center&verified=true') });
  const tests = useQuery({ queryKey: ['home-tests'], queryFn: () => api<Page<DiagnosticTest>>('tests/') });
  const districts = useQuery({ queryKey: ['districts'], queryFn: () => api<{ districts: string[] }>('districts/'), staleTime: Infinity });
  const specialties = [...new Set(list(doctors.data).map(provider => provider.specialty.trim()).filter(Boolean))].slice(0, 6);

  return <>
    <section className="hero"><div className="container hero-grid"><div className="hero-copy">
      <div className="hero-tag"><span/> {t('heroEyebrow')}</div><h1>{t('findCare')}</h1><p>{t('heroBody')}</p>
      <form className="hero-search" onSubmit={event => { event.preventDefault(); const data = new FormData(event.currentTarget); const params = new URLSearchParams(); const term = String(data.get('search') || '').trim(); const district = String(data.get('district') || ''); if (term) params.set('search', term); if (district) params.set('district', district); navigate(`/doctors?${params.toString()}`); }}>
        <Search size={20} aria-hidden="true"/><input name="search" aria-label={t('searchDoctors')} placeholder={t('searchPlaceholder')}/><select name="district" aria-label={t('district')} defaultValue=""><option value="">{t('allBangladesh')}</option>{districts.data?.districts.map(district => <option key={district}>{district}</option>)}</select><button className="button">{t('search')}<ArrowRight size={17}/></button>
      </form>
      <div className="hero-points"><span><Check size={16}/>{t('verified')}</span><span><Check size={16}/>{t('noBookingFees')}</span><span><Check size={16}/>{t('privacyFirst')}</span></div>
      <div className="hero-secondary"><Link to="/centers" className="text-link">{t('exploreDiagnostics')} <ArrowRight size={16}/></Link></div>
    </div><div className="care-illustration" aria-hidden="true"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="care-symbol"><HeartPulse size={84} strokeWidth={1.1}/></div><div className="float-card float-top"><span className="icon-box"><ShieldCheck/></span><div><strong>{t('verifiedProfiles')}</strong><small>{t('manualProviderReview')}</small></div></div><div className="float-card float-bottom"><span className="icon-box peach"><Clock3/></span><div><strong>{t('queueUpdates')}</strong><small>{t('estimatedWaiting')}</small></div></div></div></div></section>

    <section className="container pathways" aria-label={t('quickExplore')}><Link to="/doctors" className="pathway"><span className="icon-box"><Stethoscope/></span><div><h3>{t('findDoctor')}</h3><p>{t('exploreSpecialties')}</p></div><ArrowRight/></Link><Link to="/tests" className="pathway"><span className="icon-box blue"><TestTubes/></span><div><h3>{t('bookDiagnostic')}</h3><p>{t('compareTests')}</p></div><ArrowRight/></Link><Link to="/register" className="pathway"><span className="icon-box peach"><CalendarDays/></span><div><h3>{t('planYourVisit')}</h3><p>{t('requestConfirm')}</p></div><ArrowRight/></Link></section>

    {specialties.length > 0 && <section className="container section specialty-section"><div className="section-heading"><div><span className="eyebrow">{t('careBySpecialty')}</span><h2>{t('findTheRightSpecialist')}</h2></div><Link className="text-link" to="/doctors">{t('allDoctors')} <ArrowRight size={16}/></Link></div><div className="specialty-list">{specialties.map(specialty => <Link key={specialty} to={`/doctors?specialty=${encodeURIComponent(specialty)}`}><span className="icon-box"><Stethoscope size={20}/></span><span>{specialty}</span><ArrowRight size={16}/></Link>)}</div></section>}

    <section className="container section"><div className="section-heading"><div><span className="eyebrow">{t('approvedCare')}</span><h2>{t('featuredDoctors')}</h2><p>{t('featuredDoctorsDescription')}</p></div><Link className="text-link" to="/doctors">{t('exploreDoctors')} <ArrowRight size={16}/></Link></div><QueryState query={doctors}>{list(doctors.data).length ? <div className="cards-grid">{list(doctors.data).slice(0, 3).map(provider => <ProviderCard key={provider.id} provider={provider}/>)}</div> : <Empty title={t('networkGrowing')}>{t('doctorsAppearWhenApproved')}</Empty>}</QueryState></section>

    <section className="marketplace-band"><div className="container market-grid"><div><span className="eyebrow">{t('diagnostics')}</span><h2>{t('testsAndCenters')}</h2><p>{t('diagnosticsDescription')}</p><Link className="button" to="/centers">{t('browseCenters')} <ArrowRight size={16}/></Link></div><div className="market-cards"><QueryState query={centers}>{list(centers.data).length ? list(centers.data).slice(0, 2).map(center => <ProviderCard key={center.id} provider={center}/>) : <Empty title={t('noCentersYet')}>{t('approvedCentersAppear')}</Empty>}</QueryState></div></div></section>

    <section className="container section test-preview"><div className="section-heading"><div><span className="eyebrow">{t('availableServices')}</span><h2>{t('browseDiagnosticTests')}</h2><p>{t('turnaroundIsEstimate')}</p></div><Link className="text-link" to="/tests">{t('allTests')} <ArrowRight size={16}/></Link></div><QueryState query={tests}>{list(tests.data).length ? <div className="test-preview-grid">{list(tests.data).slice(0, 4).map(test => <Link className="test-preview-card" key={test.id} to={`/centers/${test.provider}`}><span className="icon-box blue"><TestTubes size={20}/></span><strong>{test.name}</strong><small>{test.category}</small><span className="test-preview-action">{t('viewCenter')} <ArrowRight size={15}/></span></Link>)}</div> : <Empty title={t('noTestsYet')}>{t('testsAppearWhenPublished')}</Empty>}</QueryState><Ads placement="homepage"/></section>

    <section className="how-section"><div className="container"><span className="eyebrow">{t('simpleSteps')}</span><h2>{t('yourVisitThreeSteps')}</h2><div className="steps">{[[Search,'01','findCareStep','findCareStepBody'],[CalendarDays,'02','planVisitStep','planVisitStepBody'],[MapPin,'03','arriveInformedStep','arriveInformedStepBody']].map(([Icon, number, title, body]) => { const Component = Icon as typeof Search; return <div key={String(number)}><div className="step-top"><Component size={25}/><span>{String(number)}</span></div><h3>{t(title as never)}</h3><p>{t(body as never)}</p></div>; })}</div></div></section>

    <section className="container section join-section"><div className="join-card"><div><span className="eyebrow">{t('forProviders')}</span><h2>{t('careStartsWithYou')}</h2><p>{t('providerParticipation')}</p></div><Link className="button" to="/register">{t('createProviderAccount')} <ArrowRight size={17}/></Link></div></section>

    <section className="container section faq-section"><span className="eyebrow">{t('helpfulToKnow')}</span><h2>{t('frequentlyAsked')}</h2><div className="faq-list"><details><summary>{t('faqAppointmentQuestion')}</summary><p>{t('faqAppointmentAnswer')}</p></details><details><summary>{t('faqPaymentQuestion')}</summary><p>{t('faqPaymentAnswer')}</p></details><details><summary>{t('faqQueueQuestion')}</summary><p>{t('faqQueueAnswer')}</p></details><details><summary>{t('faqEmergencyQuestion')}</summary><p>{t('faqEmergencyAnswer')}</p></details></div></section>
  </>;
}

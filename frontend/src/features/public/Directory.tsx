import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Search, SlidersHorizontal, X } from 'lucide-react';
import { api, list } from '../../api/client';
import type { Page, Provider } from '../../types';
import { Empty, Heading, Pagination, ProviderCard, QueryState } from '../../components/ui';
import { useI18n } from '../../i18n';
import Ads from './Ads';

export default function Directory({ kind }: { kind: 'doctor' | 'center' }) {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [term, setTerm] = useState(params.get('search') || '');
  const page = Math.max(1, Number(params.get('page') || 1));
  const districts = useQuery({ queryKey: ['districts'], queryFn: () => api<{ districts: string[] }>('districts/'), staleTime: Infinity });
  const search = new URLSearchParams(params);
  search.set('role', kind);
  search.set('verified', 'true');
  search.set('page', String(page));
  const query = useQuery({ queryKey: ['providers', kind, search.toString()], queryFn: () => api<Page<Provider>>(`providers/?${search}`) });

  useEffect(() => setTerm(params.get('search') || ''), [params]);
  useEffect(() => {
    const committed = params.get('search') || '';
    if (term.trim() === committed) return;
    const timer = window.setTimeout(() => {
      const next = new URLSearchParams(params);
      if (term.trim()) next.set('search', term.trim()); else next.delete('search');
      next.delete('page');
      setParams(next, { replace: true });
    }, 350);
    return () => window.clearTimeout(timer);
  }, [params, setParams, term]);
  function applyFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const next = new URLSearchParams();
    next.set('verified', 'true');
    data.forEach((value, key) => { if (String(value).trim()) next.set(key, String(value).trim()); });
    setParams(next);
    setFiltersOpen(false);
  }
  function setPage(nextPage: number) {
    const next = new URLSearchParams(params);
    next.set('page', String(nextPage));
    setParams(next);
  }
  function clearFilters() { setParams({ verified: 'true' }); }

  return <div className="container section directory-page">
    <div className="directory-intro"><div><span className="eyebrow">{kind === 'doctor' ? t('approvedCare') : t('diagnostics')}</span><Heading title={t(kind === 'doctor' ? 'doctors' : 'centers')}>{kind === 'doctor' ? t('featuredDoctorsDescription') : t('diagnosticsDescription')}</Heading></div><div className="directory-assurance"><span className="verified"><span aria-hidden="true">✓</span>{t('verified')}</span><small>{t('manualProviderReview')}</small></div></div>
    <button className="filter-toggle" aria-expanded={filtersOpen} aria-controls="directory-filters" onClick={() => setFiltersOpen(!filtersOpen)}><SlidersHorizontal size={17}/>{t('filters')} {filtersOpen ? <X size={16}/> : null}</button>
    <form key={`${kind}-${params.toString()}`} id="directory-filters" className={`filter-bar directory-filters ${filtersOpen ? 'filters-open' : ''}`} onSubmit={applyFilters}>
      <label><span>{t('search')}</span><input name="search" value={term} onChange={event => setTerm(event.target.value)} placeholder={kind === 'doctor' ? t('searchPlaceholder') : t('centerSearchPlaceholder')}/></label>
      <label><span>{t('district')}</span><select name="district" defaultValue={params.get('district') || ''}><option value="">{t('allDistricts')}</option>{districts.data?.districts.map(district => <option key={district} value={district}>{district}</option>)}</select></label>
      {kind === 'doctor' && <>
        <label><span>{t('specialty')}</span><input name="specialty" defaultValue={params.get('specialty') || ''} placeholder={t('specialtyPlaceholder')}/></label>
        <label><span>{t('maximumFee')}</span><input name="max_fee" type="number" min="0" step="1" defaultValue={params.get('max_fee') || ''} placeholder="৳"/></label>
        <label><span>{t('availableOn')}</span><input name="available_date" type="date" min={new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Dhaka'})} defaultValue={params.get('available_date') || ''}/></label>
      </>}
      <div className="filter-actions"><button className="button"><Search size={17}/>{t('applyFilters')}</button><button type="button" className="button secondary" onClick={clearFilters}>{t('clearFilters')}</button></div>
    </form>
    <QueryState query={query}><div className="directory-results-heading"><p className="results-caption">{query.data?.count || 0} {kind === 'doctor' ? t('approvedDoctors') : t('approvedCenters')}</p><Link className="text-link" to="/about">{t('howVerificationWorks')} <span aria-hidden="true">→</span></Link></div>
      {list(query.data).length ? <div className="cards-grid">{list(query.data).map(provider => <ProviderCard key={provider.id} provider={provider}/>)}</div> : <Empty title={t('noMatchingProviders')}>{t('tryDifferentFilters')}</Empty>}
      <Pagination page={page} setPage={setPage} hasNext={Boolean(query.data?.next)}/>
    </QueryState>
    <Ads placement={kind === 'doctor' ? 'doctors' : 'centers'}/>
  </div>;
}

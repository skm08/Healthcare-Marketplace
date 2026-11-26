import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight, Clock3, FlaskConical, Search, SlidersHorizontal, X } from 'lucide-react';
import { api, list } from '../../api/client';
import type { DiagnosticTest, Page, Provider } from '../../types';
import { Badge, Empty, Heading, Pagination, QueryState } from '../../components/ui';
import { useI18n } from '../../i18n';
import { money } from '../../utils/format';
import Ads from './Ads';

export default function TestsDirectory() {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  const [filtersOpen, setFiltersOpen] = useState(false);
  const page = Math.max(1, Number(params.get('page') || 1));
  const queryString = new URLSearchParams(params);
  const tests = useQuery({ queryKey: ['public-tests', queryString.toString()], queryFn: () => api<Page<DiagnosticTest>>(`tests/?${queryString}`) });
  const centers = useQuery({ queryKey: ['public-test-centers'], queryFn: () => api<Page<Provider>>('providers/?role=center&verified=true'), staleTime: 60000 });
  const centerNames = new Map(list(centers.data).map(center => [center.id, center.name]));

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const next = new URLSearchParams();
    for (const key of ['search', 'provider']) {
      const value = String(data.get(key) || '').trim();
      if (value) next.set(key, value);
    }
    setParams(next);
    setFiltersOpen(false);
  }

  return <div className="container section test-directory-page">
    <span className="eyebrow">{t('diagnostics')}</span>
    <Heading title={t('browseDiagnosticTests')}>{t('diagnosticsDescription')}</Heading>
    <button className="test-filter-toggle" aria-expanded={filtersOpen} aria-controls="test-filters" onClick={() => setFiltersOpen(!filtersOpen)}>{filtersOpen ? <X size={17}/> : <SlidersHorizontal size={17}/>} {t('filters')}</button>
    <form key={params.toString()} id="test-filters" className={`filter-bar test-filter-bar ${filtersOpen ? 'filters-open' : ''}`} onSubmit={submit}>
      <label><span>{t('searchTests')}</span><input name="search" defaultValue={params.get('search') || ''} placeholder={t('testSearchPlaceholder')}/></label>
      <label><span>{t('diagnosticCenter')}</span><select name="provider" defaultValue={params.get('provider') || ''}><option value="">{t('allCenters')}</option>{list(centers.data).map(center => <option key={center.id} value={center.id}>{center.name} · {center.district}</option>)}</select></label>
      <button className="button"><Search size={17}/>{t('search')}</button><button className="button secondary" type="button" onClick={() => setParams({})}>{t('clearFilters')}</button>
    </form>
    <QueryState query={tests}><p className="results-caption">{tests.data?.count || 0} {t('listedTests')}</p>
      {list(tests.data).length ? <div className="test-catalog-grid">{list(tests.data).map(test => <article className="card test-catalog-card" key={test.id}>
        <div className="test-catalog-top"><span className="icon-box blue"><FlaskConical size={21}/></span><Badge status={test.category}/></div>
        <h2>{test.name}</h2><p className="test-center-name">{centerNames.get(test.provider) || t('approvedCenter')}</p>
        {test.description && <p>{test.description}</p>}
        <div className="test-catalog-price">{money(test.price)}</div>
        <div className="test-turnaround"><Clock3 size={16}/><span>{t('estimatedReport')}: <strong>{test.turnaround_hours} {t('hours')}</strong></span></div>
        {test.preparation && <p className="test-preparation"><strong>{t('preparation')}:</strong> {test.preparation}</p>}
        <Link className="button secondary" to={`/centers/${test.provider}`}>{t('viewTestAndBook')} <ArrowRight size={16}/></Link>
      </article>)}</div> : <Empty title={t('noTestsYet')}>{t('testsAppearWhenPublished')}</Empty>}
      <Pagination page={page} setPage={nextPage => { const next = new URLSearchParams(params); if (nextPage > 1) next.set('page', String(nextPage)); else next.delete('page'); setParams(next); }} hasNext={Boolean(tests.data?.next)}/>
    </QueryState>
    <p className="small muted test-estimate-note">{t('turnaroundIsEstimate')}</p>
    <Ads placement="centers"/>
  </div>;
}

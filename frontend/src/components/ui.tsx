import type {ReactNode} from 'react';
import type {UseQueryResult} from '@tanstack/react-query';
import { AlertCircle,ArrowRight,ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';
import {useI18n} from '../i18n';
import type {Key} from '../i18n';
import type {Provider} from '../types';
import {human} from '../utils/format';
export function ErrorNotice({error}:{error:unknown}){return error?<div className="notice error" role="alert"><AlertCircle size={18}/>{error instanceof Error?error.message:String(error)}</div>:null}
export function Success({children}:{children:ReactNode}){return <div className="notice success" role="status">{children}</div>}
export function Empty({title,children}:{title?:string;children?:ReactNode}){const{t}=useI18n();return <div className="empty"><span className="empty-symbol">＋</span><h3>{title||t('noResults')}</h3><p>{children||t('empty')}</p></div>}
export function QueryState({query,children}:{query:Pick<UseQueryResult,'isLoading'|'error'>;children:ReactNode}){const{t}=useI18n();if(query.isLoading)return <div className="skeleton" role="status">{t('loading')}</div>;if(query.error)return <ErrorNotice error={query.error}/>;return children;}
export function Heading({eyebrow,title,children,action}:{eyebrow?:string;title:string;children?:ReactNode;action?:ReactNode}){return <div className="page-heading"><div>{eyebrow&&<span className="eyebrow">{eyebrow}</span>}<h1>{title}</h1>{children&&<p>{children}</p>}</div>{action}</div>}
export function Badge({status}:{status:unknown}){const{t}=useI18n();const value=String(status);return <span className={`badge ${value}`}>{t(value as Key)||human(value)}</span>}
export function ProviderCard({provider:p}:{provider:Provider}){const{t}=useI18n();return <article className="card provider-card"><div className="provider-top"><div className="avatar">{p.avatar?<img loading="lazy" src={p.avatar} alt=""/>:p.name?.slice(0,1)||'+'}</div><span className="verified"><ShieldCheck size={14}/>{t('verified')}</span></div><p className="eyebrow">{p.role==='doctor'?p.specialty:'Diagnostic center'}</p><h3><Link to={`/${p.role==='doctor'?'doctors':'centers'}/${p.id}`}>{p.name}</Link></h3><p>{p.title||p.qualifications||p.biography?.slice(0,80)}</p><div className="card-foot"><span>{p.district||'Bangladesh'}</span><Link className="text-link" to={`/${p.role==='doctor'?'doctors':'centers'}/${p.id}`}>View profile <ArrowRight size={15}/></Link></div></article>}
export function Pagination({page,setPage,hasNext}:{page:number;setPage:(page:number)=>void;hasNext:boolean}){const{t}=useI18n();return <div className="pagination"><button className="button secondary" disabled={page===1} onClick={()=>setPage(page-1)}>{t('previous')}</button><span>Page {page}</span><button className="button secondary" disabled={!hasNext} onClick={()=>setPage(page+1)}>{t('next')}</button></div>}

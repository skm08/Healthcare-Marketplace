import {useQuery} from '@tanstack/react-query';
import {api,list} from '../../api/client';
import type {Page,Row} from '../../types';
import {useI18n} from '../../i18n';
export default function Ads({placement}:{placement:string}){const{t}=useI18n();const query=useQuery({queryKey:['ads',placement],queryFn:()=>api<Page<Row>>(`advertisements/?placement=${placement}`),staleTime:60000});return <>{list(query.data).map(ad=><aside className="ad" key={ad.id}><small>{t('sponsored')}</small><a href={String(ad.destination_url)} rel="sponsored noopener noreferrer" target="_blank">{Boolean(ad.image)&&<img src={String(ad.image)} alt="" loading="lazy"/>}<strong>{String(ad.title)}</strong><p>{String(ad.description||'')}</p></a></aside>)}</>}


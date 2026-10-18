import { useId, useState } from 'react';
import type { FormEvent } from 'react';
import { ErrorNotice, Success } from './ui';
import { useI18n } from '../i18n';

export interface Field {
  name: string; label: string; type?: string; required?: boolean;
  options?: { value: string; label: string }[]; help?: string;
  min?: number | string; max?: number; step?: string; accept?: string;
  autoComplete?: string; minLength?: number;
}

interface FormProps {
  fields: Field[]; initial?: Record<string, unknown>;
  onSubmit: (values: Record<string, unknown>, form: FormData) => Promise<unknown>;
  submitLabel?: string; onDone?: () => void; showSuccess?: boolean;
}

export function Form({ fields, initial = {}, onSubmit, submitLabel, onDone, showSuccess = true }: FormProps) {
  const { t } = useI18n();
  const formId = useId();
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    const values: Record<string, unknown> = {};
    fields.forEach(f => {
      const value = data.get(f.name);
      values[f.name] = f.type === 'checkbox' ? data.has(f.name) : f.type === 'number' && value !== '' ? Number(value) : value;
    });
    setBusy(true); setError(null); setSaved(false);
    try { await onSubmit(values, data); setSaved(true); onDone?.(); }
    catch (e) { setError(e); }
    finally { setBusy(false); }
  }
  return <form onSubmit={submit} className="form-grid" aria-busy={busy}>
    <ErrorNotice error={error} />
    {saved && showSuccess && <Success>{t('success')}</Success>}
    {fields.map(f => {
      const helpId = `${formId}-${f.name}-help`;
      return <label className={`field ${f.type === 'textarea' ? 'wide' : ''}`} key={f.name}>
        <span>{f.label}{f.required && ' *'}</span>
        {f.options ? <select name={f.name} required={f.required} defaultValue={String(initial[f.name] ?? '')} aria-describedby={f.help ? helpId : undefined}>
          <option value="">{t('select')}</option>{f.options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select> : f.type === 'textarea' ? <textarea name={f.name} required={f.required} rows={4} defaultValue={String(initial[f.name] ?? '')} aria-describedby={f.help ? helpId : undefined} />
          : f.type === 'checkbox' ? <input name={f.name} type="checkbox" defaultChecked={Boolean(initial[f.name])} />
            : <input name={f.name} type={f.type || 'text'} required={f.required} min={f.min} max={f.max} step={f.step} accept={f.accept} defaultValue={f.type === 'file' ? undefined : String(initial[f.name] ?? '')} autoComplete={f.autoComplete} minLength={f.minLength} aria-describedby={f.help ? helpId : undefined} />}
        {f.help && <small id={helpId}>{f.help}</small>}
      </label>;
    })}
    <div className="wide"><button className="button" disabled={busy}>{busy ? t('loading') : submitLabel || t('save')}</button></div>
  </form>;
}

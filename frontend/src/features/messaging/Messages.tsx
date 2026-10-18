import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, list, send } from '../../api/client';
import type { Page, Row } from '../../types';
import { Empty, ErrorNotice, Heading, QueryState } from '../../components/ui';
import { useAuth } from '../auth/context';
import { useI18n } from '../../i18n';
import { dateTime } from '../../utils/format';

type Message = Row & { id: number; sender: number; text: string; image_url: string | null; created_at: string };

function Conversation({ id }: { id: number }) {
  const { user } = useAuth();
  const { t } = useI18n();
  const client = useQueryClient();
  const [text, setText] = useState('');
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const query = useQuery({
    queryKey: ['messages', id],
    queryFn: async () => {
      const existing = client.getQueryData<Message[]>(['messages', id]) || [];
      const last = existing.at(-1)?.id || 0;
      const result = await api<Page<Message> | Message[]>(`conversations/${id}/messages/?after=${last}`);
      const merged = new Map([...existing, ...list(result)].map(message => [message.id, message]));
      const messages = [...merged.values()].sort((a, b) => a.id - b.id);
      const through = messages.filter(message => message.sender !== user?.id).at(-1);
      if (through) {
        await send(`conversations/${id}/read/`, { through: through.id });
        void client.invalidateQueries({ queryKey: ['conversations'] });
      }
      return messages;
    },
    refetchInterval: 20000,
    refetchIntervalInBackground: false,
  });

  return (
    <section className="card chat-panel">
      <h2>Conversation #{id}</h2>
      <p className="small muted">Do not share patient-identifiable clinical information between providers.</p>
      <ErrorNotice error={error} />
      <QueryState query={query}>
        <div className="message-list" aria-live="polite">
          {query.data?.map(message => (
            <article key={message.id} className={`message ${message.sender === user?.id ? 'own' : ''}`}>
              <p className="preserve-lines">{String(message.text || '')}</p>
              {message.image_url && (
                <img src={message.image_url} alt="Image shared in private conversation" loading="lazy" />
              )}
              <time>{dateTime(message.created_at)}</time>
            </article>
          ))}
          {!query.data?.length && <Empty title="Start a conversation" />}
        </div>
      </QueryState>
      <form onSubmit={async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = new FormData(form);
        const file = data.get('image');
        if (file instanceof File && !file.size) data.delete('image');
        setBusy(true);
        setError(null);
        try {
          await send(`conversations/${id}/messages/`, data);
          setText('');
          form.reset();
          await client.invalidateQueries({ queryKey: ['messages', id] });
        } catch (err) {
          setError(err);
        } finally {
          setBusy(false);
        }
      }}>
        <label className="field">
          <span>Message</span>
          <textarea name="text" rows={3} maxLength={4000} value={text} onChange={event => setText(event.target.value)} placeholder="Write a message…" />
        </label>
        <div className="message-compose">
          <label className="small">Optional image<input name="image" type="file" accept="image/png,image/jpeg,image/webp" /></label>
          <button className="button" disabled={busy}>{t('send')}</button>
        </div>
      </form>
      <details className="details">
        <summary>Report this conversation</summary>
        <form onSubmit={async event => {
          event.preventDefault();
          try {
            await send(`conversations/${id}/report/`, { reason: new FormData(event.currentTarget).get('reason') });
            setError(null);
            window.alert('Report submitted for review.');
          } catch (err) {
            setError(err);
          }
        }}>
          <label className="field"><span>Reason</span><textarea name="reason" required maxLength={2000} /></label>
          <button className="button secondary small">Submit report</button>
        </form>
      </details>
    </section>
  );
}

export default function Messages() {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  const selected = Number(params.get('conversation'));
  const query = useQuery({
    queryKey: ['conversations'],
    queryFn: () => api<Page<Row>>('conversations/'),
    refetchInterval: 25000,
    refetchIntervalInBackground: false,
  });

  return (
    <div className="container section">
      <Heading title={t('messages')}>{t('messageNote')}</Heading>
      <div className="messaging-layout">
        <aside className="card inbox">
          <h2>Inbox</h2>
          <QueryState query={query}>
            {list(query.data).map(conversation => (
              <button key={conversation.id} className={selected === conversation.id ? 'inbox-item selected' : 'inbox-item'} onClick={() => setParams({ conversation: String(conversation.id) })}>
                <strong>{String(conversation.other_name || conversation.recipient_name || `Conversation #${conversation.id}`)}</strong>
                <small>{dateTime(String(conversation.updated_at || conversation.created_at))}</small>
                {Number(conversation.unread_count) > 0 && <span className="badge">{String(conversation.unread_count)} unread</span>}
              </button>
            ))}
            {!list(query.data).length && <Empty title="Your inbox is quiet">Start a conversation from an approved provider profile.</Empty>}
          </QueryState>
        </aside>
        {selected ? <Conversation key={selected} id={selected} /> : <Empty title="Choose a conversation" />}
      </div>
    </div>
  );
}

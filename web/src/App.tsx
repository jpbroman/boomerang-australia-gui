import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import type { Prompt, UiEvent } from './protocol';

function eventText(event: UiEvent): string {
  return event.type === 'prompt' ? event.prompt.title : event.text;
}

export default function App() {
  const [events, setEvents] = useState<UiEvent[]>([]);
  const [prompt, setPrompt] = useState<Prompt | null>(null);
  const [answer, setAnswer] = useState('');
  const [host, setHost] = useState('127.0.0.1');
  const [connected, setConnected] = useState(false);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const source = new EventSource('/events');
    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);
    source.onmessage = (message) => {
      try {
        const event = JSON.parse(message.data) as UiEvent;
        if (event.type === 'prompt') {
          setPrompt(event.prompt);
          setAnswer('');
        } else {
          setEvents((previous) => [...previous, event]);
        }
      } catch {
        setEvents((previous) => [
          ...previous,
          { type: 'error', text: 'Could not decode a server event.' },
        ]);
      }
    };
    return () => source.close();
  }, []);

  useEffect(() => {
    const node = logRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [events]);

  const submit = useCallback(
    async (value: string) => {
      if (!prompt) return;
      await fetch('/answer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: prompt.id, value }),
      });
      setPrompt(null);
    },
    [prompt],
  );

  const connect = async (event: FormEvent) => {
    event.preventDefault();
    await fetch('/connect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ host }),
    });
    setEvents([]);
    setPrompt(null);
  };

  const submitText = (event: FormEvent) => {
    event.preventDefault();
    void submit(answer);
  };

  return (
    <main>
      <header>
        <h1>Boomerang Australia</h1>
        <span className={connected ? 'status online' : 'status offline'}>
          {connected ? 'connected' : 'disconnected'}
        </span>
        <form className="connect" onSubmit={connect}>
          <input value={host} onChange={(event) => setHost(event.target.value)} aria-label="Server host" />
          <button type="submit">Connect</button>
        </form>
      </header>

      <section className="log" ref={logRef}>
        {events.map((event, index) => (
          <div className={`log-line ${event.type}`} key={index}>
            {eventText(event)}
          </div>
        ))}
      </section>

      <section className="choices">
        {prompt && <h2>{prompt.title}</h2>}
        {prompt?.mode === 'cards' && (
          <div className="card-grid">
            {prompt.choices.map((choice) => (
              <button className="card" key={choice.id} onClick={() => void submit(choice.id)}>
                <span className="card-site">{choice.id}</span>
                <span className="card-label">{choice.label}</span>
                {Object.entries(choice.attributes).map(([key, value]) => (
                  <span className="card-detail" key={key}>
                    {key}: {value}
                  </span>
                ))}
              </button>
            ))}
          </div>
        )}
        {prompt?.mode === 'buttons' && (
          <div className="button-grid">
            {prompt.choices.map((choice) => (
              <button key={choice.id} onClick={() => void submit(choice.id)}>
                {choice.id}) {choice.label}
                {choice.attributes.Points ? ` — ${choice.attributes.Points} pts` : ''}
              </button>
            ))}
          </div>
        )}
        {prompt && (prompt.allowText || prompt.mode === 'text') && (
          <form className="answer" onSubmit={submitText}>
            <input
              value={answer}
              onChange={(event) => setAnswer(event.target.value)}
              placeholder="Or type an answer and press Enter"
              aria-label="Answer"
            />
            <button type="submit">Send</button>
          </form>
        )}
      </section>
    </main>
  );
}

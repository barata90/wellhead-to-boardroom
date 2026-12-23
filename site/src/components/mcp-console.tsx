'use client';

import { useState } from 'react';

const QUESTIONS: Array<{ ask: string; tool: string; args: Record<string, unknown> }> = [
  { ask: 'Why did unit cost rise in March 2026?', tool: 'explain_change', args: { month: '2026-03' } },
  { ask: 'Which critical orders will probably be late?', tool: 'late_orders_at_risk', args: { below: 0.5, limit: 3 } },
  { ask: 'Can I trust the data tonight?', tool: 'data_quality_status', args: { only_problems: true } },
  { ask: 'What is the average base salary?', tool: 'query_metric', args: { name: 'Average base salary' } },
];

interface Reply {
  text: string;
  refused: boolean;
}

async function ask(tool: string, args: Record<string, unknown>): Promise<Reply> {
  const response = await fetch('/api/mcp', {
    method: 'POST',
    headers: { 'content-type': 'application/json', accept: 'application/json, text/event-stream' },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: tool, arguments: args } }),
  });
  const body = await response.text();
  // The server answers with JSON or with one server-sent event, depending on the protocol version
  const json = body.startsWith('{') ? body : body.split('\n').find((l) => l.startsWith('data:'))?.slice(5);
  if (!response.ok || !json) throw new Error(`The server answered with HTTP ${response.status}.`);
  const message = JSON.parse(json) as { result?: { content: Array<{ text: string }>; isError?: boolean }; error?: { message: string } };
  if (message.error) throw new Error(message.error.message);
  const text = message.result!.content[0]!.text;
  return { text: text.startsWith('{') ? JSON.stringify(JSON.parse(text), null, 2) : text, refused: !!message.result!.isError };
}

export function McpConsole({ url, first }: { url: string; first: string }) {
  const [active, setActive] = useState(0);
  const [reply, setReply] = useState<Reply | null>({ text: first, refused: false });
  const [problem, setProblem] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const run = async (i: number) => {
    setActive(i);
    setReply(null);
    setProblem(null);
    try {
      setReply(await ask(QUESTIONS[i]!.tool, QUESTIONS[i]!.args));
    } catch (error) {
      setProblem(error instanceof Error ? error.message : String(error));
    }
  };
  const copy = async () => {
    await navigator.clipboard.writeText(url);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  };

  return (
    <div className="window console">
      <div className="address">
        <code>{url}</code>
        <button type="button" className="link" onClick={copy}>
          {copied ? 'Copied' : 'Copy the address'}
        </button>
      </div>
      <div className="questions">
        {QUESTIONS.map((q, i) => (
          <button key={q.tool} type="button" aria-pressed={i === active} onClick={() => run(i)}>
            {q.ask}
          </button>
        ))}
      </div>
      <div className="answer" aria-live="polite">
        <p>
          <code>
            {QUESTIONS[active]!.tool}({JSON.stringify(QUESTIONS[active]!.args)})
          </code>
        </p>
        {problem && <p className="problem">{problem}</p>}
        {!reply && !problem && <p className="quiet">Waiting for the server</p>}
        {reply && (
          <pre tabIndex={0} className={reply.refused ? 'refused' : undefined}>
            {reply.text}
          </pre>
        )}
      </div>
    </div>
  );
}

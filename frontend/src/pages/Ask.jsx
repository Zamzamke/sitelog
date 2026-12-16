import { useRef, useState } from "react";
import { api } from "../api";

const SUGGESTIONS = [
  "How much cement has each site used this week?",
  "Which site is furthest behind schedule?",
  "List all safety issues in the last 14 days",
  "How many workers were on site at Kitengela yesterday?",
];

export default function Ask() {
  const [messages, setMessages] = useState([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef(null);

  async function ask(question) {
    if (!question.trim() || busy) return;
    setQ("");
    setBusy(true);
    setMessages((m) => [...m, { who: "me", text: question }]);
    try {
      const res = await api("/ask/", { method: "POST", body: { question } });
      setMessages((m) => [...m, { who: "ai", text: res.answer }]);
    } catch (e) {
      setMessages((m) => [...m, { who: "ai", text: `Sorry, I couldn't answer that. ${e.message}`, error: true }]);
    } finally {
      setBusy(false);
      setTimeout(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    }
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Ask your sites</h1><p>Plain-language questions, answered from the last 30 days of site reports. Works in English or Swahili.</p></div>
      </div>
      <div className="card" style={{ maxWidth: 760 }}>
        {messages.length === 0 ? (
          <div className="stack">
            <span className="muted">Try one of these:</span>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => <button key={s} className="btn btn-sm" onClick={() => ask(s)}>{s}</button>)}
            </div>
          </div>
        ) : (
          <div className="chat">
            {messages.map((m, i) => (
              <div key={i} className={`bubble ${m.who}`} style={m.error ? { color: "var(--critical-text)" } : undefined}>{m.text}</div>
            ))}
            {busy && <div className="bubble ai muted">Checking the site records…</div>}
            <div ref={endRef} />
          </div>
        )}
        <form className="row" style={{ marginTop: 16 }} onSubmit={(e) => { e.preventDefault(); ask(q); }}>
          <input className="input" style={{ flex: 1 }} value={q} onChange={(e) => setQ(e.target.value)}
            placeholder="e.g. Ni site gani imetumia simiti mingi wiki hii?" aria-label="Your question" />
          <button className="btn btn-primary" disabled={busy || !q.trim()}>Ask</button>
        </form>
      </div>
    </>
  );
}

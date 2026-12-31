import React, { useEffect, useState } from 'react';
import { Bot, Mic, Send, Volume2 } from 'lucide-react';
import { apiRequest } from '../api/client';

interface Message {
  role: 'user' | 'assistant';
  text: string;
  sources?: string[];
}

export const CompanionPage: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      text: 'Hello, I am NYDRIX Intelligence. Ask me about your estimated cognitive workload, recent alerts, attention patterns, or session comparisons. All answers are grounded in your actual stored telemetry.',
    },
  ]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiRequest<{ suggestions: string[] }>('/api/v1/companion/suggestions')
      .then((res) => setSuggestions(res.suggestions || []))
      .catch(() => {});
  }, []);

  const sendQuestion = async (questionText: string) => {
    const q = questionText.trim();
    if (!q || busy) return;
    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    setInput('');
    setBusy(true);
    try {
      const res = await apiRequest<{ answer: string; data_sources_used: string[] }>('/api/v1/companion/ask', {
        method: 'POST',
        body: JSON.stringify({ question: q }),
      });
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: res.answer, sources: res.data_sources_used },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Unable to query session telemetry: ${err.message}` },
      ]);
    } finally {
      setBusy(false);
    }
  };

  const speakText = (txt: string) => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(txt);
      window.speechSynthesis.speak(utter);
    }
  };

  const startVoiceInput = () => {
    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = 'en-US';
    rec.onresult = (e: any) => {
      const transcript = e.results?.[0]?.[0]?.transcript;
      if (transcript) setInput(transcript);
    };
    rec.start();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">NYDRIX Intelligence — AI Companion</h1>
        <p className="text-xs text-[#A3A3A3]">
          Strictly grounded in your recorded sessions, baselines, and alerts. Never fabricates metrics or emotional states.
        </p>
      </div>

      {/* Suggested Questions */}
      <div className="flex flex-wrap gap-2">
        {suggestions.map((s) => (
          <button
            key={s}
            onClick={() => sendQuestion(s)}
            className="rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white transition"
          >
            {s}
          </button>
        ))}
      </div>

      {/* Chat Panel */}
      <div className="glass-card flex h-[520px] flex-col rounded-2xl overflow-hidden">
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-2xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-[#FF6B00] text-black font-medium'
                    : 'border border-[#292929] bg-[#111111] text-white'
                }`}
              >
                {m.role === 'assistant' && (
                  <div className="mb-1.5 flex items-center justify-between gap-4 text-[11px] text-[#FF8A00]">
                    <span className="flex items-center gap-1.5 font-semibold">
                      <Bot className="h-3.5 w-3.5" /> NYDRIX Intelligence
                    </span>
                    <button
                      onClick={() => speakText(m.text)}
                      title="Read aloud"
                      className="text-[#A3A3A3] hover:text-white"
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )}
                <p>{m.text}</p>
                {m.sources && m.sources.length > 0 && (
                  <div className="mt-2 text-[10px] font-mono text-[#A3A3A3]">
                    Sources: {m.sources.join(', ')}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          className="flex items-center gap-2 border-t border-[#292929] bg-[#111111] p-4"
        >
          <button
            type="button"
            onClick={startVoiceInput}
            title="Voice input (if supported by browser)"
            className="rounded-xl border border-[#292929] bg-[#171717] p-2.5 text-[#A3A3A3] hover:text-white"
          >
            <Mic className="h-4 w-4" />
          </button>
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask NYDRIX Intelligence about your sessions, alerts, or workload..."
            className="flex-1 rounded-xl border border-[#292929] bg-[#171717] px-4 py-2.5 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="inline-flex items-center gap-2 rounded-xl bg-[#FF6B00] px-4 py-2.5 text-sm font-semibold text-black hover:bg-[#FF8A00] disabled:opacity-50"
          >
            <Send className="h-4 w-4" /> Send
          </button>
        </form>
      </div>
    </div>
  );
};

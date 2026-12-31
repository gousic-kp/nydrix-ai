import React, { useEffect, useState } from 'react';
import { Clock, Download, FileText, GitCompare, Trash2 } from 'lucide-react';
import { apiRequest, downloadPdfReport } from '../api/client';

export const SessionHistoryPage: React.FC = () => {
  const [sessions, setSessions] = useState<any[]>([]);
  const [selectedDetail, setSelectedDetail] = useState<any>(null);
  const [selectedEvent, setSelectedEvent] = useState<any>(null);
  const [compareA, setCompareA] = useState<number | ''>('');
  const [compareB, setCompareB] = useState<number | ''>('');
  const [comparison, setComparison] = useState<any>(null);
  const [error, setError] = useState('');

  const loadSessions = async () => {
    const res = await apiRequest<{ sessions: any[] }>('/api/v1/sessions');
    setSessions(res.sessions || []);
    if (res.sessions?.length >= 2 && !compareA && !compareB) {
      setCompareA(res.sessions[0].id);
      setCompareB(res.sessions[1].id);
    }
  };

  useEffect(() => {
    loadSessions();
  }, []);

  const inspectSession = async (id: number) => {
    const detail = await apiRequest(`/api/v1/sessions/${id}`);
    setSelectedDetail(detail);
    setSelectedEvent(detail.events?.[0] || null);
  };

  const runCompare = async () => {
    if (!compareA || !compareB) return;
    setError('');
    try {
      const res = await apiRequest(
        `/api/v1/sessions/compare?session_a_id=${compareA}&session_b_id=${compareB}`
      );
      setComparison(res);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const deleteSess = async (id: number) => {
    await apiRequest(`/api/v1/sessions/${id}`, { method: 'DELETE' });
    if (selectedDetail?.session?.id === id) setSelectedDetail(null);
    loadSessions();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">Session History, Event Timeline & Comparison</h1>
        <p className="text-xs text-[#A3A3A3]">
          Inspect chronological cognitive events, compare performance across sessions, or download branded PDF reports.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">{error}</div>
      )}

      {/* Sessions Table */}
      <div className="glass-card rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#292929] bg-[#111111] text-[#A3A3A3]">
              <tr>
                <th className="px-4 py-3">Session ID</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Avg / Peak WL</th>
                <th className="px-4 py-3">Alerts</th>
                <th className="px-4 py-3">Quality</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#292929]">
              {sessions.map((s) => (
                <tr key={s.id} className="hover:bg-[#171717]/70">
                  <td className="px-4 py-3 font-mono font-semibold text-white">{s.session_code}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-mono ${
                        s.is_simulated ? 'bg-[#FF6B00]/15 text-[#FF8A00]' : 'bg-emerald-500/15 text-emerald-400'
                      }`}
                    >
                      {s.session_type}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono">{Math.round((s.duration_seconds || 0) / 60)}m</td>
                  <td className="px-4 py-3 font-mono">
                    {s.avg_workload ?? '--'}% / {s.peak_workload ?? '--'}%
                  </td>
                  <td className="px-4 py-3 font-mono">{s.alert_count}</td>
                  <td className="px-4 py-3 font-mono">{Math.round((s.data_quality || 0) * 100)}%</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      <button
                        onClick={() => inspectSession(s.id)}
                        className="rounded-lg border border-[#292929] px-2.5 py-1 hover:border-[#FF6B00]"
                      >
                        Timeline
                      </button>
                      <button
                        onClick={() => downloadPdfReport(s.id, s.session_code)}
                        className="inline-flex items-center gap-1 rounded-lg bg-[#FF6B00] px-2.5 py-1 font-semibold text-black hover:bg-[#FF8A00]"
                      >
                        <Download className="h-3 w-3" /> PDF
                      </button>
                      <button
                        onClick={() => deleteSess(s.id)}
                        className="rounded-lg border border-red-500/40 p-1.5 text-red-400 hover:bg-red-500/15"
                        title="Delete Session"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Cognitive Event Timeline Inspector */}
      {selectedDetail && (
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 flex items-center gap-2 font-display text-base font-semibold">
            <Clock className="h-4 w-4 text-[#FF6B00]" />
            Cognitive Event Timeline — {selectedDetail.session.session_code}
          </h2>
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-2">
              {(selectedDetail.events || []).map((ev: any) => (
                <button
                  key={ev.id}
                  onClick={() => setSelectedEvent(ev)}
                  className={`w-full text-left rounded-xl border p-3 text-xs transition ${
                    selectedEvent?.id === ev.id
                      ? 'border-[#FF6B00] bg-[#FF6B00]/10'
                      : 'border-[#292929] bg-[#111111]'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-white">{ev.title}</span>
                    <span className="font-mono text-[10px] text-[#FF8A00]">{ev.event_type}</span>
                  </div>
                  <div className="mt-1 text-[11px] text-[#A3A3A3]">
                    {new Date(ev.timestamp).toLocaleTimeString()}
                  </div>
                </button>
              ))}
            </div>

            <div className="rounded-xl border border-[#292929] bg-[#111111] p-5 text-xs">
              {selectedEvent ? (
                <div className="space-y-3">
                  <div className="font-mono text-[11px] text-[#FF8A00]">{selectedEvent.event_type}</div>
                  <div className="text-base font-semibold text-white">{selectedEvent.title}</div>
                  <p className="text-[#A3A3A3] leading-relaxed">{selectedEvent.explanation}</p>
                  {selectedEvent.metrics_snapshot && (
                    <pre className="rounded-lg bg-[#080808] p-3 font-mono text-[11px] text-sky-300 overflow-x-auto">
                      {JSON.stringify(selectedEvent.metrics_snapshot, null, 2)}
                    </pre>
                  )}
                </div>
              ) : (
                <p className="text-[#A3A3A3]">Select an event from the timeline to inspect its metrics.</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Session Comparison */}
      <div className="glass-card rounded-2xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 font-display text-base font-semibold">
            <GitCompare className="h-4 w-4 text-[#FF6B00]" />
            Driver Performance Comparison
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={compareA}
              onChange={(e) => setCompareA(Number(e.target.value))}
              className="rounded-xl border border-[#292929] bg-[#111111] px-3 py-1.5"
            >
              <option value="">Session A</option>
              {sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.session_code} ({s.session_type})
                </option>
              ))}
            </select>
            <span className="text-[#A3A3A3]">vs</span>
            <select
              value={compareB}
              onChange={(e) => setCompareB(Number(e.target.value))}
              className="rounded-xl border border-[#292929] bg-[#111111] px-3 py-1.5"
            >
              <option value="">Session B</option>
              {sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.session_code} ({s.session_type})
                </option>
              ))}
            </select>
            <button
              onClick={runCompare}
              className="rounded-xl bg-[#FF6B00] px-4 py-1.5 font-semibold text-black hover:bg-[#FF8A00]"
            >
              Compare
            </button>
          </div>
        </div>

        {comparison && (
          <div className="space-y-3">
            <div className="text-xs text-[#FF8A00]">{comparison.comparison_note}</div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 text-xs">
              {[
                ['Avg Workload Δ', `${comparison.deltas.avg_workload_delta}%`],
                ['Peak Workload Δ', `${comparison.deltas.peak_workload_delta}%`],
                ['Attention Δ', `${comparison.deltas.avg_attention_delta}%`],
                ['Blink Rate Δ', `${comparison.deltas.avg_blink_rate_delta} bpm`],
                ['Alerts Δ', String(comparison.deltas.alert_count_delta)],
              ].map(([k, v]) => (
                <div key={k} className="rounded-xl border border-[#292929] bg-[#111111] p-3">
                  <div className="text-[#A3A3A3]">{k}</div>
                  <div className="mt-1 font-mono text-base font-bold text-white">{v}</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export const ReportsPage: React.FC = () => {
  const [sessions, setSessions] = useState<any[]>([]);
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    apiRequest<{ sessions: any[] }>('/api/v1/sessions').then((r) => setSessions(r.sessions || []));
  }, []);

  const handleDownload = async (id: number, code: string) => {
    setBusyId(id);
    try {
      await downloadPdfReport(id, code);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">Automatic PDF Report Generator</h1>
        <p className="mt-1 text-xs text-[#A3A3A3]">
          Download branded NYDRIX AI session reports including workload graphs, attention observations, fatigue indicators,
          alert history, and experimental disclaimers.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {sessions.map((s) => (
          <div key={s.id} className="glass-card rounded-2xl p-5 flex flex-col justify-between space-y-4">
            <div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 font-mono text-sm font-bold text-white">
                  <FileText className="h-4 w-4 text-[#FF6B00]" />
                  {s.session_code}
                </span>
                <span className="rounded bg-[#111111] px-2 py-0.5 text-[10px] font-mono text-[#FF8A00]">
                  {s.session_type}
                </span>
              </div>
              <div className="mt-3 space-y-1 text-xs text-[#A3A3A3]">
                <div>Avg Workload: {s.avg_workload ?? '--'}% · Peak: {s.peak_workload ?? '--'}%</div>
                <div>Attention Avg: {s.avg_attention_score ?? '--'}% · Alerts: {s.alert_count}</div>
                <div>{new Date(s.started_at).toLocaleString()}</div>
              </div>
            </div>
            <button
              onClick={() => handleDownload(s.id, s.session_code)}
              disabled={busyId === s.id}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#FF6B00] py-2.5 text-xs font-semibold text-black hover:bg-[#FF8A00] disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              {busyId === s.id ? 'Generating PDF...' : 'Download PDF Report'}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};

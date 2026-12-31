import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiRequest } from '../api/client';

const PIE_COLORS = ['#10B981', '#F59E0B', '#EF4444'];

export const AnalyticsPage: React.FC = () => {
  const [days, setDays] = useState(30);
  const [dataFilter, setDataFilter] = useState<'all' | 'live_only' | 'sample_only'>('all');
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiRequest(`/api/v1/analytics/overview?days=${days}&data_filter=${dataFilter}`)
      .then(setData)
      .finally(() => setLoading(false));
  }, [days, dataFilter]);

  const distData = data
    ? [
        { name: 'LOW', value: data.workload_distribution.LOW || 0 },
        { name: 'MODERATE', value: data.workload_distribution.MODERATE || 0 },
        { name: 'HIGH', value: data.workload_distribution.HIGH || 0 },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold">Analytics & Telemetry Visualisation</h1>
          <p className="text-xs text-[#A3A3A3]">
            Filter stored session metrics by window and clearly separate live webcam data from demonstration samples.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-xs text-white"
          >
            <option value={7}>Last 7 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
          </select>

          <select
            value={dataFilter}
            onChange={(e) => setDataFilter(e.target.value as any)}
            className="rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-xs text-white"
          >
            <option value="all">All Stored Sessions</option>
            <option value="live_only">Live Webcam Only</option>
            <option value="sample_only">Demo / Simulated Only</option>
          </select>
        </div>
      </div>

      {data && (
        <div className="flex flex-wrap gap-3 text-xs">
          <span className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-1 text-emerald-300">
            Live Webcam Sessions: {data.data_origin_breakdown?.live ?? 0}
          </span>
          <span className="rounded-lg border border-[#FF6B00]/40 bg-[#FF6B00]/10 px-3 py-1 text-[#FF8A00]">
            Sample / Simulated Sessions: {data.data_origin_breakdown?.sample_or_sim ?? 0}
          </span>
        </div>
      )}

      {loading ? (
        <div className="text-sm text-[#A3A3A3]">Loading analytics charts...</div>
      ) : !data?.time_series?.length ? (
        <div className="glass-card rounded-2xl p-10 text-center text-sm text-[#A3A3A3]">
          No telemetry records match this filter. Switch filter or complete a Live Monitoring session.
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Workload & Attention */}
          <div className="glass-card rounded-2xl p-6">
            <h2 className="mb-4 font-display text-base font-semibold">Cognitive Workload & Attention Over Time</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.time_series}>
                  <CartesianGrid stroke="#292929" strokeDasharray="3 3" />
                  <XAxis dataKey="time" stroke="#A3A3A3" fontSize={10} />
                  <YAxis domain={[0, 100]} stroke="#A3A3A3" fontSize={10} />
                  <Tooltip contentStyle={{ backgroundColor: '#111', borderColor: '#292929', fontSize: 12 }} />
                  <Line type="monotone" dataKey="workload" name="Est. Workload (%)" stroke="#FF6B00" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="attention" name="Attention (%)" stroke="#38BDF8" strokeWidth={1.8} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Blink Frequency & Fatigue */}
          <div className="glass-card rounded-2xl p-6">
            <h2 className="mb-4 font-display text-base font-semibold">Blink Frequency, Fatigue & Env. Complexity</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.time_series}>
                  <CartesianGrid stroke="#292929" strokeDasharray="3 3" />
                  <XAxis dataKey="time" stroke="#A3A3A3" fontSize={10} />
                  <YAxis stroke="#A3A3A3" fontSize={10} />
                  <Tooltip contentStyle={{ backgroundColor: '#111', borderColor: '#292929', fontSize: 12 }} />
                  <Line type="monotone" dataKey="blink_rate" name="Blink Rate (bpm)" stroke="#10B981" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="fatigue" name="Fatigue Indicator" stroke="#F59E0B" strokeWidth={1.8} dot={false} />
                  <Line type="monotone" dataKey="env_complexity" name="Env. Complexity" stroke="#A855F7" strokeWidth={1.5} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Workload Distribution */}
          <div className="glass-card rounded-2xl p-6">
            <h2 className="mb-4 font-display text-base font-semibold">Workload Classification Distribution</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={distData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={85} label>
                    {distData.map((_, i) => (
                      <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={{ backgroundColor: '#111', borderColor: '#292929', fontSize: 12 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Session Comparison */}
          <div className="glass-card rounded-2xl p-6">
            <h2 className="mb-4 font-display text-base font-semibold">Session Comparison (Avg vs Peak Workload)</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.session_comparison}>
                  <CartesianGrid stroke="#292929" strokeDasharray="3 3" />
                  <XAxis dataKey="session_code" stroke="#A3A3A3" fontSize={10} />
                  <YAxis domain={[0, 100]} stroke="#A3A3A3" fontSize={10} />
                  <Tooltip contentStyle={{ backgroundColor: '#111', borderColor: '#292929', fontSize: 12 }} />
                  <Bar dataKey="avg_workload" name="Avg Workload (%)" fill="#FF6B00" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="peak_workload" name="Peak Workload (%)" fill="#FF8A00" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

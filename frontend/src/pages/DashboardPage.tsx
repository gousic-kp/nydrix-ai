import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  Camera,
  Clock,
  Eye,
  Play,
  ShieldCheck,
  Sparkles,
  Square,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiRequest } from '../api/client';
import { useApp } from '../context/AppContext';

export const DashboardPage: React.FC = () => {
  const { t, liveTelemetry } = useApp();
  const navigate = useNavigate();
  const [data, setData] = useState<any>(null);
  const [includeSample, setIncludeSample] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = async () => {
    try {
      const res = await apiRequest(`/api/v1/analytics/dashboard?include_sample=${includeSample}`);
      setData(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [includeSample]);

  const activeWorkload = liveTelemetry.isMonitoring
    ? liveTelemetry.workloadScore
    : data?.current_metrics?.workload_score;
  const activeClassification = liveTelemetry.isMonitoring
    ? liveTelemetry.classification
    : data?.current_metrics?.classification || 'LOW';
  const activeAttention = liveTelemetry.isMonitoring
    ? liveTelemetry.attentionScore
    : data?.current_metrics?.attention_score;
  const activeFatigue = liveTelemetry.isMonitoring
    ? liveTelemetry.fatigueScore
    : data?.current_metrics?.fatigue_score;
  const activeConfidence = liveTelemetry.isMonitoring
    ? liveTelemetry.confidence
    : data?.current_metrics?.confidence || 0;

  const badgeColor =
    activeClassification === 'HIGH'
      ? 'text-red-400 border-red-500/40 bg-red-500/10'
      : activeClassification === 'MODERATE'
      ? 'text-amber-400 border-amber-500/40 bg-amber-500/10'
      : 'text-emerald-400 border-emerald-500/40 bg-emerald-500/10';

  if (loading) {
    return <div className="p-8 text-sm text-[#A3A3A3]">Loading NYDRIX AI Command Centre...</div>;
  }

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight">NYDRIX Command Centre</h1>
          <p className="mt-1 text-xs text-[#A3A3A3]">
            {t('lbl_experimental_note')}{' '}
            {data?.latest_session?.is_simulated && !liveTelemetry.isMonitoring && (
              <span className="ml-2 rounded bg-[#FF6B00]/15 px-2 py-0.5 text-[10px] font-mono text-[#FF8A00]">
                SHOWING {data.latest_session.session_type}
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-xs text-[#A3A3A3] cursor-pointer">
            <input
              type="checkbox"
              checked={includeSample}
              onChange={(e) => setIncludeSample(e.target.checked)}
              className="accent-[#FF6B00]"
            />
            Include Demo Samples
          </label>

          {liveTelemetry.isMonitoring ? (
            <button
              onClick={() => navigate('/monitoring')}
              className="inline-flex items-center gap-2 rounded-xl border border-red-500/50 bg-red-500/15 px-4 py-2 text-xs font-semibold text-red-300 hover:bg-red-500/25"
            >
              <Square className="h-3.5 w-3.5" /> {t('btn_stop_monitoring')}
            </button>
          ) : (
            <button
              onClick={() => navigate('/monitoring')}
              className="inline-flex items-center gap-2 rounded-xl bg-[#FF6B00] px-4 py-2 text-xs font-semibold text-black hover:bg-[#FF8A00] shadow-orange-sm"
            >
              <Play className="h-3.5 w-3.5" /> {t('btn_start_monitoring')}
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-xs text-red-300">{error}</div>
      )}

      {/* Primary KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="glass-card rounded-2xl p-5">
          <div className="flex items-center justify-between text-xs text-[#A3A3A3]">
            <span>{t('lbl_cognitive_workload')}</span>
            <BrainCircuit className="h-4 w-4 text-[#FF6B00]" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <div className="font-display text-3xl font-bold">
              {activeWorkload !== null && activeWorkload !== undefined ? `${activeWorkload.toFixed(1)}%` : '--'}
            </div>
            <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${badgeColor}`}>
              {activeClassification}
            </span>
          </div>
          <div className="mt-2 text-[11px] text-[#A3A3A3]">
            {t('lbl_ai_confidence')}: {Math.round(activeConfidence * 100)}%
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <div className="flex items-center justify-between text-xs text-[#A3A3A3]">
            <span>{t('lbl_attention_score')}</span>
            <Eye className="h-4 w-4 text-sky-400" />
          </div>
          <div className="mt-3 font-display text-3xl font-bold">
            {activeAttention !== null && activeAttention !== undefined ? `${activeAttention.toFixed(1)}%` : '--'}
          </div>
          <div className="mt-2 text-[11px] text-[#A3A3A3]">
            Zone: {liveTelemetry.isMonitoring ? liveTelemetry.attentionZone : 'Estimated Forward'}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <div className="flex items-center justify-between text-xs text-[#A3A3A3]">
            <span>{t('lbl_fatigue_indicator')}</span>
            <Activity className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <div className="font-display text-3xl font-bold">
              {activeFatigue !== null && activeFatigue !== undefined ? `${activeFatigue.toFixed(1)}%` : '--'}
            </div>
            <span className="text-xs font-mono text-[#A3A3A3]">
              {liveTelemetry.isMonitoring ? liveTelemetry.fatigueLevel : data?.current_metrics?.fatigue_level || 'NORMAL'}
            </span>
          </div>
          <div className="mt-2 text-[11px] text-[#A3A3A3]">Non-diagnostic ocular trend</div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <div className="flex items-center justify-between text-xs text-[#A3A3A3]">
            <span>{t('lbl_camera_status')}</span>
            <Camera className="h-4 w-4 text-[#FF6B00]" />
          </div>
          <div className="mt-3 font-display text-xl font-bold">
            {liveTelemetry.cameraConnected ? 'Connected · Active' : 'Standby'}
          </div>
          <div className="mt-2 flex items-center gap-2 text-[11px] text-[#A3A3A3]">
            <Clock className="h-3.5 w-3.5" />
            <span>
              {t('lbl_session_duration')}:{' '}
              {data?.latest_session ? `${Math.round((data.latest_session.duration_seconds || 0) / 60)} min` : '0 min'}
            </span>
          </div>
        </div>
      </div>

      {/* Workload Trend Chart + Driver Summary */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="glass-card rounded-2xl p-6 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-display text-base font-semibold">Workload & Attention Trend</h2>
              <p className="text-xs text-[#A3A3A3]">
                {data?.latest_session
                  ? `Session ${data.latest_session.session_code} (${data.latest_session.session_type})`
                  : 'No stored sessions yet'}
              </p>
            </div>
            <span className="rounded-lg border border-[#292929] bg-[#111111] px-2.5 py-1 text-[11px] font-mono text-[#FF8A00]">
              {liveTelemetry.isMonitoring ? 'LIVE STREAM' : 'HISTORICAL'}
            </span>
          </div>

          <div className="h-72 w-full">
            {data?.trend?.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.trend}>
                  <defs>
                    <linearGradient id="wlFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#FF6B00" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#FF6B00" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#292929" strokeDasharray="3 3" />
                  <XAxis dataKey="label" stroke="#A3A3A3" fontSize={11} />
                  <YAxis domain={[0, 100]} stroke="#A3A3A3" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#111111',
                      borderColor: '#292929',
                      borderRadius: '12px',
                      fontSize: '12px',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="workload"
                    name="Est. Workload (%)"
                    stroke="#FF6B00"
                    strokeWidth={2}
                    fill="url(#wlFill)"
                  />
                  <Area
                    type="monotone"
                    dataKey="attention"
                    name="Attention (%)"
                    stroke="#38BDF8"
                    strokeWidth={1.6}
                    fill="transparent"
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-[#292929] text-xs text-[#A3A3A3]">
                Start a Live Monitoring session to record real-time cognitive workload curves.
              </div>
            )}
          </div>
        </div>

        {/* Driver Performance & Monitoring Status */}
        <div className="glass-card rounded-2xl p-6 flex flex-col justify-between">
          <div>
            <h2 className="font-display text-base font-semibold">Driver Performance Summary</h2>
            <div className="mt-4 space-y-3 text-xs">
              <div className="flex justify-between border-b border-[#292929] pb-2">
                <span className="text-[#A3A3A3]">{t('lbl_monitoring_status')}</span>
                <span className="font-semibold text-white">
                  {liveTelemetry.isMonitoring ? 'ACTIVE' : 'READY'}
                </span>
              </div>
              <div className="flex justify-between border-b border-[#292929] pb-2">
                <span className="text-[#A3A3A3]">Personal Baseline</span>
                <span className={data?.baseline_calibrated ? 'text-emerald-400' : 'text-amber-400'}>
                  {data?.baseline_calibrated
                    ? `Calibrated (${Math.round((data.baseline_quality || 0) * 100)}%)`
                    : 'Not Calibrated'}
                </span>
              </div>
              <div className="flex justify-between border-b border-[#292929] pb-2">
                <span className="text-[#A3A3A3]">Live Webcam Sessions</span>
                <span className="font-mono text-white">{data?.performance_summary?.live_sessions ?? 0}</span>
              </div>
              <div className="flex justify-between border-b border-[#292929] pb-2">
                <span className="text-[#A3A3A3]">Demo / Simulated Sessions</span>
                <span className="font-mono text-[#FF8A00]">{data?.performance_summary?.sample_sessions ?? 0}</span>
              </div>
              <div className="flex justify-between pb-1">
                <span className="text-[#A3A3A3]">Profile Avg Workload</span>
                <span className="font-mono text-white">
                  {data?.performance_summary?.avg_workload != null
                    ? `${data.performance_summary.avg_workload}%`
                    : '--'}
                </span>
              </div>
            </div>
          </div>

          <button
            onClick={() => navigate('/intelligence')}
            className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl border border-[#292929] bg-[#111111] py-2.5 text-xs font-medium text-white hover:border-[#FF6B00] transition"
          >
            <Sparkles className="h-3.5 w-3.5 text-[#FF6B00]" />
            Open Driver Digital Twin
          </button>
        </div>
      </div>

      {/* Recent Safety Alerts & Recommendations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-display text-base font-semibold">{t('lbl_recent_alerts')}</h2>
            <button onClick={() => navigate('/safety')} className="text-xs text-[#FF8A00] hover:underline">
              Safety Centre
            </button>
          </div>
          {data?.recent_alerts?.length ? (
            <div className="space-y-3">
              {data.recent_alerts.slice(0, 4).map((al: any) => (
                <div key={al.id} className="rounded-xl border border-[#292929] bg-[#111111] p-3.5">
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-2 text-xs font-semibold text-white">
                      <AlertTriangle className="h-3.5 w-3.5 text-[#FF6B00]" />
                      {al.title}
                    </span>
                    <span className="rounded bg-[#FF6B00]/15 px-2 py-0.5 text-[10px] font-mono text-[#FF8A00]">
                      {al.level}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-[#A3A3A3]">{al.message}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#A3A3A3]">No recent safety alerts recorded.</p>
          )}
        </div>

        <div className="glass-card rounded-2xl p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-display text-base font-semibold">{t('lbl_recommendations')}</h2>
            <ShieldCheck className="h-4 w-4 text-[#FF6B00]" />
          </div>
          {data?.recommendations?.length ? (
            <div className="space-y-3">
              {data.recommendations.map((rec: any) => (
                <div key={rec.id} className="rounded-xl border border-[#292929] bg-[#111111] p-3.5">
                  <div className="text-xs font-semibold text-white">{rec.title}</div>
                  <p className="mt-1 text-xs text-[#A3A3A3]">{rec.action_text}</p>
                  <div className="mt-1.5 text-[10px] text-[#FF8A00]">{rec.rationale}</div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#A3A3A3]">
              Complete a monitoring session to generate personalized safety recommendations.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};

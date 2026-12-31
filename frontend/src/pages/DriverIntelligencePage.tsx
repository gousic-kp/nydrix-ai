import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, RefreshCw, ShieldCheck, Sliders, UserCheck } from 'lucide-react';
import { apiRequest } from '../api/client';

export const DriverIntelligencePage: React.FC = () => {
  const navigate = useNavigate();
  const [twin, setTwin] = useState<any>(null);
  const [baseline, setBaseline] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const [twinRes, baseRes] = await Promise.all([
        apiRequest('/api/v1/analytics/digital-twin'),
        apiRequest('/api/v1/baseline'),
      ]);
      setTwin(twinRes);
      setBaseline(baseRes);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  if (loading) return <div className="p-6 text-sm text-[#A3A3A3]">Loading Driver Digital Twin...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold">Driver Intelligence & Digital Twin</h1>
          <p className="text-xs text-[#A3A3A3]">{twin?.transparency_note}</p>
        </div>
        <button
          onClick={() => navigate('/monitoring')}
          className="inline-flex items-center gap-2 rounded-xl bg-[#FF6B00] px-4 py-2 text-xs font-semibold text-black hover:bg-[#FF8A00]"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Recalibrate via Live Camera
        </button>
      </div>

      {/* Profile + Personal Baseline */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6 space-y-4">
          <div className="flex items-center gap-2.5 text-[#FF6B00]">
            <UserCheck className="h-5 w-5" />
            <h2 className="font-display text-lg font-semibold text-white">Driver Profile</h2>
          </div>
          <div className="grid grid-cols-2 gap-4 text-xs">
            <div className="rounded-xl bg-[#111111] border border-[#292929] p-3.5">
              <div className="text-[#A3A3A3]">Driver</div>
              <div className="mt-1 font-semibold text-white">{twin?.driver?.full_name}</div>
            </div>
            <div className="rounded-xl bg-[#111111] border border-[#292929] p-3.5">
              <div className="text-[#A3A3A3]">Vehicle</div>
              <div className="mt-1 font-semibold text-white">{twin?.driver?.vehicle_type}</div>
            </div>
            <div className="rounded-xl bg-[#111111] border border-[#292929] p-3.5">
              <div className="text-[#A3A3A3]">Avg Est. Workload</div>
              <div className="mt-1 font-mono text-lg font-bold text-[#FF8A00]">
                {twin?.driver?.avg_estimated_workload != null ? `${twin.driver.avg_estimated_workload}%` : '--'}
              </div>
            </div>
            <div className="rounded-xl bg-[#111111] border border-[#292929] p-3.5">
              <div className="text-[#A3A3A3]">Avg Attention Consistency</div>
              <div className="mt-1 font-mono text-lg font-bold text-sky-400">
                {twin?.driver?.avg_attention_score != null ? `${twin.driver.avg_attention_score}%` : '--'}
              </div>
            </div>
          </div>
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3.5 text-xs text-[#A3A3A3]">
            Total Sessions: <strong className="text-white">{twin?.driver?.total_sessions ?? 0}</strong> · Total
            Monitoring: <strong className="text-white">{twin?.driver?.total_monitoring_minutes ?? 0} min</strong>
          </div>
        </div>

        {/* Personal Cognitive Baseline Card */}
        <div className="glass-card rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5 text-[#FF6B00]">
              <Sliders className="h-5 w-5" />
              <h2 className="font-display text-lg font-semibold text-white">Personal Cognitive Baseline</h2>
            </div>
            <span className="rounded-full border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] text-emerald-400">
              {baseline?.active?.status || 'UNCALIBRATED'}
            </span>
          </div>

          {baseline?.active ? (
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between border-b border-[#292929] pb-2">
                <span className="text-[#A3A3A3]">Calibration Quality</span>
                <span className="font-mono text-white">{Math.round(baseline.active.calibration_quality * 100)}%</span>
              </div>
              <div className="flex justify-between border-b border-[#292929] pb-2">
                <span className="text-[#A3A3A3]">Baseline Eye Aspect Ratio (EAR)</span>
                <span className="font-mono text-white">{baseline.active.baseline_ear}</span>
              </div>
              <div className="flex justify-between border-b border-[#292929] pb-2">
                <span className="text-[#A3A3A3]">Baseline Blink Frequency</span>
                <span className="font-mono text-white">{baseline.active.baseline_blink_rate} bpm</span>
              </div>
              <div className="flex justify-between border-b border-[#292929] pb-2">
                <span className="text-[#A3A3A3]">Typical Head Movement Index</span>
                <span className="font-mono text-white">{baseline.active.baseline_head_movement}</span>
              </div>
              <div className="flex justify-between pb-1">
                <span className="text-[#A3A3A3]">Last Calibrated</span>
                <span className="font-mono text-[#A3A3A3]">
                  {new Date(baseline.active.calibrated_at).toLocaleString()}
                </span>
              </div>
            </div>
          ) : (
            <p className="text-xs text-[#A3A3A3]">
              No personal calibration saved yet. Visit Live Monitoring to capture a resting baseline.
            </p>
          )}
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3 text-[11px] text-[#A3A3A3]">
            {baseline?.disclaimer}
          </div>
        </div>
      </div>

      {/* Historical Pattern Comparison & Recommendations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <div className="mb-4 flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#FF6B00]" />
            <h3 className="font-display text-base font-semibold">Recent Session Patterns</h3>
          </div>
          <div className="space-y-2.5">
            {twin?.recent_sessions?.map((s: any) => (
              <div key={s.id} className="flex items-center justify-between rounded-xl border border-[#292929] bg-[#111111] px-4 py-3 text-xs">
                <div>
                  <div className="font-semibold text-white">{s.session_code}</div>
                  <div className="text-[11px] text-[#A3A3A3]">{s.session_type}</div>
                </div>
                <div className="text-right font-mono">
                  <div className="text-[#FF8A00]">WL: {s.avg_workload ?? '--'}%</div>
                  <div className="text-[#A3A3A3]">Att: {s.avg_attention_score ?? '--'}%</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-6">
          <div className="mb-4 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[#FF6B00]" />
            <h3 className="font-display text-base font-semibold">Personalised Guidance</h3>
          </div>
          <div className="space-y-3">
            {twin?.recommendations?.map((r: any) => (
              <div key={r.id} className="rounded-xl border border-[#292929] bg-[#111111] p-3.5 text-xs">
                <div className="font-semibold text-white">{r.title}</div>
                <p className="mt-1 text-[#A3A3A3]">{r.action_text}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

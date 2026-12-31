import React, { useEffect, useState } from 'react';
import { AlertTriangle, ShieldAlert, TrendingUp } from 'lucide-react';
import { apiRequest } from '../api/client';

export const PredictivePage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest('/api/v1/analytics/predictive')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-6 text-sm text-[#A3A3A3]">Analyzing recent workload trajectories...</div>;

  const riskColor =
    data?.risk_category === 'HIGH'
      ? 'border-red-500/40 bg-red-500/10 text-red-400'
      : data?.risk_category === 'ELEVATED'
      ? 'border-amber-500/40 bg-amber-500/10 text-amber-400'
      : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-400';

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">Predictive Cognitive Overload</h1>
        <p className="mt-1 text-xs text-[#A3A3A3]">{data?.disclaimer}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-[#A3A3A3]">Current Workload</div>
          <div className="mt-2 font-display text-3xl font-bold">
            {data?.current_workload != null ? `${data.current_workload}%` : '--'}
          </div>
          <div className="mt-1 text-[11px] text-[#A3A3A3]">
            {data?.session_code ? `Session ${data.session_code}` : 'No session'}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-[#A3A3A3]">Recent Trend</div>
          <div className="mt-2 flex items-center gap-2 font-display text-2xl font-bold text-[#FF8A00]">
            <TrendingUp className="h-5 w-5" />
            {data?.trend_direction}
          </div>
          <div className="mt-1 text-[11px] font-mono text-[#A3A3A3]">Slope: {data?.slope_per_step ?? 0} / step</div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-[#A3A3A3]">Short-Term Risk Category</div>
          <div className="mt-2">
            <span className={`inline-block rounded-xl border px-3 py-1 text-sm font-bold ${riskColor}`}>
              {data?.risk_category}
            </span>
          </div>
          <div className="mt-2 text-[11px] text-[#A3A3A3]">Risk Index: {data?.risk_score ?? 0}/100</div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <div className="text-xs text-[#A3A3A3]">Trend Confidence</div>
          <div className="mt-2 font-display text-3xl font-bold">
            {Math.round((data?.confidence || 0) * 100)}%
          </div>
          <div className="mt-1 text-[11px] text-[#A3A3A3]">Probabilistic trend indicator</div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-3 flex items-center gap-2 font-display text-base font-semibold">
            <AlertTriangle className="h-4 w-4 text-[#FF6B00]" />
            Contributing Observations
          </h2>
          <ul className="space-y-2.5 text-xs text-[#A3A3A3]">
            {(data?.contributing_observations || []).map((obs: string, i: number) => (
              <li key={i} className="rounded-xl border border-[#292929] bg-[#111111] p-3 text-white">
                {obs}
              </li>
            ))}
          </ul>
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-3 flex items-center gap-2 font-display text-base font-semibold">
            <ShieldAlert className="h-4 w-4 text-[#FF6B00]" />
            Preventative Action Recommendation
          </h2>
          <div className="rounded-xl border border-[#FF6B00]/30 bg-[#FF6B00]/10 p-4 text-sm leading-relaxed text-white">
            {data?.recommendation}
          </div>
          <p className="mt-3 text-[11px] text-[#A3A3A3]">
            Predictions are computed from observed trend slopes and high-workload frequencies; they are not guaranteed
            outcomes.
          </p>
        </div>
      </div>
    </div>
  );
};

import React, { useEffect, useState } from 'react';
import { Eye } from 'lucide-react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiRequest } from '../api/client';

export const AttentionHeatmapPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest('/api/v1/analytics/attention-heatmap')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-6 text-sm text-[#A3A3A3]">Loading estimated attention heatmap...</div>;

  const zones = data?.zones || { FORWARD: 0, LEFT: 0, RIGHT: 0, DOWNWARD: 0 };
  const total = Math.max(1, Object.values(zones).reduce((a: number, b: any) => a + Number(b), 0));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">Driver Attention Heatmap</h1>
        <p className="mt-1 text-xs text-[#A3A3A3]">{data?.disclaimer}</p>
      </div>

      {/* 4 Attention Zones */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {(['FORWARD', 'LEFT', 'RIGHT', 'DOWNWARD'] as const).map((zone) => {
          const count = zones[zone] || 0;
          const pct = Math.round((count / total) * 100);
          return (
            <div key={zone} className="glass-card rounded-2xl p-5">
              <div className="flex items-center justify-between text-xs text-[#A3A3A3]">
                <span>{zone} Zone</span>
                <Eye className="h-4 w-4 text-[#FF6B00]" />
              </div>
              <div className="mt-2 font-display text-3xl font-bold">{pct}%</div>
              <div className="mt-2 h-1.5 rounded-full bg-[#111111]">
                <div className="h-1.5 rounded-full bg-[#FF6B00]" style={{ width: `${pct}%` }} />
              </div>
              <div className="mt-1.5 text-[11px] text-[#A3A3A3]">{count} intervals</div>
            </div>
          );
        })}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Spatial Gaze Distribution Grid */}
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-3 font-display text-base font-semibold">Estimated Gaze & Head Direction Map</h2>
          <div className="relative mx-auto aspect-video w-full rounded-xl border border-[#292929] bg-[#0b0b0b] overflow-hidden">
            <svg viewBox="-1 -1 2 2" className="h-full w-full">
              <line x1="-1" y1="0" x2="1" y2="0" stroke="#292929" strokeWidth="0.015" />
              <line x1="0" y1="-1" x2="0" y2="1" stroke="#292929" strokeWidth="0.015" />
              <rect x="-0.32" y="-0.32" width="0.64" height="0.64" fill="none" stroke="#FF6B00" strokeOpacity="0.4" strokeWidth="0.015" strokeDasharray="0.04 0.04" />
              {(data?.points || []).map((pt: any, idx: number) => (
                <circle
                  key={idx}
                  cx={pt.x}
                  cy={-pt.y}
                  r="0.055"
                  fill={pt.zone === 'FORWARD' ? '#10B981' : '#FF6B00'}
                  fillOpacity="0.45"
                />
              ))}
            </svg>
            <div className="absolute top-2 left-1/2 -translate-x-1/2 text-[10px] font-mono text-[#A3A3A3]">FORWARD WINDSHIELD</div>
            <div className="absolute bottom-2 left-1/2 -translate-x-1/2 text-[10px] font-mono text-[#FF8A00]">DOWNWARD / CABIN</div>
            <div className="absolute left-2 top-1/2 -translate-y-1/2 text-[10px] font-mono text-[#A3A3A3]">LEFT</div>
            <div className="absolute right-2 top-1/2 -translate-y-1/2 text-[10px] font-mono text-[#A3A3A3]">RIGHT</div>
          </div>
        </div>

        {/* Attention Consistency Graph */}
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-3 font-display text-base font-semibold">Attention Consistency Timeline</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data?.timeline || []}>
                <CartesianGrid stroke="#292929" strokeDasharray="3 3" />
                <XAxis dataKey="time" stroke="#A3A3A3" fontSize={10} />
                <YAxis domain={[0, 100]} stroke="#A3A3A3" fontSize={10} />
                <Tooltip contentStyle={{ backgroundColor: '#111', borderColor: '#292929', fontSize: 12 }} />
                <Area type="monotone" dataKey="consistency" name="Consistency (%)" stroke="#38BDF8" fill="#38BDF8" fillOpacity={0.18} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};

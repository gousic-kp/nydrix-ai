import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  CloudRain,
  Cpu,
  Minimize2,
  Navigation,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useApp } from '../context/AppContext';

export const NavigationPage: React.FC = () => {
  const [navData, setNavData] = useState<any>(null);
  const [selectedRoute, setSelectedRoute] = useState<any>(null);
  const [envSim, setEnvSim] = useState<any>(null);
  const [traffic, setTraffic] = useState('Moderate');
  const [weather, setWeather] = useState('Clear');
  const [visibility, setVisibility] = useState('Good');

  useEffect(() => {
    apiRequest('/api/v1/scenarios/navigation-context').then((res) => {
      setNavData(res);
      if (res.routes?.length) setSelectedRoute(res.routes[0]);
    });
  }, []);

  const evaluateEnv = async () => {
    const res = await apiRequest('/api/v1/scenarios/environmental-risk', {
      method: 'POST',
      body: JSON.stringify({
        traffic_status: traffic,
        weather_status: weather,
        visibility_status: visibility,
        road_complexity: selectedRoute?.traffic_complexity === 'Light' ? 'Standard Highway' : 'Dense Multi-Lane Urban',
        journey_duration_minutes: selectedRoute?.estimated_duration_min || 30,
        navigation_complexity: 0.45,
      }),
    });
    setEnvSim(res);
  };

  useEffect(() => {
    evaluateEnv();
  }, [traffic, weather, visibility, selectedRoute]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">Navigation & Environmental Intelligence</h1>
          <p className="mt-1 text-xs text-[#A3A3A3]">{navData?.notice}</p>
        </div>
        <span className="rounded-full border border-[#FF6B00]/40 bg-[#FF6B00]/10 px-3 py-1 text-xs font-mono text-[#FF8A00]">
          {navData?.source_mode || 'DEMONSTRATION_DATA'}
        </span>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Routes List */}
        <div className="glass-card rounded-2xl p-6 space-y-3">
          <div className="flex items-center gap-2 font-display text-base font-semibold">
            <Navigation className="h-4 w-4 text-[#FF6B00]" />
            Route Previews (Demo)
          </div>
          {(navData?.routes || []).map((r: any) => (
            <button
              key={r.id}
              onClick={() => setSelectedRoute(r)}
              className={`w-full text-left rounded-xl border p-4 transition ${
                selectedRoute?.id === r.id
                  ? 'border-[#FF6B00] bg-[#FF6B00]/10'
                  : 'border-[#292929] bg-[#111111]'
              }`}
            >
              <div className="text-sm font-semibold text-white">{r.name}</div>
              <div className="mt-1 flex gap-3 text-xs text-[#A3A3A3]">
                <span>{r.distance_km} km</span>
                <span>·</span>
                <span>{r.estimated_duration_min} min</span>
                <span>·</span>
                <span className="text-[#FF8A00]">{r.traffic_complexity}</span>
              </div>
            </button>
          ))}
        </div>

        {/* Route Checkpoints */}
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 font-display text-base font-semibold">Route Complexity Checkpoints</h2>
          {selectedRoute ? (
            <div className="space-y-3">
              {selectedRoute.checkpoints.map((cp: any, i: number) => (
                <div key={i} className="flex items-center justify-between rounded-xl border border-[#292929] bg-[#111111] px-4 py-3 text-xs">
                  <div>
                    <div className="font-semibold text-white">{cp.name}</div>
                    <div className="text-[#A3A3A3]">ETA +{cp.eta_min} min</div>
                  </div>
                  <span className="rounded bg-[#FF6B00]/15 px-2 py-0.5 font-mono text-[#FF8A00]">
                    {cp.complexity}
                  </span>
                </div>
              ))}
            </div>
          ) : null}
        </div>

        {/* Environmental Risk Intelligence Simulator */}
        <div className="glass-card rounded-2xl p-6 space-y-4">
          <div className="flex items-center gap-2 font-display text-base font-semibold">
            <CloudRain className="h-4 w-4 text-sky-400" />
            Environmental Risk Intelligence
          </div>
          <div className="space-y-2.5 text-xs">
            <select value={traffic} onChange={(e) => setTraffic(e.target.value)} className="w-full rounded-xl border border-[#292929] bg-[#111111] p-2.5">
              <option>Light</option>
              <option>Moderate</option>
              <option>Heavy</option>
              <option>Severe Congestion</option>
            </select>
            <select value={weather} onChange={(e) => setWeather(e.target.value)} className="w-full rounded-xl border border-[#292929] bg-[#111111] p-2.5">
              <option>Clear</option>
              <option>Overcast</option>
              <option>Rain</option>
              <option>Heavy Rain</option>
              <option>Dense Fog</option>
            </select>
            <select value={visibility} onChange={(e) => setVisibility(e.target.value)} className="w-full rounded-xl border border-[#292929] bg-[#111111] p-2.5">
              <option>Good</option>
              <option>Moderate</option>
              <option>Reduced</option>
              <option>Severe (&lt; 150 m)</option>
            </select>
          </div>
          {envSim && (
            <div className="rounded-xl border border-[#292929] bg-[#111111] p-4 text-xs space-y-1.5">
              <div className="flex justify-between">
                <span className="text-[#A3A3A3]">Complexity Score</span>
                <span className="font-mono font-bold text-[#FF8A00]">{envSim.complexity_score} / 100</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#A3A3A3]">Contextual Contribution</span>
                <span className="font-mono text-white">+{envSim.contextual_workload_contribution} pts</span>
              </div>
              <div className="text-[11px] text-[#A3A3A3] pt-1">{envSim.notice}</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export const FocusModePage: React.FC = () => {
  const { focusMode, setFocusMode, liveTelemetry } = useApp();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold">Focus Mode — Distraction Reduction</h1>
          <p className="text-xs text-[#A3A3A3]">
            Hides secondary dashboard widgets and prioritizes critical safety alerts and essential route context without modifying vehicle controls.
          </p>
        </div>
        <button
          onClick={() => setFocusMode(!focusMode)}
          className={`inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-xs font-semibold transition ${
            focusMode ? 'bg-red-500 text-white' : 'bg-[#FF6B00] text-black hover:bg-[#FF8A00]'
          }`}
        >
          <Minimize2 className="h-4 w-4" />
          {focusMode ? 'Deactivate Focus Mode' : 'Activate Focus Mode'}
        </button>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <div className="text-xs text-[#A3A3A3]">Current Estimated Workload</div>
          <div className="mt-2 font-display text-5xl font-bold text-[#FF8A00]">
            {liveTelemetry.workloadScore != null ? `${liveTelemetry.workloadScore}%` : 'Standby'}
          </div>
          <div className="mt-2 text-xs text-[#A3A3A3]">Classification: {liveTelemetry.classification}</div>
        </div>

        <div className="glass-card rounded-2xl p-6">
          <div className="text-xs text-[#A3A3A3]">Essential Navigation Context (Demo)</div>
          <div className="mt-2 font-display text-xl font-semibold text-white">Next Checkpoint: 8 min</div>
          <div className="mt-2 text-xs text-[#A3A3A3]">Keep eyes forward · Non-critical alerts deferred</div>
        </div>
      </div>
    </div>
  );
};

export const SafetyCentrePage: React.FC = () => {
  const [alerts, setAlerts] = useState<any[]>([]);
  const [health, setHealth] = useState<any>(null);
  const [dashboard, setDashboard] = useState<any>(null);

  const loadAll = async () => {
    const [alRes, hRes, dRes] = await Promise.all([
      apiRequest<{ alerts: any[] }>('/api/v1/alerts'),
      apiRequest('/api/v1/sensor-health'),
      apiRequest('/api/v1/analytics/dashboard'),
    ]);
    setAlerts(alRes.alerts || []);
    setHealth(hRes);
    setDashboard(dRes);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const acknowledge = async (id: number) => {
    await apiRequest(`/api/v1/alerts/${id}/acknowledge`, { method: 'POST' });
    loadAll();
  };

  const resolve = async (id: number) => {
    await apiRequest(`/api/v1/alerts/${id}/resolve`, { method: 'POST' });
    loadAll();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold">Safety Centre & AI Sensor Health Monitor</h1>
        <p className="text-xs text-[#A3A3A3]">
          Adaptive safety advisories, non-diagnostic fatigue status, and hardware/vision model reliability checks.
        </p>
      </div>

      {/* Sensor Health Monitor */}
      <div className="glass-card rounded-2xl p-6">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2 font-display text-base font-semibold">
            <Cpu className="h-5 w-5 text-[#FF6B00]" />
            AI Sensor & Pipeline Health Monitor
          </div>
          <span
            className={`rounded-full px-3 py-0.5 text-xs font-mono ${
              health?.system_health === 'HEALTHY'
                ? 'bg-emerald-500/15 text-emerald-400'
                : 'bg-red-500/15 text-red-400'
            }`}
          >
            {health?.system_health || 'CHECKING'}
          </span>
        </div>

        {health?.warning && (
          <div className="mb-4 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
            {health.warning}
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3.5">
            <div className="text-[#A3A3A3]">MediaPipe FaceLandmarker</div>
            <div className="mt-1 font-semibold text-white">
              {health?.cv_pipeline?.model_available ? 'Loaded & Ready' : 'Unavailable'}
            </div>
          </div>
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3.5">
            <div className="text-[#A3A3A3]">Camera Permission</div>
            <div className="mt-1 font-semibold text-white">
              {health?.camera_permission_recorded ? 'Granted' : 'Awaiting User Permission'}
            </div>
          </div>
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3.5">
            <div className="text-[#A3A3A3]">Last Live Signal Quality</div>
            <div className="mt-1 font-mono text-white">
              {health?.last_live_session_quality != null ? `${Math.round(health.last_live_session_quality * 100)}%` : 'No live session yet'}
            </div>
          </div>
          <div className="rounded-xl border border-[#292929] bg-[#111111] p-3.5">
            <div className="text-[#A3A3A3]">Fatigue Indicator (Latest)</div>
            <div className="mt-1 font-mono text-amber-400">
              {dashboard?.current_metrics?.fatigue_score != null
                ? `${dashboard.current_metrics.fatigue_score}% (${dashboard.current_metrics.fatigue_level})`
                : '--'}
            </div>
          </div>
        </div>
      </div>

      {/* Alert History & Interventions */}
      <div className="glass-card rounded-2xl p-6">
        <div className="mb-4 flex items-center gap-2 font-display text-base font-semibold">
          <ShieldAlert className="h-5 w-5 text-[#FF6B00]" />
          Adaptive Safety Alert History & Explanations
        </div>

        {!alerts.length ? (
          <div className="flex items-center gap-2 text-xs text-[#A3A3A3]">
            <ShieldCheck className="h-4 w-4 text-emerald-400" /> No safety alerts recorded.
          </div>
        ) : (
          <div className="space-y-3">
            {alerts.map((al) => (
              <div key={al.id} className="rounded-xl border border-[#292929] bg-[#111111] p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-semibold text-white">
                    <AlertTriangle className="h-4 w-4 text-[#FF6B00]" />
                    {al.title}
                    <span className="rounded bg-[#FF6B00]/15 px-2 py-0.5 font-mono text-[10px] text-[#FF8A00]">
                      {al.level}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {!al.is_acknowledged && (
                      <button
                        onClick={() => acknowledge(al.id)}
                        className="rounded-lg border border-[#292929] px-2.5 py-1 hover:border-[#FF6B00]"
                      >
                        Acknowledge
                      </button>
                    )}
                    {!al.is_resolved ? (
                      <button
                        onClick={() => resolve(al.id)}
                        className="rounded-lg bg-[#FF6B00] px-2.5 py-1 font-semibold text-black"
                      >
                        Resolve
                      </button>
                    ) : (
                      <span className="flex items-center gap-1 text-emerald-400">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Resolved
                      </span>
                    )}
                  </div>
                </div>
                <p className="mt-1.5 text-[#A3A3A3]">{al.message}</p>
                {al.explanation && (
                  <p className="mt-1 text-[11px] text-[#FF8A00]">Explanation: {al.explanation}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

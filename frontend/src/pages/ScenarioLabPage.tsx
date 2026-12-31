import React, { useEffect, useRef, useState } from 'react';
import { FlaskConical, Pause, Play, RotateCcw, Square } from 'lucide-react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiRequest } from '../api/client';

export const ScenarioLabPage: React.FC = () => {
  const [scenarios, setScenarios] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [running, setRunning] = useState(false);
  const [paused, setPaused] = useState(false);
  const [stepIndex, setStepIndex] = useState(0);
  const [history, setHistory] = useState<any[]>([]);
  const [latestTick, setLatestTick] = useState<any>(null);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    apiRequest<{ scenarios: any[] }>('/api/v1/scenarios').then((res) => {
      setScenarios(res.scenarios || []);
      if (res.scenarios?.length) setSelectedId(res.scenarios[0].id);
    });
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
    };
  }, []);

  useEffect(() => {
    if (!running || paused || !selectedId) {
      if (timerRef.current) window.clearInterval(timerRef.current);
      return;
    }

    timerRef.current = window.setInterval(async () => {
      setStepIndex((prev) => {
        const next = prev + 1;
        apiRequest('/api/v1/scenarios/simulate-tick', {
          method: 'POST',
          body: JSON.stringify({ scenario_id: selectedId, elapsed_seconds: next * 2, step_index: next }),
        }).then((tick) => {
          setLatestTick(tick);
          setHistory((h) => [
            ...h.slice(-29),
            {
              step: `${next * 2}s`,
              workload: tick.simulated_workload,
              attention: tick.simulated_attention,
              env: tick.simulated_environmental_complexity,
            },
          ]);
        });
        return next;
      });
    }, 1000);

    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
    };
  }, [running, paused, selectedId]);

  const activeScenario = scenarios.find((s) => s.id === selectedId);

  const resetSim = () => {
    setRunning(false);
    setPaused(false);
    setStepIndex(0);
    setHistory([]);
    setLatestTick(null);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="font-display text-2xl font-bold">Scenario Lab</h1>
            <span className="rounded-full border border-[#FF6B00]/50 bg-[#FF6B00]/15 px-3 py-0.5 text-[11px] font-mono font-bold text-[#FF8A00]">
              ISOLATED · SIMULATED ONLY
            </span>
          </div>
          <p className="mt-1 text-xs text-[#A3A3A3]">
            All measurements in Scenario Lab are strictly SIMULATED and never mixed with real webcam monitoring data.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => {
              setRunning(true);
              setPaused(false);
            }}
            disabled={!selectedId || (running && !paused)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#FF6B00] px-4 py-2 text-xs font-semibold text-black hover:bg-[#FF8A00] disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" /> Start Simulation
          </button>
          <button
            onClick={() => setPaused(!paused)}
            disabled={!running}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-xs font-medium text-white disabled:opacity-50"
          >
            <Pause className="h-3.5 w-3.5" /> {paused ? 'Resume' : 'Pause'}
          </button>
          <button
            onClick={() => setRunning(false)}
            disabled={!running}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-xs font-medium text-white disabled:opacity-50"
          >
            <Square className="h-3.5 w-3.5" /> Stop
          </button>
          <button
            onClick={resetSim}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-xs font-medium text-[#A3A3A3] hover:text-white"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset
          </button>
        </div>
      </div>

      {/* 9 Scenario Cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {scenarios.map((sc) => (
          <button
            key={sc.id}
            onClick={() => {
              resetSim();
              setSelectedId(sc.id);
            }}
            className={`text-left rounded-2xl border p-4 transition ${
              selectedId === sc.id
                ? 'border-[#FF6B00] bg-[#FF6B00]/10 shadow-orange-sm'
                : 'border-[#292929] bg-[#171717] hover:border-[#FF6B00]/40'
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="font-display text-sm font-semibold text-white">{sc.name}</span>
              <span className="rounded bg-[#111111] px-2 py-0.5 text-[10px] font-mono text-[#FF8A00]">
                {sc.risk_profile}
              </span>
            </div>
            <p className="mt-1.5 text-xs text-[#A3A3A3] line-clamp-2">{sc.description}</p>
            <div className="mt-2.5 flex flex-wrap gap-2 text-[10px] font-mono text-[#A3A3A3]">
              <span>Traffic: {sc.traffic_level}</span>
              <span>·</span>
              <span>Weather: {sc.weather}</span>
            </div>
          </button>
        ))}
      </div>

      {/* Live Simulated Output */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="glass-card rounded-2xl p-6 lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-base font-semibold">
              {activeScenario?.name || 'Select a scenario'} — Live Simulated Telemetry
            </h2>
            <span className="rounded bg-[#FF6B00]/15 px-2 py-0.5 text-[10px] font-mono text-[#FF8A00]">
              SIMULATED
            </span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={history}>
                <CartesianGrid stroke="#292929" strokeDasharray="3 3" />
                <XAxis dataKey="step" stroke="#A3A3A3" fontSize={10} />
                <YAxis domain={[0, 100]} stroke="#A3A3A3" fontSize={10} />
                <Tooltip contentStyle={{ backgroundColor: '#111', borderColor: '#292929', fontSize: 12 }} />
                <Area type="monotone" dataKey="workload" name="SIMULATED Workload (%)" stroke="#FF6B00" fill="#FF6B00" fillOpacity={0.22} />
                <Area type="monotone" dataKey="attention" name="SIMULATED Attention (%)" stroke="#38BDF8" fill="transparent" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-6 space-y-3 text-xs">
          <div className="flex items-center gap-2 font-semibold text-[#FF8A00]">
            <FlaskConical className="h-4 w-4" />
            SIMULATED METRICS
          </div>
          <div className="flex justify-between">
            <span className="text-[#A3A3A3]">Simulated Workload</span>
            <span className="font-mono text-white">
              {latestTick ? `${latestTick.simulated_workload}% (${latestTick.simulated_classification})` : '--'}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-[#A3A3A3]">Environmental Complexity</span>
            <span className="font-mono text-white">
              {latestTick ? `${latestTick.simulated_environmental_complexity}/100` : '--'}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-[#A3A3A3]">Simulated Attention</span>
            <span className="font-mono text-sky-400">
              {latestTick ? `${latestTick.simulated_attention}%` : '--'}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-[#A3A3A3]">Simulated Blink Rate</span>
            <span className="font-mono text-white">
              {latestTick ? `${latestTick.simulated_blink_rate} bpm` : '--'}
            </span>
          </div>
          {latestTick?.simulated_alert && (
            <div className="mt-3 rounded-xl border border-[#FF6B00]/40 bg-[#FF6B00]/10 p-3">
              <div className="font-semibold text-[#FF8A00]">{latestTick.simulated_alert.title}</div>
              <div className="mt-1 text-[#A3A3A3]">{latestTick.simulated_alert.message}</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

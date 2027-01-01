import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Database,
  Download,
  RefreshCw,
  Upload,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiRequest, getAuthToken } from '../api/client';

const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');

interface DatasetOverview {
  dataset_path: string;
  total_rows: number;
  feature_columns: string[];
  class_distribution: Record<string, number>;
  origin_breakdown: Record<string, number>;
  evaluation: {
    model_name: string;
    total_samples: number;
    train_samples: number;
    test_samples: number;
    accuracy: number;
    macro_f1: number;
    labels: string[];
    confusion_matrix: number[][];
    feature_importances: { feature: string; importance: number }[];
    last_trained_at: string;
  };
  preview_rows: Record<string, any>[];
  disclaimer: string;
}

export const DatasetPage: React.FC = () => {
  const [data, setData] = useState<DatasetOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [training, setTraining] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  const loadOverview = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await apiRequest<DatasetOverview>('/api/v1/dataset/overview');
      setData(res);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to load dataset overview.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  const handleRetrain = async (includeLiveSessions: boolean) => {
    setTraining(true);
    setErrorMsg('');
    setStatusMsg('');
    try {
      const res = await apiRequest<{
        success: boolean;
        live_rows_included: number;
        evaluation: DatasetOverview['evaluation'];
      }>(`/api/v1/dataset/train?include_live_sessions=${includeLiveSessions}`, {
        method: 'POST',
      });
      await loadOverview();
      setStatusMsg(
        `Model retrained cleanly (${res.evaluation.total_samples} samples, ` +
          `${res.live_rows_included} live telemetry rows included). Accuracy: ${Math.round(
            res.evaluation.accuracy * 100
          )}%.`
      );
    } catch (err: any) {
      setErrorMsg(err?.message || 'Training failed.');
    } finally {
      setTraining(false);
    }
  };

  const handleDownloadCsv = async () => {
    setErrorMsg('');
    try {
      const token = getAuthToken();
      const res = await fetch(`${API_BASE}/api/v1/dataset/export`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error(`Export failed (${res.status})`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'driver_cognitive_dataset.csv';
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to download dataset CSV.');
    }
  };

  const handleUploadCsv = async (file: File | null) => {
    if (!file) return;
    setUploading(true);
    setErrorMsg('');
    setStatusMsg('');
    try {
      const form = new FormData();
      form.append('file', file);
      const token = getAuthToken();
      const res = await fetch(`${API_BASE}/api/v1/dataset/upload-csv`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: form,
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json?.detail || 'CSV upload failed');
      await loadOverview();
      setStatusMsg(`Uploaded "${file.name}" (${json.added_rows} rows) and updated ML classifier.`);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to upload CSV dataset.');
    } finally {
      setUploading(false);
    }
  };

  const evalData = data?.evaluation;
  const featureData = evalData
    ? evalData.feature_importances.map((item) => ({
        feature: item.feature.replace(/_/g, ' '),
        importance: Number((item.importance * 100).toFixed(1)),
      }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold flex items-center gap-2">
            <Database className="h-6 w-6 text-[#FF6B00]" />
            Driver Cognitive Dataset & ML Lab
          </h1>
          <p className="text-xs text-[#A3A3A3]">
            Structured eye-closure & cognitive workload training dataset, RandomForest evaluation metrics, and CSV import/export.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => handleRetrain(false)}
            disabled={training}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-xs font-semibold text-white hover:border-[#FF6B00] disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 text-[#FF6B00] ${training ? 'animate-spin' : ''}`} />
            Retrain Benchmark
          </button>

          <button
            onClick={() => handleRetrain(true)}
            disabled={training}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#FF6B00] px-4 py-2 text-xs font-semibold text-black hover:bg-[#FF8A00] disabled:opacity-50"
          >
            <Cpu className="h-3.5 w-3.5" />
            Train + Include Live Sessions
          </button>

          <button
            onClick={handleDownloadCsv}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-xs font-semibold text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </button>

          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-xs font-semibold text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white">
            <Upload className="h-3.5 w-3.5 text-[#FF6B00]" />
            <span>{uploading ? 'Uploading...' : 'Upload CSV'}</span>
            <input
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={(e) => handleUploadCsv(e.target.files?.[0] || null)}
            />
          </label>
        </div>
      </div>

      {data?.disclaimer && (
        <div className="rounded-xl border border-[#FF6B00]/30 bg-[#FF6B00]/10 px-4 py-3 text-xs text-[#FF8A00]">
          <strong>Scientific Transparency Note:</strong> {data.disclaimer}
        </div>
      )}

      {statusMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-300">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {loading && !data ? (
        <div className="glass-card rounded-2xl p-8 text-center text-xs text-[#A3A3A3]">
          Loading dataset statistics and RandomForest metrics...
        </div>
      ) : data && evalData ? (
        <>
          {/* KPI Summary Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="glass-card rounded-2xl p-4">
              <div className="text-[11px] text-[#A3A3A3]">Total Dataset Rows</div>
              <div className="mt-1 font-mono text-2xl font-bold text-white">{data.total_rows}</div>
              <div className="mt-1 text-[11px] text-[#FF8A00]">
                Train: {evalData.train_samples} / Test: {evalData.test_samples}
              </div>
            </div>

            <div className="glass-card rounded-2xl p-4">
              <div className="text-[11px] text-[#A3A3A3]">Holdout Test Accuracy</div>
              <div className="mt-1 font-mono text-2xl font-bold text-emerald-400">
                {(evalData.accuracy * 100).toFixed(1)}%
              </div>
              <div className="mt-1 text-[11px] text-[#A3A3A3]">{evalData.model_name}</div>
            </div>

            <div className="glass-card rounded-2xl p-4">
              <div className="text-[11px] text-[#A3A3A3]">Macro F1 Score</div>
              <div className="mt-1 font-mono text-2xl font-bold text-[#FF8A00]">
                {(evalData.macro_f1 * 100).toFixed(1)}%
              </div>
              <div className="mt-1 text-[11px] text-[#A3A3A3]">3-Class Workload Classifier</div>
            </div>

            <div className="glass-card rounded-2xl p-4">
              <div className="text-[11px] text-[#A3A3A3]">Class Breakdown</div>
              <div className="mt-2 flex flex-wrap gap-2 text-[11px] font-mono">
                <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                  LOW: {data.class_distribution.LOW ?? 0}
                </span>
                <span className="rounded bg-[#FF6B00]/15 px-2 py-0.5 text-[#FF8A00]">
                  MOD: {data.class_distribution.MODERATE ?? 0}
                </span>
                <span className="rounded bg-red-500/15 px-2 py-0.5 text-red-300">
                  HIGH: {data.class_distribution.HIGH ?? 0}
                </span>
              </div>
              <div className="mt-2 text-[10px] text-[#A3A3A3]">
                Origins: {Object.entries(data.origin_breakdown).map(([k, v]) => `${k}: ${v}`).join(' · ')}
              </div>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Feature Importance Chart */}
            <div className="glass-card rounded-2xl p-5">
              <h2 className="font-display text-sm font-semibold text-white mb-4">
                Model Feature Importances (%)
              </h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={featureData} layout="vertical" margin={{ left: 24, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#292929" />
                    <XAxis type="number" stroke="#A3A3A3" fontSize={11} />
                    <YAxis dataKey="feature" type="category" stroke="#A3A3A3" fontSize={10} width={115} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#111111',
                        borderColor: '#292929',
                        color: '#FFFFFF',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="importance" fill="#FF6B00" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Confusion Matrix */}
            <div className="glass-card rounded-2xl p-5 space-y-4">
              <h2 className="font-display text-sm font-semibold text-white">
                Evaluation Confusion Matrix (Holdout Split)
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-center text-xs font-mono">
                  <thead>
                    <tr className="border-b border-[#292929] text-[#A3A3A3]">
                      <th className="py-2 text-left">Actual \ Predicted</th>
                      {evalData.labels.map((lbl) => (
                        <th key={lbl} className="py-2 px-3">{lbl}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {evalData.labels.map((rowLabel, rIdx) => (
                      <tr key={rowLabel} className="border-b border-[#292929]/60">
                        <td className="py-2.5 text-left font-semibold text-white">{rowLabel}</td>
                        {evalData.confusion_matrix[rIdx]?.map((val, cIdx) => (
                          <td
                            key={cIdx}
                            className={`py-2.5 px-3 ${
                              rIdx === cIdx ? 'text-emerald-400 font-bold bg-emerald-500/10' : 'text-[#A3A3A3]'
                            }`}
                          >
                            {val}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-[11px] text-[#A3A3A3]">
                Last trained: {new Date(evalData.last_trained_at).toLocaleString()}. Predictions from this classifier feed
                the live `ml_prediction` probability metadata inside the Cognitive Load Engine.
              </p>
            </div>
          </div>

          {/* Dataset Rows Preview */}
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <h2 className="font-display text-sm font-semibold text-white">
              Dataset Samples Preview (First {data.preview_rows.length} Rows)
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[11px] font-mono">
                <thead>
                  <tr className="border-b border-[#292929] text-[#A3A3A3]">
                    <th className="py-2 pr-3">Label</th>
                    <th className="py-2 pr-3">Origin</th>
                    <th className="py-2 pr-3">Blink (bpm)</th>
                    <th className="py-2 pr-3">Mean EAR</th>
                    <th className="py-2 pr-3">Closure (ms)</th>
                    <th className="py-2 pr-3">Gaze Rate</th>
                    <th className="py-2 pr-3">Head Move</th>
                    <th className="py-2 pr-3">Env Complex</th>
                    <th className="py-2 pr-3">Attention</th>
                  </tr>
                </thead>
                <tbody>
                  {data.preview_rows.map((row, idx) => (
                    <tr key={idx} className="border-b border-[#292929]/50 hover:bg-[#111111]/60">
                      <td className="py-2 pr-3 font-bold text-[#FF8A00]">{row.workload_label}</td>
                      <td className="py-2 pr-3 text-[#A3A3A3]">{row.data_origin}</td>
                      <td className="py-2 pr-3">{row.blink_frequency_bpm}</td>
                      <td className="py-2 pr-3">{row.mean_ear}</td>
                      <td className="py-2 pr-3">{row.eye_closure_duration_ms}</td>
                      <td className="py-2 pr-3">{row.gaze_change_rate}</td>
                      <td className="py-2 pr-3">{row.head_movement_rate}</td>
                      <td className="py-2 pr-3">{row.environmental_complexity}</td>
                      <td className="py-2 pr-3">{row.attention_consistency}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
};

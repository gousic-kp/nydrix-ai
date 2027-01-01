import React, { useEffect, useRef, useState } from 'react';
import {
  Mic,
  Play,
  Square,
  Trash2,
  Upload,
  Volume2,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react';
import { eyeAudioController } from '../utils/audioAlerts';
import {
  AlertSeverityLevel,
  AudioAlertMode,
  CustomVoiceClipMeta,
  deleteVoiceClipBlob,
  loadClipMetadataMap,
  saveVoiceClipBlob,
  VoiceAlertConfig,
} from '../utils/voiceStorage';

const LEVELS: { level: AlertSeverityLevel; label: string; badgeClass: string; desc: string }[] = [
  {
    level: 'ATTENTION',
    label: 'Level 1 — Attention (2s)',
    badgeClass: 'border-amber-500/40 bg-amber-500/10 text-amber-300',
    desc: 'Triggered when continuous eye closure hits 2 seconds.',
  },
  {
    level: 'WARNING',
    label: 'Level 2 — Warning (5s)',
    badgeClass: 'border-[#FF6B00]/50 bg-[#FF6B00]/15 text-[#FF8A00]',
    desc: 'Triggered when continuous eye closure hits 5 seconds.',
  },
  {
    level: 'CRITICAL',
    label: 'Level 3 — Critical (10s)',
    badgeClass: 'border-red-500/50 bg-red-500/15 text-red-300',
    desc: 'Loops until acknowledged or eyes reopen past 10 seconds.',
  },
];

interface CustomVoiceAlertPanelProps {
  compact?: boolean;
}

export const CustomVoiceAlertPanel: React.FC<CustomVoiceAlertPanelProps> = ({ compact = false }) => {
  const [config, setConfig] = useState<VoiceAlertConfig>(() => eyeAudioController.getConfig());
  const [clips, setClips] = useState<Partial<Record<AlertSeverityLevel, CustomVoiceClipMeta>>>(() =>
    loadClipMetadataMap()
  );
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [recordingLevel, setRecordingLevel] = useState<AlertSeverityLevel | null>(null);
  const [statusMsg, setStatusMsg] = useState<string>('');
  const [errorMsg, setErrorMsg] = useState<string>('');

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);

  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    const syncVoices = () => {
      const list = window.speechSynthesis.getVoices() || [];
      setVoices(list);
    };
    syncVoices();
    window.speechSynthesis.addEventListener?.('voiceschanged', syncVoices);
    return () => {
      window.speechSynthesis.removeEventListener?.('voiceschanged', syncVoices);
    };
  }, []);

  useEffect(() => {
    return () => {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
        try {
          mediaRecorderRef.current.stop();
        } catch {
          // ignore
        }
      }
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const updateConfig = (partial: Partial<VoiceAlertConfig>) => {
    const next = eyeAudioController.updateConfig(partial);
    setConfig(next);
  };

  const handleModeChange = (mode: AudioAlertMode) => {
    updateConfig({ mode });
    setStatusMsg(
      mode === 'custom'
        ? 'Custom Voice Alert mode enabled (uses recorded/uploaded clips per level, with tone fallback).'
        : mode === 'tts'
        ? 'Device TTS Voice Alert mode enabled.'
        : 'Synthesized Tone Alert mode enabled.'
    );
    setErrorMsg('');
  };

  const handlePhraseChange = (level: AlertSeverityLevel, text: string) => {
    updateConfig({
      ttsPhrases: {
        ...config.ttsPhrases,
        [level]: text,
      },
    });
  };

  const startRecording = async (level: AlertSeverityLevel) => {
    setErrorMsg('');
    setStatusMsg('');
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setErrorMsg('Microphone recording is not supported in this browser. You can upload an audio file instead.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : MediaRecorder.isTypeSupported('audio/webm')
        ? 'audio/webm'
        : '';
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        if (blob.size === 0) {
          setErrorMsg('Recorded audio was empty. Please speak into the microphone and try again.');
          setRecordingLevel(null);
          return;
        }
        const meta: CustomVoiceClipMeta = {
          level,
          fileName: `nydrix-voice-${level.toLowerCase()}.webm`,
          mimeType: blob.type || 'audio/webm',
          source: 'recorded',
          updatedAt: new Date().toISOString(),
        };
        await saveVoiceClipBlob(level, blob, meta);
        setClips(loadClipMetadataMap());
        updateConfig({ mode: 'custom' });
        setStatusMsg(`Saved recorded voice alert for ${level} and switched active mode to Custom Voice.`);
        setRecordingLevel(null);
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecordingLevel(level);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Microphone permission denied.');
      setRecordingLevel(null);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
  };

  const handleFileUpload = async (level: AlertSeverityLevel, file: File | null) => {
    if (!file) return;
    setErrorMsg('');
    setStatusMsg('');
    if (file.size > 10 * 1024 * 1024) {
      setErrorMsg('Audio file must be smaller than 10 MB.');
      return;
    }
    const meta: CustomVoiceClipMeta = {
      level,
      fileName: file.name,
      mimeType: file.type || 'audio/mpeg',
      source: 'uploaded',
      updatedAt: new Date().toISOString(),
    };
    await saveVoiceClipBlob(level, file, meta);
    setClips(loadClipMetadataMap());
    updateConfig({ mode: 'custom' });
    setStatusMsg(`Uploaded "${file.name}" for ${level} alert.`);
  };

  const handleDeleteClip = async (level: AlertSeverityLevel) => {
    await deleteVoiceClipBlob(level);
    setClips(loadClipMetadataMap());
    setStatusMsg(`Removed custom clip for ${level}. Tone fallback will be used if still in Custom mode.`);
  };

  const handlePreview = async (level: AlertSeverityLevel) => {
    setErrorMsg('');
    await eyeAudioController.unlock();
    await eyeAudioController.previewLevel(level);
  };

  return (
    <div className={`glass-card rounded-2xl ${compact ? 'p-4' : 'p-6'} space-y-4 text-xs`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-display text-sm font-semibold text-white flex items-center gap-2">
            <Volume2 className="h-4 w-4 text-[#FF6B00]" />
            Custom Voice & Safety Alert Audio Engine
          </h3>
          <p className="text-[11px] text-[#A3A3A3]">
            Record your voice, choose an audio file from your device, or pick a built-in device speech voice.
          </p>
        </div>
        <button
          type="button"
          onClick={() => eyeAudioController.stopAllPlayback()}
          className="rounded-lg border border-[#292929] bg-[#111111] px-2.5 py-1 text-[11px] text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white"
        >
          Stop Playback
        </button>
      </div>

      {/* Mode Selector */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        {(
          [
            ['tone', 'Synth Tones', 'Built-in Web Audio safety chimes'],
            ['tts', 'Device TTS Voice', 'Choose installed speech voice'],
            ['custom', 'Custom Voice / File', 'Record mic or choose audio file'],
          ] as [AudioAlertMode, string, string][]
        ).map(([mode, title, subtitle]) => {
          const active = config.mode === mode;
          return (
            <button
              key={mode}
              type="button"
              onClick={() => handleModeChange(mode)}
              className={`rounded-xl border p-3 text-left transition ${
                active
                  ? 'border-[#FF6B00] bg-[#FF6B00]/15 text-white'
                  : 'border-[#292929] bg-[#111111] text-[#A3A3A3] hover:border-[#FF6B00]/50 hover:text-white'
              }`}
            >
              <div className="font-semibold text-xs">{title}</div>
              <div className="mt-0.5 text-[10px] opacity-80">{subtitle}</div>
            </button>
          );
        })}
      </div>

      {statusMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-[11px] text-emerald-300">
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 px-3 py-2 text-[11px] text-red-300">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Device TTS Voice Picker */}
      {config.mode === 'tts' && (
        <div className="rounded-xl border border-[#292929] bg-[#111111] p-3 space-y-2">
          <label className="block text-[11px] font-semibold text-[#A3A3A3]">
            Select Device Speech Voice ({voices.length} detected)
          </label>
          <select
            value={config.ttsVoiceUri}
            onChange={(e) => updateConfig({ ttsVoiceUri: e.target.value })}
            className="w-full rounded-lg border border-[#292929] bg-[#171717] p-2 text-xs text-white"
          >
            <option value="">System Default Voice</option>
            {voices.map((v) => (
              <option key={v.voiceURI} value={v.voiceURI}>
                {v.name} ({v.lang})
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Per-Level Customisation */}
      <div className="space-y-2.5">
        {LEVELS.map(({ level, label, badgeClass, desc }) => {
          const clip = clips[level];
          const isRecordingThis = recordingLevel === level;
          return (
            <div key={level} className="rounded-xl border border-[#292929] bg-[#111111] p-3 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className={`inline-block rounded-md border px-2 py-0.5 text-[10px] font-semibold ${badgeClass}`}>
                    {label}
                  </span>
                  <p className="mt-1 text-[11px] text-[#A3A3A3]">{desc}</p>
                </div>
                <button
                  type="button"
                  onClick={() => handlePreview(level)}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#FF6B00]/40 bg-[#FF6B00]/10 px-2.5 py-1 text-[11px] font-semibold text-[#FF8A00] hover:bg-[#FF6B00]/20"
                >
                  <Play className="h-3 w-3" /> Preview
                </button>
              </div>

              {config.mode === 'tts' && (
                <input
                  value={config.ttsPhrases[level] || ''}
                  onChange={(e) => handlePhraseChange(level, e.target.value)}
                  placeholder={`Spoken text for ${level} alert`}
                  className="w-full rounded-lg border border-[#292929] bg-[#171717] px-2.5 py-1.5 text-xs text-white"
                />
              )}

              {config.mode === 'custom' && (
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  {isRecordingThis ? (
                    <button
                      type="button"
                      onClick={stopRecording}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-red-500 px-3 py-1.5 text-[11px] font-semibold text-white animate-pulse"
                    >
                      <Square className="h-3 w-3" /> Stop Recording
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={recordingLevel !== null}
                      onClick={() => startRecording(level)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[#FF6B00]/50 bg-[#FF6B00]/10 px-3 py-1.5 text-[11px] font-semibold text-[#FF8A00] hover:bg-[#FF6B00]/20 disabled:opacity-50"
                    >
                      <Mic className="h-3 w-3" /> Record Voice
                    </button>
                  )}

                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 text-[11px] text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white">
                    <Upload className="h-3 w-3 text-[#FF6B00]" />
                    <span>Choose Audio File</span>
                    <input
                      type="file"
                      accept="audio/*"
                      className="hidden"
                      onChange={(e) => handleFileUpload(level, e.target.files?.[0] || null)}
                    />
                  </label>

                  {clip ? (
                    <div className="ml-auto flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[10px] text-emerald-300">
                      <span className="truncate max-w-[160px]" title={clip.fileName}>
                        {clip.source === 'recorded' ? 'Mic:' : 'File:'} {clip.fileName}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleDeleteClip(level)}
                        title="Delete custom clip"
                        className="text-red-400 hover:text-red-300"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  ) : (
                    <span className="ml-auto text-[10px] text-[#A3A3A3]">No custom clip (uses chime fallback)</span>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

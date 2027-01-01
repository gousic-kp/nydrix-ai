import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertOctagon,
  AlertTriangle,
  Camera,
  CheckCircle2,
  Eye,
  MapPin,
  Play,
  Sliders,
  Square,
  Sun,
  Volume2,
  VolumeX,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { apiRequest, buildMonitorWsUrl } from '../api/client';
import { CustomVoiceAlertPanel } from '../components/CustomVoiceAlertPanel';
import { useApp } from '../context/AppContext';
import { eyeAudioController } from '../utils/audioAlerts';

const FACIAL_REGION_LABELS: Array<[string, string]> = [
  ['left_eye', 'Left Eye'],
  ['right_eye', 'Right Eye'],
  ['left_eyebrow', 'Left Eyebrow'],
  ['right_eyebrow', 'Right Eyebrow'],
  ['nose', 'Nose'],
  ['mouth', 'Mouth'],
  ['face_outline', 'Facial Outline'],
  ['head_position', 'Head Position'],
];

export const LiveMonitoringPage: React.FC = () => {
  const {
    setLiveTelemetry,
    setFocusMode,
    refreshNotifications,
    gpsState,
    startGpsTracking,
    stopGpsTracking,
    activeEmergency,
    setActiveEmergency,
  } = useApp();
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const captureCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const overlayCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<number | null>(null);

  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [wsConnected, setWsConnected] = useState(false);
  const [transportMode, setTransportMode] = useState<'STANDBY' | 'WS' | 'HTTP'>('STANDBY');
  const [sessionId, setSessionId] = useState<number | null>(null);
  const httpLoopActiveRef = useRef(false);
  const [sessionCode, setSessionCode] = useState<string | null>(null);
  const [telemetry, setTelemetry] = useState<any>(null);

  // Environmental context inputs
  const [traffic, setTraffic] = useState('Moderate');
  const [weather, setWeather] = useState('Clear');
  const [visibility, setVisibility] = useState('Good');

  // Calibration state
  const [calibrating, setCalibrating] = useState(false);
  const [calProgress, setCalProgress] = useState(0);
  const [calMessage, setCalMessage] = useState('');

  // Eye-closure threshold & audio controls
  const [earThreshold, setEarThreshold] = useState(0.21);
  const [audioMuted, setAudioMuted] = useState(false);
  const [audioVolume, setAudioVolume] = useState(0.75);
  const [audioUnlocked, setAudioUnlocked] = useState(false);
  const [showVoiceConfig, setShowVoiceConfig] = useState(false);
  const [activeCriticalAlert, setActiveCriticalAlert] = useState<any>(null);
  const [eyeAlerts, setEyeAlerts] = useState<any[]>([]);

  const envRef = useRef({ traffic, weather, visibility, earThreshold });
  useEffect(() => {
    envRef.current = { traffic, weather, visibility, earThreshold };
  }, [traffic, weather, visibility, earThreshold]);

  const loadEyeAlerts = async () => {
    try {
      const res = await apiRequest<{ alerts: any[] }>('/api/monitoring/alerts');
      setEyeAlerts(res.alerts || []);
    } catch {
      // ignore if unauthenticated
    }
  };

  useEffect(() => {
    loadEyeAlerts();
    apiRequest<{ active: { baseline_ear: number } | null }>('/api/v1/baseline')
      .then((res) => {
        if (res.active?.baseline_ear) {
          const calibratedThresh = Math.max(0.16, Math.min(0.25, Number((res.active.baseline_ear * 0.74).toFixed(3))));
          setEarThreshold(calibratedThresh);
        }
      })
      .catch(() => {});
  }, []);

  const stopCameraAndStream = () => {
    eyeAudioController.stopCriticalLoop();
    httpLoopActiveRef.current = false;
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((tr) => tr.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
    setWsConnected(false);
    setTransportMode('STANDBY');
  };

  useEffect(() => {
    return () => {
      stopCameraAndStream();
    };
  }, []);

  const handleToggleMute = () => {
    const next = !audioMuted;
    setAudioMuted(next);
    eyeAudioController.setMuted(next);
  };

  const handleVolumeChange = (val: number) => {
    setAudioVolume(val);
    eyeAudioController.setVolume(val);
  };

  const handleEnableAudio = () => {
    const ok = eyeAudioController.unlock();
    setAudioUnlocked(ok);
  };

  const requestWebcam = async (): Promise<boolean> => {
    setCameraError('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 640, height: 480, facingMode: 'user' },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      await apiRequest('/api/v1/privacy', {
        method: 'PUT',
        body: JSON.stringify({ camera_permission_granted: true }),
      }).catch(() => {});
      setCameraActive(true);
      return true;
    } catch (err: any) {
      setCameraError(
        err?.name === 'NotAllowedError'
          ? 'Camera permission denied. Grant webcam access in your browser to run live driver monitoring.'
          : `Unable to access webcam: ${err?.message || 'Unknown device error'}`
      );
      setCameraActive(false);
      return false;
    }
  };

  const captureFrameBase64 = (): string | null => {
    const video = videoRef.current;
    const canvas = captureCanvasRef.current;
    if (!video || !canvas || video.readyState < 2 || !video.videoWidth || !video.videoHeight) return null;
    const scale = Math.min(1, 640 / video.videoWidth);
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    const ctx = canvas.getContext('2d');
    if (!ctx) return null;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.78);
  };

  const drawOverlay = (obs: any, eyeMon: any) => {
    const canvas = overlayCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    canvas.width = canvas.offsetWidth || 640;
    canvas.height = canvas.offsetHeight || 480;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!obs?.face_detected) return;

    const w = canvas.width;
    const h = canvas.height;

    // Color based on warning level
    const warningLevel = eyeMon?.warning_level || 'NORMAL';
    const eyeStroke =
      warningLevel === 'CRITICAL'
        ? '#EF4444'
        : warningLevel === 'WARNING'
        ? '#FF6B00'
        : warningLevel === 'ATTENTION'
        ? '#FACC15'
        : '#10B981';

    if (obs.face_bbox) {
      const bx = (1 - obs.face_bbox.x - obs.face_bbox.w) * w;
      const by = obs.face_bbox.y * h;
      const bw = obs.face_bbox.w * w;
      const bh = obs.face_bbox.h * h;
      ctx.strokeStyle = obs.is_reliable ? '#FF8A00' : '#EF4444';
      ctx.lineWidth = 2;
      ctx.strokeRect(bx, by, bw, bh);
    }

    const regions = obs.region_landmarks;
    if (regions) {
      const drawPoly = (pts: Array<{ x: number; y: number }>, color: string, closePath = false, r = 2) => {
        if (!pts?.length) return;
        ctx.strokeStyle = color;
        ctx.fillStyle = color;
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        pts.forEach((pt, idx) => {
          const px = (1 - pt.x) * w;
          const py = pt.y * h;
          if (idx === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        });
        if (closePath) ctx.closePath();
        ctx.stroke();
        pts.forEach((pt) => {
          ctx.beginPath();
          ctx.arc((1 - pt.x) * w, pt.y * h, r, 0, Math.PI * 2);
          ctx.fill();
        });
      };

      drawPoly(regions.face_outline, 'rgba(255, 138, 0, 0.35)', true, 1.3);
      drawPoly(regions.left_eyebrow, '#38BDF8', false, 1.8);
      drawPoly(regions.right_eyebrow, '#38BDF8', false, 1.8);
      drawPoly(regions.nose, '#A3A3A3', false, 2);
      drawPoly(regions.mouth, '#FB923C', true, 1.8);
      drawPoly(regions.left_eye, eyeStroke, true, 2.5);
      drawPoly(regions.right_eye, eyeStroke, true, 2.5);

      if (regions.head_position) {
        const cx = (1 - regions.head_position.center_x) * w;
        const cy = regions.head_position.center_y * h;
        ctx.strokeStyle = '#FF8A00';
        ctx.beginPath();
        ctx.arc(cx, cy, 8, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
  };

  const handleAudioTransitions = (eyeMon: any, recordedEyeAlert: any) => {
    if (!eyeMon) return;

    if (eyeMon.warning_level === 'NORMAL') {
      eyeAudioController.stopCriticalLoop();
    }

    if (eyeMon.newly_triggered_level === 'ATTENTION') {
      eyeAudioController.playAttentionBeep();
      loadEyeAlerts();
    } else if (eyeMon.newly_triggered_level === 'WARNING') {
      eyeAudioController.playWarningSound();
      loadEyeAlerts();
    } else if (eyeMon.newly_triggered_level === 'CRITICAL') {
      eyeAudioController.startCriticalLoop();
      if (recordedEyeAlert) {
        setActiveCriticalAlert(recordedEyeAlert);
      } else {
        setActiveCriticalAlert({
          id: null,
          alert_level: 'CRITICAL',
          eye_closure_duration: eyeMon.continuous_closure_seconds,
          message: eyeMon.warning_message,
          created_at: new Date().toISOString(),
        });
      }
      loadEyeAlerts();
      refreshNotifications();
    }
  };

  const acknowledgeActiveCritical = async () => {
    eyeAudioController.stopCriticalLoop();
    if (activeCriticalAlert?.id) {
      await apiRequest('/api/monitoring/alerts/acknowledge', {
        method: 'POST',
        body: JSON.stringify({ alert_id: activeCriticalAlert.id }),
      }).catch(() => {});
      loadEyeAlerts();
    }
    setActiveCriticalAlert(null);
  };

  const acknowledgeHistoryAlert = async (alertId: number) => {
    eyeAudioController.stopCriticalLoop();
    await apiRequest('/api/monitoring/alerts/acknowledge', {
      method: 'POST',
      body: JSON.stringify({ alert_id: alertId }),
    }).catch(() => {});
    if (activeCriticalAlert?.id === alertId) {
      setActiveCriticalAlert(null);
    }
    loadEyeAlerts();
  };

  const startMonitoring = async () => {
    setCameraError('');
    setAudioUnlocked(eyeAudioController.unlock());
    const ok = cameraActive ? true : await requestWebcam();
    if (!ok) return;

    try {
      const startRes = await apiRequest<{ session: { id: number; session_code: string } }>(
        '/api/v1/monitoring/sessions/start',
        {
          method: 'POST',
          body: JSON.stringify({
            session_type: 'LIVE_WEBCAM',
            traffic_status: envRef.current.traffic,
            weather_status: envRef.current.weather,
            visibility_status: envRef.current.visibility,
          }),
        }
      );

      const sid = startRes.session.id;
      setSessionId(sid);
      setSessionCode(startRes.session.session_code);
      startGpsTracking(sid);

      const handleTelemetryPayload = (payload: any) => {
        setTelemetry(payload);
        drawOverlay(payload.observation, payload.eye_monitoring);
        handleAudioTransitions(payload.eye_monitoring, payload.recorded_eye_alert);

        if (payload.triggered_alert) {
          refreshNotifications();
        }
        if (payload.emergency_response) {
          setActiveEmergency(payload.emergency_response);
        }
        if (payload.focus_mode_recommended) {
          setFocusMode(true);
        }

        setLiveTelemetry({
          sessionId: sid,
          sessionCode: startRes.session.session_code,
          isMonitoring: true,
          workloadScore: payload.workload?.is_reliable ? payload.workload.workload_score : null,
          classification: payload.workload?.classification || 'UNRELIABLE',
          confidence: payload.workload?.confidence || 0,
          attentionScore: payload.workload?.is_reliable ? payload.features?.attention_consistency : null,
          attentionZone: payload.observation?.attention_zone || 'UNKNOWN',
          fatigueScore: payload.workload?.is_reliable ? payload.fatigue?.fatigue_score : null,
          fatigueLevel: payload.fatigue?.fatigue_level || 'UNRELIABLE',
          cameraConnected: Boolean(payload.observation?.camera_connected),
          faceDetected: Boolean(payload.observation?.face_detected),
          lightingQuality: payload.observation?.lighting_quality || 'UNKNOWN',
          isReliable: Boolean(payload.workload?.is_reliable),
          unreliableReason: payload.observation?.unreliable_reason || null,
          activeAlert: payload.recorded_eye_alert || payload.triggered_alert || null,
        });
      };

      const startHttpFallbackStream = () => {
        if (httpLoopActiveRef.current) return;
        httpLoopActiveRef.current = true;
        setTransportMode('HTTP');
        setCameraError('');
        const pump = async () => {
          while (httpLoopActiveRef.current) {
            const b64 = captureFrameBase64();
            if (b64) {
              try {
                const payload = await apiRequest('/api/v1/monitoring/analyze-frame', {
                  method: 'POST',
                  body: JSON.stringify({
                    image_base64: b64,
                    session_id: sid,
                    ear_threshold: envRef.current.earThreshold,
                    environmental_context: {
                      traffic_status: envRef.current.traffic,
                      weather_status: envRef.current.weather,
                      visibility_status: envRef.current.visibility,
                    },
                  }),
                });
                if (httpLoopActiveRef.current) {
                  handleTelemetryPayload(payload);
                }
              } catch (err: any) {
                if (httpLoopActiveRef.current) {
                  setCameraError(err.message || 'Frame analysis request failed.');
                }
              }
            }
            await new Promise((r) => setTimeout(r, 240));
          }
        };
        pump();
      };

      let wsOpened = false;
      const ws = new WebSocket(buildMonitorWsUrl(sid));
      wsRef.current = ws;

      ws.onopen = () => {
        wsOpened = true;
        setWsConnected(true);
        setTransportMode('WS');
        timerRef.current = window.setInterval(() => {
          if (ws.readyState !== WebSocket.OPEN) return;
          const b64 = captureFrameBase64();
          if (b64) {
            ws.send(
              JSON.stringify({
                type: 'frame',
                image_base64: b64,
                ear_threshold: envRef.current.earThreshold,
                environmental_context: {
                  traffic_status: envRef.current.traffic,
                  weather_status: envRef.current.weather,
                  visibility_status: envRef.current.visibility,
                },
              })
            );
          }
        }, 220);
      };

      ws.onmessage = (evt) => {
        const payload = JSON.parse(evt.data);
        if (payload.type !== 'telemetry') return;
        handleTelemetryPayload(payload);
      };

      ws.onclose = () => {
        setWsConnected(false);
        if (timerRef.current) {
          window.clearInterval(timerRef.current);
          timerRef.current = null;
        }
        // Automatic fallback to HTTPS frame streaming if host blocks WebSocket upgrades (e.g., serverless container)
        if (!wsOpened && streamRef.current) {
          startHttpFallbackStream();
        } else {
          eyeAudioController.stopCriticalLoop();
        }
      };
      ws.onerror = () => {
        setWsConnected(false);
        if (!wsOpened && streamRef.current) {
          startHttpFallbackStream();
        }
      };
    } catch (err: any) {
      setCameraError(err.message || 'Failed to start monitoring session');
    }
  };

  const stopMonitoring = async () => {
    const sid = sessionId;
    stopCameraAndStream();
    stopGpsTracking();
    if (sid) {
      await apiRequest(`/api/v1/monitoring/sessions/${sid}/stop`, {
        method: 'POST',
        body: JSON.stringify({}),
      }).catch(() => {});
    }
    setSessionId(null);
    setLiveTelemetry((prev) => ({
      ...prev,
      isMonitoring: false,
      sessionId: null,
      cameraConnected: false,
    }));
  };

  const runCalibration = async () => {
    setCalMessage('');
    const ok = cameraActive ? true : await requestWebcam();
    if (!ok) return;

    setCalibrating(true);
    setCalProgress(0);
    const frames: string[] = [];
    for (let i = 1; i <= 15; i++) {
      await new Promise((r) => setTimeout(r, 220));
      const b64 = captureFrameBase64();
      if (b64) frames.push(b64);
      setCalProgress(Math.round((i / 15) * 100));
    }

    try {
      const res = await apiRequest<{
        baseline: { calibration_quality: number; sample_count: number; baseline_ear: number };
      }>('/api/v1/baseline/calibrate-frames', {
        method: 'POST',
        body: JSON.stringify({ frames_base64: frames }),
      });
      const adaptiveThresh = Math.max(
        0.16,
        Math.min(0.25, Number((res.baseline.baseline_ear * 0.74).toFixed(3)))
      );
      setEarThreshold(adaptiveThresh);
      setCalMessage(
        `Personal baseline calibrated (${res.baseline.sample_count} frames, quality ${Math.round(
          res.baseline.calibration_quality * 100
        )}%). Personalized EAR closed-eye threshold set to ${adaptiveThresh}.`
      );
      refreshNotifications();
    } catch (err: any) {
      setCalMessage(`Calibration failed: ${err.message}`);
    } finally {
      setCalibrating(false);
    }
  };

  const obs = telemetry?.observation;
  const wl = telemetry?.workload;
  const eyeMon = telemetry?.eye_monitoring;
  const warningLevel = eyeMon?.warning_level || 'NORMAL';

  const bannerStyles =
    warningLevel === 'CRITICAL'
      ? 'border-red-500 bg-red-950/75 text-red-100'
      : warningLevel === 'WARNING'
      ? 'border-[#FF6B00] bg-[#FF6B00]/15 text-orange-100'
      : warningLevel === 'ATTENTION'
      ? 'border-yellow-400 bg-yellow-500/15 text-yellow-100'
      : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200';

  const closurePct = Math.min(100, ((eyeMon?.continuous_closure_seconds || 0) / 10.0) * 100);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold">Live Driver & Eye Monitoring</h1>
          <p className="text-xs text-[#A3A3A3]">
            8-region MediaPipe face tracking, individual left/right eye openness, continuous 2s/5s/10s closure detection,
            and adaptive cognitive workload estimation.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <Link
            to="/emergency"
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium ${
              gpsState.gpsStatus === 'ACTIVE'
                ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                : 'border-[#292929] bg-[#171717] text-[#A3A3A3] hover:text-white'
            }`}
          >
            <MapPin className="h-3.5 w-3.5" />
            GPS: {gpsState.gpsStatus}
          </Link>

          <button
            onClick={handleEnableAudio}
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium ${
              audioUnlocked
                ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                : 'border-[#292929] bg-[#171717] text-[#A3A3A3] hover:text-white'
            }`}
          >
            <Volume2 className="h-3.5 w-3.5" />
            {audioUnlocked ? 'Audio Ready' : 'Enable Audio'}
          </button>

          <button
            type="button"
            onClick={() => setShowVoiceConfig((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium ${
              showVoiceConfig
                ? 'border-[#FF6B00] bg-[#FF6B00]/15 text-[#FF8A00]'
                : 'border-[#292929] bg-[#171717] text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white'
            }`}
          >
            Custom Voice
          </button>

          <button
            onClick={runCalibration}
            disabled={calibrating || Boolean(sessionId)}
            className="inline-flex items-center gap-2 rounded-xl border border-[#292929] bg-[#171717] px-4 py-2 text-xs font-semibold text-white hover:border-[#FF6B00] disabled:opacity-50"
          >
            <Sliders className="h-3.5 w-3.5 text-[#FF6B00]" />
            {calibrating ? `Calibrating ${calProgress}%...` : 'Calibrate Baseline'}
          </button>

          {sessionId ? (
            <button
              onClick={stopMonitoring}
              className="inline-flex items-center gap-2 rounded-xl bg-red-500 px-5 py-2 text-xs font-semibold text-white hover:bg-red-600"
            >
              <Square className="h-3.5 w-3.5" /> Stop Monitoring
            </button>
          ) : (
            <button
              onClick={startMonitoring}
              className="inline-flex items-center gap-2 rounded-xl bg-[#FF6B00] px-5 py-2 text-xs font-semibold text-black hover:bg-[#FF8A00] shadow-orange-sm"
            >
              <Play className="h-3.5 w-3.5" /> Start Monitoring
            </button>
          )}
        </div>
      </div>

      {/* Critical 10-Second Eye-Closure Banner */}
      {(warningLevel === 'CRITICAL' || activeCriticalAlert) && (
        <div className="flex flex-col gap-3 rounded-2xl border-2 border-red-500 bg-red-950/90 p-5 shadow-lg sm:flex-row sm:items-center sm:justify-between animate-pulse">
          <div className="flex items-start gap-3">
            <AlertOctagon className="h-8 w-8 text-red-400 shrink-0" />
            <div>
              <div className="font-display text-base font-bold text-red-200">
                CRITICAL WARNING: Your eyes have remained closed for 10 seconds. Please stop driving safely as soon as possible.
              </div>
              <div className="mt-1 flex flex-wrap gap-4 text-xs text-red-300 font-mono">
                <span>Duration: {(activeCriticalAlert?.eye_closure_duration ?? eyeMon?.continuous_closure_seconds ?? 10).toFixed(1)}s</span>
                <span>
                  Timestamp: {new Date(activeCriticalAlert?.created_at || Date.now()).toLocaleTimeString()}
                </span>
                <span>
                  GPS: {gpsState.latitude !== null && gpsState.longitude !== null
                    ? `${gpsState.latitude.toFixed(4)}, ${gpsState.longitude.toFixed(4)}`
                    : gpsState.gpsStatus}
                </span>
                {activeEmergency?.event?.event_code && (
                  <span>Emergency: {activeEmergency.event.event_code}</span>
                )}
              </div>
            </div>
          </div>
          <div className="flex shrink-0 gap-2">
            <Link
              to="/emergency"
              className="rounded-xl border border-red-400 bg-black/50 px-4 py-2.5 text-xs font-bold text-red-200 hover:bg-black/80"
            >
              Emergency & Safe Parking
            </Link>
            <button
              onClick={acknowledgeActiveCritical}
              className="rounded-xl bg-red-500 px-5 py-2.5 text-xs font-bold text-white hover:bg-red-400"
            >
              Acknowledge Warning
            </button>
          </div>
        </div>
      )}

      {/* Early Warning Banner (2s Attention / 5s Warning) */}
      {warningLevel !== 'CRITICAL' && warningLevel !== 'NORMAL' && eyeMon?.warning_message && (
        <div className={`flex items-center gap-3 rounded-xl border p-4 text-xs font-semibold ${bannerStyles}`}>
          <AlertTriangle className="h-5 w-5 shrink-0" />
          <span>{eyeMon.warning_message}</span>
          <span className="ml-auto font-mono">{eyeMon.continuous_closure_seconds.toFixed(1)}s</span>
        </div>
      )}

      {cameraError && (
        <div className="flex items-center gap-3 rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-xs text-red-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{cameraError}</span>
        </div>
      )}

      {calMessage && (
        <div className="flex items-center gap-3 rounded-xl border border-[#FF6B00]/40 bg-[#FF6B00]/10 p-4 text-xs text-[#FF8A00]">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{calMessage}</span>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Mirrored Webcam Feed + 8-Region Overlay */}
        <div className="glass-card rounded-2xl p-4 lg:col-span-2 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2">
              <Camera className="h-4 w-4 text-[#FF6B00]" />
              <span className="font-semibold">Mirrored 8-Region Face & Eye Feed</span>
              {sessionCode && <span className="font-mono text-[#FF8A00]">{sessionCode}</span>}
            </div>
            <div className="flex items-center gap-2">
              {transportMode === 'WS' ? (
                <span className="flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] text-emerald-400">
                  <Wifi className="h-3 w-3" /> WebSocket Live
                </span>
              ) : transportMode === 'HTTP' ? (
                <span className="flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] text-emerald-400">
                  <Wifi className="h-3 w-3" /> HTTPS Realtime Stream
                </span>
              ) : (
                <span className="flex items-center gap-1 rounded-full bg-[#292929] px-2.5 py-0.5 text-[11px] text-[#A3A3A3]">
                  <WifiOff className="h-3 w-3" /> Standby
                </span>
              )}
            </div>
          </div>

          <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-[#292929] bg-black">
            <video ref={videoRef} muted playsInline className="h-full w-full object-cover scale-x-[-1]" />
            <canvas ref={overlayCanvasRef} className="pointer-events-none absolute inset-0 h-full w-full" />
            <canvas ref={captureCanvasRef} className="hidden" />

            {!cameraActive && (
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-[#0b0b0b]/90 text-center p-6">
                <Camera className="mb-3 h-10 w-10 text-[#FF6B00]" />
                <p className="text-sm font-semibold">Camera Permission Required</p>
                <p className="mt-1 max-w-sm text-xs text-[#A3A3A3]">
                  Click Start Monitoring to track all 8 facial regions and individual left/right eye openness locally.
                </p>
              </div>
            )}

            {cameraActive && (
              <div className="absolute left-3 top-3 right-3 flex flex-wrap gap-2">
                <span
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-medium backdrop-blur-md ${
                    obs?.face_detected ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/25 text-red-300'
                  }`}
                >
                  Face: {obs?.face_detected ? 'Detected' : 'Not Detected'}
                </span>
                <span className="rounded-lg bg-black/60 px-2.5 py-1 text-[11px] text-white backdrop-blur-md">
                  Eye State: {eyeMon?.eye_state || 'UNCERTAIN'}
                </span>
                <span className="flex items-center gap-1 rounded-lg bg-black/60 px-2.5 py-1 text-[11px] text-white backdrop-blur-md">
                  <Sun className="h-3 w-3 text-[#FF8A00]" /> {obs?.lighting_quality || 'CHECKING'}
                </span>
                <span className="rounded-lg bg-black/60 px-2.5 py-1 text-[11px] font-mono text-[#FF8A00] backdrop-blur-md">
                  Conf: {obs ? `${Math.round((obs.tracking_confidence || 0) * 100)}%` : '--'}
                </span>
              </div>
            )}

            {/* Explicit Tracking Failure / Timer Paused Banner */}
            {obs && !obs.is_reliable && sessionId && (
              <div className="absolute bottom-3 left-3 right-3 rounded-xl border border-amber-500/50 bg-black/85 px-4 py-2.5 text-xs text-amber-200 backdrop-blur-md">
                <strong>Tracking Unavailable (Closure Timer Paused):</strong>{' '}
                {!obs.model_available
                  ? obs.unreliable_reason || 'AI face landmark model is unavailable.'
                  : !obs.face_detected
                  ? 'Face not detected. Please adjust your position in front of the camera.'
                  : 'Eye tracking unavailable. Please check camera visibility and lighting.'}
              </div>
            )}
          </div>

          {/* 8 Facial Region Tracking Indicators */}
          <div>
            <div className="mb-2 text-[11px] font-semibold text-[#A3A3A3]">
              8 Tracked Facial Regions
            </div>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {FACIAL_REGION_LABELS.map(([key, label]) => {
                const active = Boolean(obs?.face_detected && obs?.region_landmarks?.[key]);
                return (
                  <div
                    key={key}
                    className={`flex items-center justify-between rounded-lg border px-2.5 py-1.5 text-[11px] ${
                      active
                        ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                        : 'border-[#292929] bg-[#111111] text-[#A3A3A3]'
                    }`}
                  >
                    <span>{label}</span>
                    <span className={`h-2 w-2 rounded-full ${active ? 'bg-emerald-400' : 'bg-[#292929]'}`} />
                  </div>
                );
              })}
            </div>
          </div>

          {/* Audio Controls & EAR Threshold + Context */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 pt-1 border-t border-[#292929] text-xs">
            <div className="rounded-xl border border-[#292929] bg-[#111111] p-3">
              <div className="flex items-center justify-between">
                <span className="text-[#A3A3A3]">Audio Alerts</span>
                <button onClick={handleToggleMute} className="text-[#FF8A00] hover:text-white">
                  {audioMuted ? <VolumeX className="h-4 w-4 text-red-400" /> : <Volume2 className="h-4 w-4" />}
                </button>
              </div>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={audioVolume}
                onChange={(e) => handleVolumeChange(Number(e.target.value))}
                className="mt-2 w-full accent-[#FF6B00]"
              />
            </div>

            <div className="rounded-xl border border-[#292929] bg-[#111111] p-3">
              <div className="flex justify-between text-[#A3A3A3]">
                <span>EAR Threshold</span>
                <span className="font-mono text-[#FF8A00]">{earThreshold.toFixed(3)}</span>
              </div>
              <input
                type="range"
                min={0.15}
                max={0.26}
                step={0.005}
                value={earThreshold}
                onChange={(e) => setEarThreshold(Number(e.target.value))}
                className="mt-2 w-full accent-[#FF6B00]"
              />
            </div>

            <select
              value={traffic}
              onChange={(e) => setTraffic(e.target.value)}
              className="rounded-xl border border-[#292929] bg-[#111111] px-3 py-2 text-xs text-white"
            >
              <option>Light</option>
              <option>Moderate</option>
              <option>Heavy</option>
              <option>Severe Congestion</option>
            </select>

            <select
              value={weather}
              onChange={(e) => setWeather(e.target.value)}
              className="rounded-xl border border-[#292929] bg-[#111111] px-3 py-2 text-xs text-white"
            >
              <option>Clear</option>
              <option>Overcast</option>
              <option>Rain</option>
              <option>Heavy Rain</option>
              <option>Dense Fog</option>
            </select>
          </div>
        </div>

        {/* Dedicated Real-Time Eye Monitoring Panel */}
        <div className="space-y-4">
          {/* Continuous 10-Second Eye-Closure Timer Card */}
          <div className={`rounded-2xl border p-5 ${bannerStyles}`}>
            <div className="flex items-center justify-between text-xs font-semibold">
              <span>Continuous Eye-Closure Timer</span>
              <span className="font-mono uppercase">{warningLevel}</span>
            </div>
            <div className="mt-2 flex items-baseline justify-between">
              <div className="font-display text-4xl font-bold">
                {(eyeMon?.continuous_closure_seconds ?? 0).toFixed(1)}s
              </div>
              <div className="text-xs font-mono">
                {eyeMon?.timer_paused ? 'PAUSED' : 'Target Limit: 10.0s'}
              </div>
            </div>
            <div className="mt-3 h-2 w-full rounded-full bg-black/40 overflow-hidden">
              <div
                className={`h-full transition-all ${
                  warningLevel === 'CRITICAL'
                    ? 'bg-red-500'
                    : warningLevel === 'WARNING'
                    ? 'bg-[#FF6B00]'
                    : warningLevel === 'ATTENTION'
                    ? 'bg-yellow-400'
                    : 'bg-emerald-400'
                }`}
                style={{ width: `${closurePct}%` }}
              />
            </div>
            <div className="mt-2 flex justify-between text-[10px] font-mono opacity-80">
              <span>0s Open</span>
              <span>2s Attn</span>
              <span>5s Warn</span>
              <span>10s Crit</span>
            </div>
          </div>

          {/* Live Dual Eye-State Visualisation */}
          <div className="glass-card rounded-2xl p-5 space-y-4">
            <div className="flex items-center justify-between text-xs font-semibold text-white">
              <span className="flex items-center gap-2">
                <Eye className="h-4 w-4 text-sky-400" /> Individual Eye Tracking
              </span>
              <span className="font-mono text-[#FF8A00]">{eyeMon?.eye_state || 'UNCERTAIN'}</span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              {[
                {
                  label: 'Left Eye',
                  state: eyeMon?.left_eye_state || 'UNCERTAIN',
                  pct: eyeMon?.left_eye_openness ?? 0,
                  ear: eyeMon?.left_ear ?? 0,
                },
                {
                  label: 'Right Eye',
                  state: eyeMon?.right_eye_state || 'UNCERTAIN',
                  pct: eyeMon?.right_eye_openness ?? 0,
                  ear: eyeMon?.right_ear ?? 0,
                },
              ].map((eye) => {
                const ry = Math.max(2, (eye.pct / 100) * 14);
                return (
                  <div key={eye.label} className="rounded-xl border border-[#292929] bg-[#111111] p-3 text-center">
                    <div className="text-[11px] text-[#A3A3A3]">{eye.label}</div>
                    <svg viewBox="0 0 80 40" className="mx-auto my-1.5 h-10 w-20">
                      <path
                        d={`M 10 20 Q 40 ${20 - ry} 70 20 Q 40 ${20 + ry} 10 20 Z`}
                        fill="#080808"
                        stroke={eye.state === 'CLOSED' ? '#EF4444' : eye.state === 'OPEN' ? '#10B981' : '#FACC15'}
                        strokeWidth="2"
                      />
                      {eye.pct > 15 && (
                        <circle
                          cx="40"
                          cy="20"
                          r={Math.min(6, Math.max(2, ry * 0.45))}
                          fill={eye.state === 'CLOSED' ? '#EF4444' : '#38BDF8'}
                        />
                      )}
                    </svg>
                    <div className="font-mono text-sm font-bold text-white">{eye.pct.toFixed(0)}%</div>
                    <div className="text-[10px] font-mono text-[#A3A3A3]">
                      {eye.state} · EAR {eye.ear.toFixed(3)}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="space-y-2 text-xs border-t border-[#292929] pt-3">
              <div className="flex justify-between">
                <span className="text-[#A3A3A3]">Mean Eye Aspect Ratio</span>
                <span className="font-mono">{eyeMon?.mean_ear?.toFixed(3) ?? '--'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#A3A3A3]">Blink Count / Frequency</span>
                <span className="font-mono">
                  {eyeMon ? `${eyeMon.blink_count} (${eyeMon.blink_frequency_bpm} bpm)` : '--'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#A3A3A3]">Experimental Workload</span>
                <span className="font-mono text-[#FF8A00]">
                  {wl?.is_reliable ? `${wl.workload_score}% (${wl.classification})` : 'Standby / Unreliable'}
                </span>
              </div>
            </div>
          </div>

          {/* Eye-Closure Alert History */}
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between text-xs font-semibold">
              <span>Eye-Closure Alert History</span>
              <span className="font-mono text-[#A3A3A3]">{eyeAlerts.length}</span>
            </div>
            {!eyeAlerts.length ? (
              <p className="text-xs text-[#A3A3A3]">No 2s/5s/10s eye-closure warnings recorded.</p>
            ) : (
              <div className="max-h-52 space-y-2 overflow-y-auto pr-1">
                {eyeAlerts.slice(0, 8).map((al) => (
                  <div key={al.id} className="rounded-xl border border-[#292929] bg-[#111111] p-3 text-[11px]">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`font-mono font-bold ${
                          al.alert_level === 'CRITICAL'
                            ? 'text-red-400'
                            : al.alert_level === 'WARNING'
                            ? 'text-[#FF8A00]'
                            : 'text-yellow-300'
                        }`}
                      >
                        {al.alert_level} · {al.eye_closure_duration}s
                      </span>
                      {!al.is_acknowledged ? (
                        <button
                          onClick={() => acknowledgeHistoryAlert(al.id)}
                          className="rounded border border-[#292929] px-2 py-0.5 text-[10px] text-white hover:border-[#FF6B00]"
                        >
                          Acknowledge
                        </button>
                      ) : (
                        <span className="text-[10px] text-emerald-400">Acked</span>
                      )}
                    </div>
                    <p className="mt-1 text-[#A3A3A3]">{al.message}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {showVoiceConfig && <CustomVoiceAlertPanel compact />}
    </div>
  );
};

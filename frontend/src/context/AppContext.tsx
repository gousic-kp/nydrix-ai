import React, { createContext, useContext, useEffect, useRef, useState } from 'react';
import { apiRequest } from '../api/client';
import { LanguageCode, translate } from '../i18n/translations';
import { useAuth } from './AuthContext';

export interface LiveTelemetryState {
  sessionId: number | null;
  sessionCode: string | null;
  isMonitoring: boolean;
  workloadScore: number | null;
  classification: string;
  confidence: number;
  attentionScore: number | null;
  attentionZone: string;
  fatigueScore: number | null;
  fatigueLevel: string;
  cameraConnected: boolean;
  faceDetected: boolean;
  lightingQuality: string;
  isReliable: boolean;
  unreliableReason: string | null;
  activeAlert: { level: string; title: string; message: string } | null;
}

export interface GpsState {
  trackingActive: boolean;
  gpsStatus: 'INACTIVE' | 'AWAITING_FIX' | 'ACTIVE' | 'PERMISSION_DENIED' | 'UNAVAILABLE' | 'INVALID';
  latitude: number | null;
  longitude: number | null;
  accuracyMeters: number | null;
  headingDeg: number | null;
  speedMps: number | null;
  address: string | null;
  mapsLink: string | null;
  error: string | null;
}

export type ThemeMode = 'night' | 'day';

interface AppContextValue {
  language: LanguageCode;
  setLanguage: (lang: LanguageCode) => void;
  t: (key: string) => string;
  themeMode: ThemeMode;
  setThemeMode: (mode: ThemeMode) => void;
  toggleTheme: () => void;
  focusMode: boolean;
  setFocusMode: (val: boolean) => void;
  soundEnabled: boolean;
  setSoundEnabled: (val: boolean) => void;
  unreadNotifications: number;
  refreshNotifications: () => Promise<void>;
  liveTelemetry: LiveTelemetryState;
  setLiveTelemetry: React.Dispatch<React.SetStateAction<LiveTelemetryState>>;
  playAlertTone: (level: string) => void;
  gpsState: GpsState;
  startGpsTracking: (sessionId?: number | null) => Promise<void>;
  stopGpsTracking: () => Promise<void>;
  refreshGpsLocation: (sessionId?: number | null) => Promise<void>;
  activeEmergency: any;
  setActiveEmergency: React.Dispatch<React.SetStateAction<any>>;
}

const DEFAULT_LIVE: LiveTelemetryState = {
  sessionId: null,
  sessionCode: null,
  isMonitoring: false,
  workloadScore: null,
  classification: 'IDLE',
  confidence: 0,
  attentionScore: null,
  attentionZone: 'FORWARD',
  fatigueScore: null,
  fatigueLevel: 'NORMAL',
  cameraConnected: false,
  faceDetected: false,
  lightingQuality: 'UNKNOWN',
  isReliable: false,
  unreliableReason: null,
  activeAlert: null,
};

const DEFAULT_GPS: GpsState = {
  trackingActive: false,
  gpsStatus: 'INACTIVE',
  latitude: null,
  longitude: null,
  accuracyMeters: null,
  headingDeg: null,
  speedMps: null,
  address: null,
  mapsLink: null,
  error: null,
};

const AppContext = createContext<AppContextValue | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  const [language, setLanguage] = useState<LanguageCode>('en');
  const [themeMode, setThemeModeState] = useState<ThemeMode>(() => {
    try {
      return localStorage.getItem('nydrix_theme') === 'day' ? 'day' : 'night';
    } catch {
      return 'night';
    }
  });
  const [focusMode, setFocusMode] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(true);
  const [unreadNotifications, setUnreadNotifications] = useState(0);
  const [liveTelemetry, setLiveTelemetry] = useState<LiveTelemetryState>(DEFAULT_LIVE);
  const [gpsState, setGpsState] = useState<GpsState>(DEFAULT_GPS);
  const [activeEmergency, setActiveEmergency] = useState<any>(null);
  const gpsWatchIdRef = useRef<number | null>(null);
  const lastGpsSyncRef = useRef<number>(0);

  const refreshNotifications = async () => {
    if (!user) return;
    try {
      const data = await apiRequest<{ unread_count: number }>('/api/v1/notifications');
      setUnreadNotifications(data.unread_count || 0);
    } catch {
      // ignore transient errors
    }
  };

  useEffect(() => {
    try {
      localStorage.setItem('nydrix_theme', themeMode);
    } catch {
      // ignore storage quota errors
    }
    if (typeof document !== 'undefined') {
      document.documentElement.classList.toggle('day-mode', themeMode === 'day');
    }
  }, [themeMode]);

  const setThemeMode = (mode: ThemeMode) => {
    setThemeModeState(mode);
    if (user) {
      apiRequest('/api/v1/settings', {
        method: 'PUT',
        body: JSON.stringify({ theme: mode }),
      }).catch(() => {});
    }
  };

  const toggleTheme = () => {
    setThemeMode(themeMode === 'night' ? 'day' : 'night');
  };

  useEffect(() => {
    if (!user) return;
    apiRequest<{ settings: { language: LanguageCode; sound_enabled: boolean; theme?: string } }>('/api/v1/settings')
      .then((res) => {
        if (res.settings?.language === 'ta' || res.settings?.language === 'en') {
          setLanguage(res.settings.language);
        }
        if (typeof res.settings?.sound_enabled === 'boolean') {
          setSoundEnabled(res.settings.sound_enabled);
        }
        if (res.settings?.theme === 'day' || res.settings?.theme === 'night') {
          setThemeModeState(res.settings.theme);
        }
      })
      .catch(() => {});
    refreshNotifications();
  }, [user]);

  useEffect(() => {
    return () => {
      if (gpsWatchIdRef.current !== null && 'geolocation' in navigator) {
        navigator.geolocation.clearWatch(gpsWatchIdRef.current);
      }
    };
  }, []);

  const syncPositionToBackend = async (pos: GeolocationPosition, sessionId?: number | null) => {
    const now = Date.now();
    if (now - lastGpsSyncRef.current < 3500) return;
    lastGpsSyncRef.current = now;
    try {
      const res = await apiRequest<{ valid_fix: boolean; location?: any }>('/api/location/update', {
        method: 'POST',
        body: JSON.stringify({
          session_id: sessionId ?? null,
          latitude: pos.coords.latitude,
          longitude: pos.coords.longitude,
          accuracy_meters: pos.coords.accuracy,
          heading_deg: pos.coords.heading !== null && !Number.isNaN(pos.coords.heading) ? pos.coords.heading : null,
          speed_mps: pos.coords.speed !== null && !Number.isNaN(pos.coords.speed) ? pos.coords.speed : null,
          gps_status: 'ACTIVE',
        }),
      });
      if (res.location) {
        setGpsState({
          trackingActive: true,
          gpsStatus: 'ACTIVE',
          latitude: res.location.latitude,
          longitude: res.location.longitude,
          accuracyMeters: res.location.accuracy_meters,
          headingDeg: res.location.heading_deg,
          speedMps: res.location.speed_mps,
          address: res.location.address,
          mapsLink: res.location.maps_link,
          error: null,
        });
      }
    } catch (err: any) {
      setGpsState((prev) => ({ ...prev, error: err.message || 'Failed to sync GPS position' }));
    }
  };

  const handleGeolocationError = async (err: GeolocationPositionError) => {
    const status = err.code === err.PERMISSION_DENIED ? 'PERMISSION_DENIED' : 'UNAVAILABLE';
    const message =
      err.code === err.PERMISSION_DENIED
        ? 'GPS permission denied. Enable location access in your browser.'
        : 'GPS signal unavailable. Check device location services.';
    setGpsState((prev) => ({
      ...prev,
      trackingActive: false,
      gpsStatus: status,
      error: message,
    }));
    await apiRequest('/api/location/update', {
      method: 'POST',
      body: JSON.stringify({ gps_status: status }),
    }).catch(() => {});
  };

  const refreshGpsLocation = async (sessionId?: number | null) => {
    if (!('geolocation' in navigator)) {
      setGpsState((prev) => ({
        ...prev,
        gpsStatus: 'UNAVAILABLE',
        error: 'Browser Geolocation API is not supported.',
      }));
      return;
    }
    lastGpsSyncRef.current = 0;
    navigator.geolocation.getCurrentPosition(
      (pos) => syncPositionToBackend(pos, sessionId),
      handleGeolocationError,
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 5000 }
    );
  };

  const startGpsTracking = async (sessionId?: number | null) => {
    if (!('geolocation' in navigator)) {
      setGpsState((prev) => ({
        ...prev,
        gpsStatus: 'UNAVAILABLE',
        error: 'Browser Geolocation API is not supported.',
      }));
      return;
    }
    await apiRequest('/api/location/start', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId ?? null }),
    }).catch(() => {});

    setGpsState((prev) => ({ ...prev, trackingActive: true, gpsStatus: 'AWAITING_FIX', error: null }));
    refreshGpsLocation(sessionId);

    if (gpsWatchIdRef.current !== null) {
      navigator.geolocation.clearWatch(gpsWatchIdRef.current);
    }
    gpsWatchIdRef.current = navigator.geolocation.watchPosition(
      (pos) => syncPositionToBackend(pos, sessionId),
      handleGeolocationError,
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 4000 }
    );
  };

  const stopGpsTracking = async () => {
    if (gpsWatchIdRef.current !== null && 'geolocation' in navigator) {
      navigator.geolocation.clearWatch(gpsWatchIdRef.current);
      gpsWatchIdRef.current = null;
    }
    await apiRequest('/api/location/stop', { method: 'POST' }).catch(() => {});
    setGpsState((prev) => ({ ...prev, trackingActive: false, gpsStatus: 'INACTIVE' }));
  };

  const playAlertTone = (level: string) => {
    if (!soundEnabled || (level !== 'HIGH' && level !== 'PERSISTENT')) return;
    try {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = level === 'PERSISTENT' ? 660 : 520;
      gain.gain.setValueAtTime(0.08, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.35);
    } catch {
      // ignore autoplay block
    }
  };

  const t = (key: string) => translate(language, key);

  return (
    <AppContext.Provider
      value={{
        language,
        setLanguage,
        t,
        themeMode,
        setThemeMode,
        toggleTheme,
        focusMode,
        setFocusMode,
        soundEnabled,
        setSoundEnabled,
        unreadNotifications,
        refreshNotifications,
        liveTelemetry,
        setLiveTelemetry,
        playAlertTone,
        gpsState,
        startGpsTracking,
        stopGpsTracking,
        refreshGpsLocation,
        activeEmergency,
        setActiveEmergency,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useAuth/useApp must be used inside AppProvider');
  return ctx;
}

/**
 * IndexedDB + localStorage persistence for user-recorded or device-uploaded custom voice alert clips.
 */

export type AlertSeverityLevel = 'ATTENTION' | 'WARNING' | 'CRITICAL';
export type AudioAlertMode = 'tone' | 'tts' | 'custom';

export interface CustomVoiceClipMeta {
  level: AlertSeverityLevel;
  fileName: string;
  mimeType: string;
  source: 'recorded' | 'uploaded';
  updatedAt: string;
}

export interface VoiceAlertConfig {
  mode: AudioAlertMode;
  ttsVoiceUri: string;
  ttsPhrases: Record<AlertSeverityLevel, string>;
}

const CONFIG_STORAGE_KEY = 'nydrix_voice_alert_config';
const META_STORAGE_KEY = 'nydrix_voice_clip_meta';
const DB_NAME = 'nydrix_voice_alerts_db';
const STORE_NAME = 'clips';

export const DEFAULT_TTS_PHRASES: Record<AlertSeverityLevel, string> = {
  ATTENTION: 'Attention. Your eyes appear to be closed. Please stay alert.',
  WARNING: 'Warning. Prolonged eye closure detected. Please check your alertness.',
  CRITICAL: 'Critical warning. Your eyes have been closed for ten seconds. Please stop driving safely.',
};

export function loadVoiceAlertConfig(): VoiceAlertConfig {
  try {
    const raw = localStorage.getItem(CONFIG_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        mode: parsed.mode || 'tone',
        ttsVoiceUri: parsed.ttsVoiceUri || '',
        ttsPhrases: { ...DEFAULT_TTS_PHRASES, ...(parsed.ttsPhrases || {}) },
      };
    }
  } catch {
    // ignore storage errors
  }
  return { mode: 'tone', ttsVoiceUri: '', ttsPhrases: { ...DEFAULT_TTS_PHRASES } };
}

export function saveVoiceAlertConfig(cfg: VoiceAlertConfig): void {
  try {
    localStorage.setItem(CONFIG_STORAGE_KEY, JSON.stringify(cfg));
  } catch {
    // ignore
  }
}

export function loadClipMetadataMap(): Partial<Record<AlertSeverityLevel, CustomVoiceClipMeta>> {
  try {
    const raw = localStorage.getItem(META_STORAGE_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

function saveClipMetadataMap(map: Partial<Record<AlertSeverityLevel, CustomVoiceClipMeta>>): void {
  try {
    localStorage.setItem(META_STORAGE_KEY, JSON.stringify(map));
  } catch {
    // ignore
  }
}

function openVoiceDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB unavailable'));
      return;
    }
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME);
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function saveVoiceClipBlob(
  level: AlertSeverityLevel,
  blob: Blob,
  meta: Omit<CustomVoiceClipMeta, 'level' | 'updatedAt'>
): Promise<CustomVoiceClipMeta> {
  const db = await openVoiceDb();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).put(blob, level);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();

  const fullMeta: CustomVoiceClipMeta = {
    level,
    fileName: meta.fileName,
    mimeType: meta.mimeType || blob.type || 'audio/webm',
    source: meta.source,
    updatedAt: new Date().toISOString(),
  };
  const map = loadClipMetadataMap();
  map[level] = fullMeta;
  saveClipMetadataMap(map);
  return fullMeta;
}

export async function getVoiceClipBlob(level: AlertSeverityLevel): Promise<Blob | null> {
  try {
    const db = await openVoiceDb();
    const blob = await new Promise<Blob | null>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly');
      const req = tx.objectStore(STORE_NAME).get(level);
      req.onsuccess = () => resolve((req.result as Blob) || null);
      req.onerror = () => reject(req.error);
    });
    db.close();
    return blob;
  } catch {
    return null;
  }
}

export async function deleteVoiceClipBlob(level: AlertSeverityLevel): Promise<void> {
  try {
    const db = await openVoiceDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      tx.objectStore(STORE_NAME).delete(level);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // ignore
  }
  const map = loadClipMetadataMap();
  delete map[level];
  saveClipMetadataMap(map);
}

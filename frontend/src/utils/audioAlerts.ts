/**
 * Web Audio API + Device TTS + Custom Recorded/Uploaded Voice Alert Controller
 * - Supports Synth Tones, Device SpeechSynthesis Voices, and Custom Audio Files / Microphone Recordings
 * - Prevents overlapping audio, respects mute/volume, stops critical loop on ack or eye recovery
 */

import {
  AlertSeverityLevel,
  AudioAlertMode,
  getVoiceClipBlob,
  loadVoiceAlertConfig,
  saveVoiceAlertConfig,
  VoiceAlertConfig,
} from './voiceStorage';

class EyeAudioAlertController {
  private ctx: AudioContext | null = null;
  private criticalInterval: number | null = null;
  private isPlayingOneShot = false;
  private muted = false;
  private volume = 0.75;
  private activeAudioEl: HTMLAudioElement | null = null;
  private activeObjectUrl: string | null = null;
  private config: VoiceAlertConfig = loadVoiceAlertConfig();

  public getConfig(): VoiceAlertConfig {
    return this.config;
  }

  public updateConfig(partial: Partial<VoiceAlertConfig>): VoiceAlertConfig {
    this.config = {
      ...this.config,
      ...partial,
      ttsPhrases: {
        ...this.config.ttsPhrases,
        ...(partial.ttsPhrases || {}),
      },
    };
    saveVoiceAlertConfig(this.config);
    return this.config;
  }

  public setMode(mode: AudioAlertMode): void {
    this.updateConfig({ mode });
  }

  public unlock(): boolean {
    try {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!this.ctx) {
        this.ctx = new AudioCtx();
      }
      if (this.ctx.state === 'suspended') {
        this.ctx.resume();
      }
      return true;
    } catch {
      return false;
    }
  }

  public isUnlocked(): boolean {
    return Boolean(this.ctx && this.ctx.state === 'running');
  }

  public setMuted(muted: boolean): void {
    this.muted = muted;
    if (muted) {
      this.stopAllPlayback();
    }
  }

  public setVolume(vol: number): void {
    this.volume = Math.max(0, Math.min(1, vol));
    if (this.activeAudioEl) {
      this.activeAudioEl.volume = this.volume;
    }
  }

  public stopAllPlayback(): void {
    this.stopCriticalLoop();
    if (this.activeAudioEl) {
      this.activeAudioEl.pause();
      this.activeAudioEl.currentTime = 0;
      this.activeAudioEl = null;
    }
    if (this.activeObjectUrl) {
      URL.revokeObjectURL(this.activeObjectUrl);
      this.activeObjectUrl = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    this.isPlayingOneShot = false;
  }

  public async playAttentionBeep(): Promise<void> {
    await this.playByLevel('ATTENTION', false);
  }

  public async playWarningSound(): Promise<void> {
    await this.playByLevel('WARNING', false);
  }

  public startCriticalLoop(): void {
    if (this.muted || this.criticalInterval !== null) return;
    void this.playByLevel('CRITICAL', true);
    this.criticalInterval = window.setInterval(() => {
      if (!this.muted) {
        void this.playByLevel('CRITICAL', true);
      }
    }, 3200);
  }

  public stopCriticalLoop(): void {
    if (this.criticalInterval !== null) {
      window.clearInterval(this.criticalInterval);
      this.criticalInterval = null;
    }
    if (this.activeAudioEl) {
      this.activeAudioEl.pause();
      this.activeAudioEl = null;
    }
    if (this.activeObjectUrl) {
      URL.revokeObjectURL(this.activeObjectUrl);
      this.activeObjectUrl = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  }

  public async previewLevel(level: AlertSeverityLevel): Promise<void> {
    await this.playByLevel(level, true);
  }

  private async playByLevel(level: AlertSeverityLevel, allowInterrupt: boolean): Promise<void> {
    if (this.muted) return;
    if (this.isPlayingOneShot && !allowInterrupt) return;

    if (this.config.mode === 'custom') {
      const played = await this.playCustomClip(level);
      if (played) return;
    }

    if (this.config.mode === 'tts') {
      const spoke = this.playTtsPhrase(level);
      if (spoke) return;
    }

    this.playSynthTone(level);
  }

  private async playCustomClip(level: AlertSeverityLevel): Promise<boolean> {
    const blob = await getVoiceClipBlob(level);
    if (!blob) return false;
    try {
      if (this.activeAudioEl) {
        this.activeAudioEl.pause();
      }
      if (this.activeObjectUrl) {
        URL.revokeObjectURL(this.activeObjectUrl);
      }
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.volume = this.volume;
      this.activeAudioEl = audio;
      this.activeObjectUrl = url;
      this.isPlayingOneShot = true;
      audio.onended = () => {
        this.isPlayingOneShot = false;
      };
      audio.onerror = () => {
        this.isPlayingOneShot = false;
      };
      await audio.play();
      return true;
    } catch {
      this.isPlayingOneShot = false;
      return false;
    }
  }

  private playTtsPhrase(level: AlertSeverityLevel): boolean {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return false;
    try {
      const phrase = this.config.ttsPhrases[level];
      const utter = new SpeechSynthesisUtterance(phrase);
      utter.volume = this.volume;
      utter.rate = level === 'CRITICAL' ? 1.08 : 1.0;
      if (this.config.ttsVoiceUri) {
        const voices = window.speechSynthesis.getVoices();
        const match = voices.find((v) => v.voiceURI === this.config.ttsVoiceUri);
        if (match) utter.voice = match;
      }
      window.speechSynthesis.cancel();
      this.isPlayingOneShot = true;
      utter.onend = () => {
        this.isPlayingOneShot = false;
      };
      utter.onerror = () => {
        this.isPlayingOneShot = false;
      };
      window.speechSynthesis.speak(utter);
      return true;
    } catch {
      this.isPlayingOneShot = false;
      return false;
    }
  }

  private playSynthTone(level: AlertSeverityLevel): void {
    if (!this.unlock() || !this.ctx) return;
    const now = this.ctx.currentTime;

    if (level === 'ATTENTION') {
      this.isPlayingOneShot = true;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(587.33, now);
      gain.gain.setValueAtTime(0.001, now);
      gain.gain.exponentialRampToValueAtTime(Math.max(0.02, this.volume * 0.18), now + 0.04);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.35);
      osc.connect(gain);
      gain.connect(this.ctx.destination);
      osc.start(now);
      osc.stop(now + 0.36);
      window.setTimeout(() => {
        this.isPlayingOneShot = false;
      }, 380);
      return;
    }

    if (level === 'WARNING') {
      this.isPlayingOneShot = true;
      [740, 622].forEach((freq, idx) => {
        if (!this.ctx) return;
        const start = now + idx * 0.22;
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(freq, start);
        gain.gain.setValueAtTime(0.001, start);
        gain.gain.exponentialRampToValueAtTime(Math.max(0.03, this.volume * 0.35), start + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.001, start + 0.2);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(start);
        osc.stop(start + 0.21);
      });
      window.setTimeout(() => {
        this.isPlayingOneShot = false;
      }, 480);
      return;
    }

    // CRITICAL emergency pulse
    [880, 660, 880].forEach((freq, idx) => {
      if (!this.ctx) return;
      const start = now + idx * 0.19;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(freq, start);
      gain.gain.setValueAtTime(0.001, start);
      gain.gain.exponentialRampToValueAtTime(Math.max(0.05, this.volume * 0.45), start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.001, start + 0.16);
      osc.connect(gain);
      gain.connect(this.ctx.destination);
      osc.start(start);
      osc.stop(start + 0.17);
    });
  }
}

export const eyeAudioController = new EyeAudioAlertController();

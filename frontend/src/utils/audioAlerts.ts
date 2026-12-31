/**
 * Web Audio API Escalating Eye-Closure Alert System
 * - 2s Attention: soft notification beep
 * - 5s Warning: louder dual-tone warning
 * - 10s Critical: repeated emergency-style alert until acknowledged or resolved
 */

class EyeAudioAlertController {
  private ctx: AudioContext | null = null;
  private criticalInterval: number | null = null;
  private isPlayingOneShot = false;
  private muted = false;
  private volume = 0.7;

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
      this.stopCriticalLoop();
    }
  }

  public setVolume(vol: number): void {
    this.volume = Math.max(0, Math.min(1, vol));
  }

  public playAttentionBeep(): void {
    if (this.muted || this.isPlayingOneShot) return;
    if (!this.unlock() || !this.ctx) return;

    this.isPlayingOneShot = true;
    const now = this.ctx.currentTime;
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
  }

  public playWarningSound(): void {
    if (this.muted || this.isPlayingOneShot) return;
    if (!this.unlock() || !this.ctx) return;

    this.isPlayingOneShot = true;
    const now = this.ctx.currentTime;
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
  }

  public startCriticalLoop(): void {
    if (this.muted || this.criticalInterval !== null) return;
    this.playCriticalPulse();
    this.criticalInterval = window.setInterval(() => {
      if (!this.muted) {
        this.playCriticalPulse();
      }
    }, 950);
  }

  public stopCriticalLoop(): void {
    if (this.criticalInterval !== null) {
      window.clearInterval(this.criticalInterval);
      this.criticalInterval = null;
    }
  }

  private playCriticalPulse(): void {
    if (this.muted) return;
    if (!this.unlock() || !this.ctx) return;

    const now = this.ctx.currentTime;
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

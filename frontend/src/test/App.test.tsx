import { describe, expect, it } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { LandingPage } from '../pages/LandingPage';
import { LoginPage } from '../pages/AuthPages';
import { CustomVoiceAlertPanel } from '../components/CustomVoiceAlertPanel';
import { AuthProvider } from '../context/AuthContext';
import { AppProvider } from '../context/AppContext';
import { translate } from '../i18n/translations';
import { eyeAudioController } from '../utils/audioAlerts';
import { loadVoiceAlertConfig, saveVoiceAlertConfig } from '../utils/voiceStorage';

describe('NYDRIX AI Frontend', () => {
  it('renders landing page hero, CTAs, and toggles day/night theme', () => {
    localStorage.removeItem('nydrix_theme');
    document.documentElement.classList.remove('day-mode');

    render(
      <MemoryRouter>
        <AuthProvider>
          <AppProvider>
            <LandingPage />
          </AppProvider>
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getAllByText(/NYDRIX AI/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Intelligent Cognitive Load Detection for Safer Driving/i)).toBeInTheDocument();
    expect(screen.getByText(/Explore NYDRIX/i)).toBeInTheDocument();
    expect(screen.getByText(/Start Monitoring/i)).toBeInTheDocument();

    const toggleBtn = screen.getByLabelText(/Toggle Day\/Night Mode/i);
    fireEvent.click(toggleBtn);
    expect(document.documentElement.classList.contains('day-mode')).toBe(true);
    expect(localStorage.getItem('nydrix_theme')).toBe('day');

    fireEvent.click(toggleBtn);
    expect(document.documentElement.classList.contains('day-mode')).toBe(false);
    expect(localStorage.getItem('nydrix_theme')).toBe('night');
  });

  it('renders login form with email, password, and password toggle', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <AppProvider>
            <LoginPage />
          </AppProvider>
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByPlaceholderText(/driver@nydrix.ai/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Login/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Toggle password visibility/i)).toBeInTheDocument();
  });

  it('supports English and Tamil translations including dataset tab', () => {
    expect(translate('en', 'nav_dashboard')).toBe('Dashboard');
    expect(translate('en', 'nav_dataset')).toBe('Dataset & ML Lab');
    expect(translate('ta', 'nav_dashboard')).toBe('முகப்பு பலகை');
    expect(translate('ta', 'btn_start_monitoring')).toBe('கண்காணிப்பைத் தொடங்கு');
  });

  it('controls audio alert mute, volume, and custom voice config modes safely', () => {
    eyeAudioController.setVolume(0.5);
    eyeAudioController.setMuted(true);
    eyeAudioController.playAttentionBeep();
    eyeAudioController.stopCriticalLoop();
    eyeAudioController.setMuted(false);

    const cfg = eyeAudioController.updateConfig({
      mode: 'tts',
      ttsPhrases: {
        ATTENTION: 'Custom attention phrase',
        WARNING: 'Custom warning phrase',
        CRITICAL: 'Custom critical phrase',
      },
    });
    expect(cfg.mode).toBe('tts');
    expect(loadVoiceAlertConfig().ttsPhrases.CRITICAL).toBe('Custom critical phrase');
    saveVoiceAlertConfig({ ...cfg, mode: 'tone' });
    expect(loadVoiceAlertConfig().mode).toBe('tone');
  });

  it('renders CustomVoiceAlertPanel mode switcher', () => {
    render(<CustomVoiceAlertPanel compact />);
    expect(screen.getByText(/Custom Voice & Safety Alert Audio Engine/i)).toBeInTheDocument();
    expect(screen.getByText(/Synth Tones/i)).toBeInTheDocument();
    expect(screen.getByText(/Device TTS Voice/i)).toBeInTheDocument();
    expect(screen.getByText(/Custom Voice \/ File/i)).toBeInTheDocument();
  });
});

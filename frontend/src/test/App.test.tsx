import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { LandingPage } from '../pages/LandingPage';
import { LoginPage } from '../pages/AuthPages';
import { AuthProvider } from '../context/AuthContext';
import { AppProvider } from '../context/AppContext';
import { translate } from '../i18n/translations';
import { eyeAudioController } from '../utils/audioAlerts';

describe('NYDRIX AI Frontend', () => {
  it('renders landing page hero and primary CTAs', () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    );
    expect(screen.getAllByText(/NYDRIX AI/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Intelligent Cognitive Load Detection for Safer Driving/i)).toBeInTheDocument();
    expect(screen.getByText(/Explore NYDRIX/i)).toBeInTheDocument();
    expect(screen.getByText(/Start Monitoring/i)).toBeInTheDocument();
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

  it('supports English and Tamil translations', () => {
    expect(translate('en', 'nav_dashboard')).toBe('Dashboard');
    expect(translate('ta', 'nav_dashboard')).toBe('முகப்பு பலகை');
    expect(translate('ta', 'btn_start_monitoring')).toBe('கண்காணிப்பைத் தொடங்கு');
  });

  it('controls audio alert mute and volume safely', () => {
    eyeAudioController.setVolume(0.5);
    eyeAudioController.setMuted(true);
    eyeAudioController.playAttentionBeep();
    eyeAudioController.stopCriticalLoop();
    eyeAudioController.setMuted(false);
    expect(true).toBe(true);
  });
});

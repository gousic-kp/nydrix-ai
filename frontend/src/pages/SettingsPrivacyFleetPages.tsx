import React, { useEffect, useState } from 'react';
import { Globe, Lock, Moon, PhoneCall, Plus, Save, Shield, Sun, Trash2, Truck } from 'lucide-react';
import { apiRequest } from '../api/client';
import { CustomVoiceAlertPanel } from '../components/CustomVoiceAlertPanel';
import { useApp } from '../context/AppContext';
import { useAuth } from '../context/AuthContext';

export const SettingsPage: React.FC = () => {
  const { language, setLanguage, setSoundEnabled, themeMode, setThemeMode } = useApp();
  const { user, profile, refreshMe } = useAuth();
  const [settings, setSettings] = useState<any>({
    language: 'en',
    theme: themeMode,
    alert_sensitivity: 'balanced',
    sound_enabled: true,
    auto_focus_mode: true,
    focus_mode_threshold: 72,
    camera_resolution: '640x480',
    target_fps: 10,
  });
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [vehicleType, setVehicleType] = useState(profile?.vehicle_type || 'Electric Sedan');
  const [savedMsg, setSavedMsg] = useState('');

  // Emergency contacts state
  const [contacts, setContacts] = useState<any[]>([]);
  const [newContact, setNewContact] = useState({
    contact_name: '',
    mobile_number: '',
    email: '',
    relationship_label: 'Family',
    notification_preference: 'SMS_AND_EMAIL',
    consent_granted: true,
  });

  const loadContacts = () => {
    apiRequest<{ contacts: any[] }>('/api/emergency/contacts')
      .then((res) => setContacts(res.contacts || []))
      .catch(() => {});
  };

  useEffect(() => {
    apiRequest<{ settings: any }>('/api/v1/settings').then((res) => {
      if (res.settings) setSettings(res.settings);
    });
    loadContacts();
  }, []);

  const addEmergencyContact = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/api/emergency/contacts', {
      method: 'POST',
      body: JSON.stringify(newContact),
    });
    setNewContact({
      contact_name: '',
      mobile_number: '',
      email: '',
      relationship_label: 'Family',
      notification_preference: 'SMS_AND_EMAIL',
      consent_granted: true,
    });
    loadContacts();
  };

  const removeContact = async (id: number) => {
    await apiRequest(`/api/emergency/contacts/${id}`, { method: 'DELETE' });
    loadContacts();
  };

  const saveAll = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavedMsg('');
    await Promise.all([
      apiRequest('/api/v1/settings', { method: 'PUT', body: JSON.stringify(settings) }),
      apiRequest('/api/v1/auth/profile', {
        method: 'PUT',
        body: JSON.stringify({ full_name: fullName, vehicle_type: vehicleType }),
      }),
    ]);
    setLanguage(settings.language);
    setSoundEnabled(settings.sound_enabled);
    if (settings.theme === 'day' || settings.theme === 'night') {
      setThemeMode(settings.theme);
    }
    await refreshMe();
    setSavedMsg('Settings and profile preferences saved.');
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="font-display text-2xl font-bold">Platform & Account Settings</h1>
        <p className="text-xs text-[#A3A3A3]">
          Configure camera capture, alert sensitivity, audio chimes, Focus Mode triggers, and multilingual UI (English / Tamil).
        </p>
      </div>

      {savedMsg && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-300">
          {savedMsg}
        </div>
      )}

      <form onSubmit={saveAll} className="glass-card rounded-2xl p-6 space-y-5 text-xs">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-[#A3A3A3]">
              <Globe className="h-3.5 w-3.5 text-[#FF6B00]" /> Interface Language
            </label>
            <select
              value={settings.language}
              onChange={(e) => setSettings({ ...settings, language: e.target.value })}
              className="w-full rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
            >
              <option value="en">English (EN)</option>
              <option value="ta">தமிழ் (Tamil)</option>
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-[#A3A3A3]">Alert Sensitivity</label>
            <select
              value={settings.alert_sensitivity}
              onChange={(e) => setSettings({ ...settings, alert_sensitivity: e.target.value })}
              className="w-full rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
            >
              <option value="low">Low (Fewer Advisories)</option>
              <option value="balanced">Balanced (Recommended)</option>
              <option value="high">High (Early Warnings)</option>
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-[#A3A3A3]">Driver Full Name</label>
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-[#A3A3A3]">Vehicle Type</label>
            <input
              value={vehicleType}
              onChange={(e) => setVehicleType(e.target.value)}
              className="w-full rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-[#A3A3A3]">Auto Focus Mode Threshold ({settings.focus_mode_threshold}%)</label>
            <input
              type="range"
              min={45}
              max={95}
              value={settings.focus_mode_threshold}
              onChange={(e) => setSettings({ ...settings, focus_mode_threshold: Number(e.target.value) })}
              className="w-full accent-[#FF6B00]"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-[#A3A3A3]">Camera Resolution</label>
            <select
              value={settings.camera_resolution}
              onChange={(e) => setSettings({ ...settings, camera_resolution: e.target.value })}
              className="w-full rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
            >
              <option value="640x480">640 x 480 (Low Latency)</option>
              <option value="1280x720">1280 x 720 (HD)</option>
            </select>
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-[#A3A3A3]">
              {themeMode === 'day' ? (
                <Sun className="h-3.5 w-3.5 text-[#FF8A00]" />
              ) : (
                <Moon className="h-3.5 w-3.5 text-[#FF6B00]" />
              )}{' '}
              Display Mode (Day / Night)
            </label>
            <div className="grid grid-cols-2 gap-2">
              {(['night', 'day'] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => {
                    setSettings({ ...settings, theme: mode });
                    setThemeMode(mode);
                  }}
                  className={`flex items-center justify-center gap-2 rounded-xl border p-2.5 text-xs font-semibold transition ${
                    (settings.theme || themeMode) === mode
                      ? 'border-[#FF6B00] bg-[#FF6B00]/15 text-white'
                      : 'border-[#292929] bg-[#111111] text-[#A3A3A3] hover:text-white'
                  }`}
                >
                  {mode === 'night' ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
                  {mode === 'night' ? 'Night (Obsidian)' : 'Day (Light)'}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-6 pt-2">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={settings.sound_enabled}
              onChange={(e) => setSettings({ ...settings, sound_enabled: e.target.checked })}
              className="accent-[#FF6B00]"
            />
            Enable Audio Warning Tone (HIGH / PERSISTENT)
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={settings.auto_focus_mode}
              onChange={(e) => setSettings({ ...settings, auto_focus_mode: e.target.checked })}
              className="accent-[#FF6B00]"
            />
            Auto-Activate Focus Mode at Threshold
          </label>
        </div>

        <button
          type="submit"
          className="inline-flex items-center gap-2 rounded-xl bg-[#FF6B00] px-5 py-2.5 text-xs font-semibold text-black hover:bg-[#FF8A00]"
        >
          <Save className="h-4 w-4" /> Save Settings (Active Language: {language.toUpperCase()})
        </button>
      </form>

      {/* Custom Voice & Audio Alert Configuration */}
      <CustomVoiceAlertPanel />

      {/* Emergency Contacts Configuration */}
      <div className="glass-card rounded-2xl p-6 space-y-4 text-xs">
        <div className="flex items-center gap-2 font-display text-base font-semibold text-white">
          <PhoneCall className="h-4 w-4 text-[#FF6B00]" />
          Emergency Contacts & Notification Consent
        </div>
        <p className="text-[#A3A3A3]">
          Saved contacts with explicit consent receive emergency SMS/email alerts if a 10-second continuous eye-closure event is confirmed.
        </p>

        <form onSubmit={addEmergencyContact} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <input
            required
            placeholder="Contact Name"
            value={newContact.contact_name}
            onChange={(e) => setNewContact({ ...newContact, contact_name: e.target.value })}
            className="rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
          />
          <input
            required
            placeholder="Mobile (+91...)"
            value={newContact.mobile_number}
            onChange={(e) => setNewContact({ ...newContact, mobile_number: e.target.value })}
            className="rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
          />
          <input
            required
            type="email"
            placeholder="Email Address"
            value={newContact.email}
            onChange={(e) => setNewContact({ ...newContact, email: e.target.value })}
            className="rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
          />
          <input
            placeholder="Relationship (e.g. Spouse)"
            value={newContact.relationship_label}
            onChange={(e) => setNewContact({ ...newContact, relationship_label: e.target.value })}
            className="rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
          />
          <select
            value={newContact.notification_preference}
            onChange={(e) => setNewContact({ ...newContact, notification_preference: e.target.value })}
            className="rounded-xl border border-[#292929] bg-[#111111] p-2.5 text-white"
          >
            <option value="SMS_AND_EMAIL">SMS & Email</option>
            <option value="SMS_ONLY">SMS Only</option>
            <option value="EMAIL_ONLY">Email Only</option>
          </select>
          <label className="flex items-center gap-2 rounded-xl border border-[#292929] bg-[#111111] px-3 py-2 cursor-pointer">
            <input
              type="checkbox"
              checked={newContact.consent_granted}
              onChange={(e) => setNewContact({ ...newContact, consent_granted: e.target.checked })}
              className="accent-[#FF6B00]"
            />
            Consent Granted
          </label>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#FF6B00] px-4 py-2.5 font-semibold text-black hover:bg-[#FF8A00] sm:col-span-2 lg:col-span-3"
          >
            <Plus className="h-3.5 w-3.5" /> Add Emergency Contact
          </button>
        </form>

        {contacts.length > 0 && (
          <div className="space-y-2 pt-2">
            {contacts.map((c) => (
              <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#292929] bg-[#111111] px-4 py-3">
                <div>
                  <div className="font-semibold text-white">
                    {c.contact_name} ({c.relationship_label})
                  </div>
                  <div className="text-[#A3A3A3]">
                    {c.mobile_number} · {c.email} · {c.notification_preference} ·{' '}
                    <span className={c.consent_granted ? 'text-emerald-400' : 'text-amber-300'}>
                      {c.consent_granted ? 'Consented' : 'No Consent'}
                    </span>
                  </div>
                </div>
                <button
                  onClick={() => removeContact(c.id)}
                  className="rounded-lg border border-red-500/40 p-1.5 text-red-400 hover:bg-red-500/15"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export const PrivacyCentrePage: React.FC = () => {
  const [privacy, setPrivacy] = useState<any>(null);
  const [msg, setMsg] = useState('');

  const load = () => {
    apiRequest<{ privacy: any }>('/api/v1/settings').then((r) => setPrivacy(r.privacy));
  };

  useEffect(() => {
    load();
  }, []);

  const togglePref = async (key: string, val: boolean) => {
    const updated = { ...privacy, [key]: val };
    setPrivacy(updated);
    await apiRequest('/api/v1/privacy', {
      method: 'PUT',
      body: JSON.stringify({ [key]: val }),
    });
    setMsg('Privacy preference updated.');
  };

  const eraseAllData = async () => {
    if (!window.confirm('Delete all stored sessions, baselines, alerts, and notifications? This cannot be undone.')) {
      return;
    }
    const res = await apiRequest<{ message: string }>('/api/v1/privacy/personal-data', { method: 'DELETE' });
    setMsg(res.message);
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="font-display text-2xl font-bold">Privacy Centre & Consent Management</h1>
        <p className="text-xs text-[#A3A3A3]">
          NYDRIX AI processes webcam frames locally and never stores continuous video by default. You retain full control over your telemetry.
        </p>
      </div>

      {msg && (
        <div className="rounded-xl border border-[#FF6B00]/40 bg-[#FF6B00]/10 p-3 text-xs text-[#FF8A00]">
          {msg}
        </div>
      )}

      {privacy && (
        <div className="glass-card rounded-2xl p-6 space-y-4 text-xs">
          {[
            ['local_processing_only', 'Local Frame Processing Only', 'Process facial landmarks transiently in memory without raw video retention.'],
            ['store_session_metrics', 'Store Derived Session Metrics', 'Save numerical workload, attention, and fatigue summaries for analytics and reports.'],
            ['store_video_frames', 'Video Frame Storage (Disabled by Default)', 'Keep disabled to ensure zero raw video persistence.'],
            ['share_anonymized_fleet_metrics', 'Share Aggregated Metrics with Fleet Admin', 'Allow fleet safety administrators to view your aggregated scores (never raw video).'],
          ].map(([key, title, desc]) => (
            <div key={key} className="flex items-center justify-between gap-4 border-b border-[#292929] pb-4">
              <div>
                <div className="flex items-center gap-2 font-semibold text-white">
                  <Lock className="h-3.5 w-3.5 text-[#FF6B00]" />
                  {title}
                </div>
                <p className="mt-1 text-[#A3A3A3]">{desc}</p>
              </div>
              <input
                type="checkbox"
                checked={Boolean(privacy[key])}
                onChange={(e) => togglePref(key, e.target.checked)}
                className="h-4 w-4 accent-[#FF6B00]"
              />
            </div>
          ))}

          <div className="pt-2 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-2 text-[#A3A3A3]">
              <Shield className="h-4 w-4 text-emerald-400" />
              Camera Permission Status: {privacy.camera_permission_granted ? 'Granted' : 'Not Granted'}
            </div>
            <button
              onClick={eraseAllData}
              className="inline-flex items-center gap-2 rounded-xl border border-red-500/50 bg-red-500/15 px-4 py-2 font-semibold text-red-300 hover:bg-red-500/25"
            >
              <Trash2 className="h-4 w-4" /> Delete Personal Telemetry Data
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

export const FleetIntelligencePage: React.FC = () => {
  const [fleet, setFleet] = useState<any>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest('/api/v1/fleet/overview')
      .then(setFleet)
      .catch((err) => setError(err.message));
  }, []);

  if (error) {
    return (
      <div className="rounded-2xl border border-red-500/40 bg-red-500/10 p-6 text-sm text-red-300">
        {error} (Sign in as a fleet_admin account such as fleet@nydrix.ai to view Fleet Intelligence.)
      </div>
    );
  }
  if (!fleet) return <div className="p-6 text-sm text-[#A3A3A3]">Loading Fleet Intelligence...</div>;

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2.5">
          <Truck className="h-6 w-6 text-[#FF6B00]" />
          <h1 className="font-display text-2xl font-bold">Fleet Intelligence — {fleet.fleet.name}</h1>
        </div>
        <p className="mt-1 text-xs text-[#A3A3A3]">{fleet.privacy_notice}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ['Registered Drivers', fleet.aggregates.registered_drivers],
          ['Completed Sessions', fleet.aggregates.total_completed_sessions],
          ['Fleet Avg Workload', fleet.aggregates.fleet_avg_workload != null ? `${fleet.aggregates.fleet_avg_workload}%` : '--'],
          ['Total Safety Alerts', fleet.aggregates.total_safety_alerts],
        ].map(([k, v]) => (
          <div key={String(k)} className="glass-card rounded-2xl p-5">
            <div className="text-xs text-[#A3A3A3]">{k}</div>
            <div className="mt-2 font-display text-3xl font-bold text-white">{v}</div>
          </div>
        ))}
      </div>

      <div className="glass-card rounded-2xl overflow-hidden">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#292929] bg-[#111111] text-[#A3A3A3]">
            <tr>
              <th className="px-4 py-3">Driver Ref</th>
              <th className="px-4 py-3">Identity / Privacy</th>
              <th className="px-4 py-3">Sessions</th>
              <th className="px-4 py-3">Avg Workload</th>
              <th className="px-4 py-3">Raw Video Access</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#292929]">
            {fleet.drivers.map((d: any) => (
              <tr key={d.driver_ref}>
                <td className="px-4 py-3 font-mono text-[#FF8A00]">{d.driver_ref}</td>
                <td className="px-4 py-3 text-white">{d.display_name}</td>
                <td className="px-4 py-3 font-mono">{d.session_count}</td>
                <td className="px-4 py-3 font-mono">
                  {d.avg_estimated_workload != null ? `${d.avg_estimated_workload}%` : 'Consent Disabled'}
                </td>
                <td className="px-4 py-3 font-mono text-emerald-400">BLOCKED (Privacy Enforced)</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

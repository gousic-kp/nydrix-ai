import React, { useEffect, useState } from 'react';
import { Bell, Check, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useApp } from '../context/AppContext';

export const NotificationCentrePage: React.FC = () => {
  const { refreshNotifications } = useApp();
  const [items, setItems] = useState<any[]>([]);
  const [category, setCategory] = useState('');
  const [unreadOnly, setUnreadOnly] = useState(false);

  const load = async () => {
    const params = new URLSearchParams();
    if (category) params.set('category', category);
    if (unreadOnly) params.set('unread_only', 'true');
    const res = await apiRequest<{ notifications: any[] }>(`/api/v1/notifications?${params.toString()}`);
    setItems(res.notifications || []);
    refreshNotifications();
  };

  useEffect(() => {
    load();
  }, [category, unreadOnly]);

  const markRead = async (id: number) => {
    await apiRequest(`/api/v1/notifications/${id}/read`, { method: 'POST' });
    load();
  };

  const markAllRead = async () => {
    await apiRequest('/api/v1/notifications/read-all', { method: 'POST' });
    load();
  };

  const clearAll = async () => {
    await apiRequest('/api/v1/notifications/clear', { method: 'DELETE' });
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold">Notification Centre</h1>
          <p className="text-xs text-[#A3A3A3]">
            Filter safety warnings, workload changes, camera alerts, calibration updates, and session events.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={markAllRead}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-xs hover:border-[#FF6B00]"
          >
            <Check className="h-3.5 w-3.5" /> Mark All Read
          </button>
          <button
            onClick={clearAll}
            className="inline-flex items-center gap-1.5 rounded-xl border border-red-500/40 bg-red-500/10 px-3.5 py-2 text-xs text-red-300 hover:bg-red-500/20"
          >
            <Trash2 className="h-3.5 w-3.5" /> Clear All
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-xs text-white"
        >
          <option value="">All Categories</option>
          <option value="safety_warning">Safety Warnings</option>
          <option value="workload_change">Workload Changes</option>
          <option value="camera_issue">Camera Issues</option>
          <option value="calibration">Calibration</option>
          <option value="session_update">Session Updates</option>
          <option value="system">System</option>
        </select>

        <label className="flex items-center gap-2 rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-xs text-[#A3A3A3] cursor-pointer">
          <input
            type="checkbox"
            checked={unreadOnly}
            onChange={(e) => setUnreadOnly(e.target.checked)}
            className="accent-[#FF6B00]"
          />
          Unread only
        </label>
      </div>

      <div className="space-y-3">
        {!items.length ? (
          <div className="glass-card rounded-2xl p-8 text-center text-xs text-[#A3A3A3]">
            No notifications match your filter.
          </div>
        ) : (
          items.map((n) => (
            <div
              key={n.id}
              className={`glass-card rounded-2xl p-4 flex items-start justify-between gap-4 ${
                n.is_read ? 'opacity-70' : 'border-[#FF6B00]/40'
              }`}
            >
              <div className="flex items-start gap-3">
                <Bell className={`h-4 w-4 mt-0.5 ${n.is_read ? 'text-[#A3A3A3]' : 'text-[#FF6B00]'}`} />
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-white">{n.title}</span>
                    <span className="rounded bg-[#111111] px-2 py-0.5 text-[10px] font-mono text-[#FF8A00]">
                      {n.category}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-[#A3A3A3]">{n.message}</p>
                  <div className="mt-1 text-[10px] text-[#A3A3A3]">
                    {new Date(n.created_at).toLocaleString()}
                  </div>
                </div>
              </div>
              {!n.is_read && (
                <button
                  onClick={() => markRead(n.id)}
                  className="shrink-0 rounded-lg border border-[#292929] px-3 py-1 text-xs hover:border-[#FF6B00]"
                >
                  Acknowledge
                </button>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};

import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiRequest, clearAuthToken, getAuthToken, setAuthToken } from '../api/client';

export interface UserInfo {
  id: number;
  full_name: string;
  email: string;
  role: string;
  fleet_id?: number | null;
}

export interface DriverProfileInfo {
  vehicle_type: string;
  driving_experience_years: number;
  preferred_shift: string;
  avg_estimated_workload: number | null;
  avg_attention_score: number | null;
  typical_blink_rate: number | null;
  total_sessions: number;
  total_monitoring_minutes: number;
  digital_twin_summary?: Record<string, any> | null;
}

interface AuthContextValue {
  user: UserInfo | null;
  profile: DriverProfileInfo | null;
  loading: boolean;
  login: (email: string, password: string, remember: boolean) => Promise<void>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    confirm_password: string;
    vehicle_type?: string;
  }) => Promise<void>;
  logout: () => void;
  refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [profile, setProfile] = useState<DriverProfileInfo | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshMe = async () => {
    const token = getAuthToken();
    if (!token) {
      setUser(null);
      setProfile(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest<{ user: UserInfo; profile: DriverProfileInfo }>('/api/v1/auth/me');
      setUser(data.user);
      setProfile(data.profile);
    } catch {
      clearAuthToken();
      setUser(null);
      setProfile(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshMe();
  }, []);

  const login = async (email: string, password: string, remember: boolean) => {
    const res = await apiRequest<{ access_token: string; user: UserInfo }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password, remember_me: remember }),
    });
    setAuthToken(res.access_token, remember);
    setUser(res.user);
    await refreshMe();
  };

  const register = async (payload: {
    full_name: string;
    email: string;
    password: string;
    confirm_password: string;
    vehicle_type?: string;
  }) => {
    const res = await apiRequest<{ access_token: string; user: UserInfo }>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setAuthToken(res.access_token, true);
    setUser(res.user);
    await refreshMe();
  };

  const logout = () => {
    clearAuthToken();
    setUser(null);
    setProfile(null);
  };

  return (
    <AuthContext.Provider value={{ user, profile, loading, login, register, logout, refreshMe }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}

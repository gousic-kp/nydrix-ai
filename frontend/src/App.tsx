import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { DashboardLayout } from './components/Layout';
import { AppProvider } from './context/AppContext';
import { AuthProvider, useAuth } from './context/AuthContext';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { AttentionHeatmapPage } from './pages/AttentionHeatmapPage';
import { ForgotPasswordPage, LoginPage, RegisterPage } from './pages/AuthPages';
import { CompanionPage } from './pages/CompanionPage';
import { DashboardPage } from './pages/DashboardPage';
import { DatasetPage } from './pages/DatasetPage';
import { DriverIntelligencePage } from './pages/DriverIntelligencePage';
import { EmergencyCentrePage } from './pages/EmergencyCentrePage';
import { LandingPage } from './pages/LandingPage';
import { LiveMonitoringPage } from './pages/LiveMonitoringPage';
import { FocusModePage, NavigationPage, SafetyCentrePage } from './pages/NavigationFocusSafetyPages';
import { NotificationCentrePage } from './pages/NotificationCentrePage';
import { PredictivePage } from './pages/PredictivePage';
import { ScenarioLabPage } from './pages/ScenarioLabPage';
import { ReportsPage, SessionHistoryPage } from './pages/SessionsAndReportsPage';
import { FleetIntelligencePage, PrivacyCentrePage, SettingsPage } from './pages/SettingsPrivacyFleetPages';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#080808] flex items-center justify-center text-sm text-[#A3A3A3]">
        Initializing NYDRIX AI...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <DashboardLayout>{children}</DashboardLayout>;
};

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />

      <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
      <Route path="/monitoring" element={<ProtectedRoute><LiveMonitoringPage /></ProtectedRoute>} />
      <Route path="/intelligence" element={<ProtectedRoute><DriverIntelligencePage /></ProtectedRoute>} />
      <Route path="/analytics" element={<ProtectedRoute><AnalyticsPage /></ProtectedRoute>} />
      <Route path="/predictive" element={<ProtectedRoute><PredictivePage /></ProtectedRoute>} />
      <Route path="/attention" element={<ProtectedRoute><AttentionHeatmapPage /></ProtectedRoute>} />
      <Route path="/scenario-lab" element={<ProtectedRoute><ScenarioLabPage /></ProtectedRoute>} />
      <Route path="/dataset" element={<ProtectedRoute><DatasetPage /></ProtectedRoute>} />
      <Route path="/companion" element={<ProtectedRoute><CompanionPage /></ProtectedRoute>} />
      <Route path="/navigation" element={<ProtectedRoute><NavigationPage /></ProtectedRoute>} />
      <Route path="/focus" element={<ProtectedRoute><FocusModePage /></ProtectedRoute>} />
      <Route path="/safety" element={<ProtectedRoute><SafetyCentrePage /></ProtectedRoute>} />
      <Route path="/emergency" element={<ProtectedRoute><EmergencyCentrePage /></ProtectedRoute>} />
      <Route path="/notifications" element={<ProtectedRoute><NotificationCentrePage /></ProtectedRoute>} />
      <Route path="/sessions" element={<ProtectedRoute><SessionHistoryPage /></ProtectedRoute>} />
      <Route path="/reports" element={<ProtectedRoute><ReportsPage /></ProtectedRoute>} />
      <Route path="/settings" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
      <Route path="/privacy" element={<ProtectedRoute><PrivacyCentrePage /></ProtectedRoute>} />
      <Route path="/fleet" element={<ProtectedRoute><FleetIntelligencePage /></ProtectedRoute>} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppProvider>
          <AppRoutes />
        </AppProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

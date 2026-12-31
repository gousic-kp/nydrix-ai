const API_BASE = import.meta.env.VITE_API_BASE_URL || '';
const WS_BASE =
  import.meta.env.VITE_WS_BASE_URL ||
  `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;

export function getAuthToken(): string | null {
  return localStorage.getItem('nydrix_token') || sessionStorage.getItem('nydrix_token');
}

export function setAuthToken(token: string, remember: boolean): void {
  if (remember) {
    localStorage.setItem('nydrix_token', token);
    sessionStorage.removeItem('nydrix_token');
  } else {
    sessionStorage.setItem('nydrix_token', token);
    localStorage.removeItem('nydrix_token');
  }
}

export function clearAuthToken(): void {
  localStorage.removeItem('nydrix_token');
  sessionStorage.removeItem('nydrix_token');
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAuthToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      message = errBody.detail || errBody.message || message;
    } catch {
      // keep fallback
    }
    throw new Error(message);
  }
  return res.json();
}

export async function downloadPdfReport(sessionId: number, sessionCode: string): Promise<void> {
  const token = getAuthToken();
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/report.pdf`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error('Failed to generate PDF report');
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `NYDRIX_AI_Report_${sessionCode}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function buildMonitorWsUrl(sessionId: number): string {
  const token = getAuthToken() || '';
  return `${WS_BASE}/api/v1/monitoring/ws/monitor/${sessionId}?token=${encodeURIComponent(token)}`;
}

import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Compass, Eye, EyeOff, KeyRound, Lock, Mail, User } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('driver@nydrix.ai');
  const [password, setPassword] = useState('Nydrix@2026');
  const [showPw, setShowPw] = useState(false);
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!email.includes('@') || password.length < 4) {
      setError('Please enter a valid email and password.');
      return;
    }
    setBusy(true);
    try {
      await login(email, password, remember);
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#080808] flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-[#292929] bg-[#111111] p-8 shadow-orange">
        <Link to="/" className="mb-6 flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#FF6B00]/15 border border-[#FF6B00]/40">
            <Compass className="h-5 w-5 text-[#FF6B00]" />
          </div>
          <div>
            <div className="font-display text-lg font-bold">NYDRIX AI</div>
            <div className="text-[11px] text-[#A3A3A3]">Command Centre Sign In</div>
          </div>
        </Link>

        {error && (
          <div className="mb-4 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#A3A3A3]">Email Address</label>
            <div className="relative">
              <Mail className="absolute left-3.5 top-3 h-4 w-4 text-[#A3A3A3]" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-[#292929] bg-[#171717] py-2.5 pl-10 pr-4 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
                placeholder="driver@nydrix.ai"
              />
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#A3A3A3]">Password</label>
            <div className="relative">
              <Lock className="absolute left-3.5 top-3 h-4 w-4 text-[#A3A3A3]" />
              <input
                type={showPw ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-[#292929] bg-[#171717] py-2.5 pl-10 pr-10 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPw(!showPw)}
                aria-label="Toggle password visibility"
                className="absolute right-3 top-2.5 text-[#A3A3A3] hover:text-white"
              >
                {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between text-xs">
            <label className="flex items-center gap-2 text-[#A3A3A3] cursor-pointer">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
                className="rounded border-[#292929] bg-[#171717] accent-[#FF6B00]"
              />
              Remember me
            </label>
            <Link to="/forgot-password" className="text-[#FF8A00] hover:underline">
              Forgot password?
            </Link>
          </div>

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-xl bg-[#FF6B00] py-2.5 text-sm font-semibold text-black hover:bg-[#FF8A00] disabled:opacity-60 transition"
          >
            {busy ? 'Authenticating...' : 'Login'}
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-[#A3A3A3]">
          New to NYDRIX AI?{' '}
          <Link to="/register" className="text-[#FF8A00] hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
};

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [vehicleType, setVehicleType] = useState('Electric Sedan');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.');
      return;
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setBusy(true);
    try {
      await register({
        full_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
        vehicle_type: vehicleType,
      });
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.message || 'Registration failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#080808] flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-[#292929] bg-[#111111] p-8 shadow-orange">
        <Link to="/" className="mb-6 flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#FF6B00]/15 border border-[#FF6B00]/40">
            <Compass className="h-5 w-5 text-[#FF6B00]" />
          </div>
          <div>
            <div className="font-display text-lg font-bold">NYDRIX AI</div>
            <div className="text-[11px] text-[#A3A3A3]">Create Driver Intelligence Account</div>
          </div>
        </Link>

        {error && (
          <div className="mb-4 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs text-[#A3A3A3]">Full Name</label>
            <div className="relative">
              <User className="absolute left-3.5 top-3 h-4 w-4 text-[#A3A3A3]" />
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-xl border border-[#292929] bg-[#171717] py-2.5 pl-10 pr-4 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
                placeholder="Karthik Subramanian"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs text-[#A3A3A3]">Email Address</label>
            <div className="relative">
              <Mail className="absolute left-3.5 top-3 h-4 w-4 text-[#A3A3A3]" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-[#292929] bg-[#171717] py-2.5 pl-10 pr-4 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
                placeholder="name@example.com"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs text-[#A3A3A3]">Vehicle Type</label>
            <input
              type="text"
              value={vehicleType}
              onChange={(e) => setVehicleType(e.target.value)}
              className="w-full rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2.5 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-[#A3A3A3]">Password (min 8 chars)</label>
            <div className="relative">
              <Lock className="absolute left-3.5 top-3 h-4 w-4 text-[#A3A3A3]" />
              <input
                type={showPw ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-[#292929] bg-[#171717] py-2.5 pl-10 pr-10 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPw(!showPw)}
                className="absolute right-3 top-2.5 text-[#A3A3A3]"
              >
                {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs text-[#A3A3A3]">Confirm Password</label>
            <input
              type={showPw ? 'text' : 'password'}
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2.5 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-xl bg-[#FF6B00] py-2.5 text-sm font-semibold text-black hover:bg-[#FF8A00] disabled:opacity-60 transition"
          >
            {busy ? 'Creating Account...' : 'Create Account'}
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-[#A3A3A3]">
          Already registered?{' '}
          <Link to="/login" className="text-[#FF8A00] hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
};

export const ForgotPasswordPage: React.FC = () => {
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [step, setStep] = useState<'request' | 'reset'>('request');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const requestReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await apiRequest<{ message: string; dev_reset_token?: string }>(
        '/api/v1/auth/forgot-password',
        { method: 'POST', body: JSON.stringify({ email }) }
      );
      setMessage(
        res.dev_reset_token
          ? `${res.message} Code: ${res.dev_reset_token}`
          : res.message
      );
      if (res.dev_reset_token) setResetToken(res.dev_reset_token);
      setStep('reset');
    } catch (err: any) {
      setError(err.message);
    }
  };

  const completeReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await apiRequest('/api/v1/auth/reset-password', {
        method: 'POST',
        body: JSON.stringify({ email, reset_token: resetToken, new_password: newPassword }),
      });
      navigate('/login');
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-[#080808] flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border border-[#292929] bg-[#111111] p-8">
        <div className="mb-4 flex items-center gap-2 text-[#FF6B00]">
          <KeyRound className="h-5 w-5" />
          <h1 className="font-display text-xl font-bold text-white">Reset Password</h1>
        </div>
        {message && (
          <div className="mb-4 rounded-xl border border-[#FF6B00]/40 bg-[#FF6B00]/10 p-3 text-xs text-[#FF8A00]">
            {message}
          </div>
        )}
        {error && (
          <div className="mb-4 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
            {error}
          </div>
        )}

        {step === 'request' ? (
          <form onSubmit={requestReset} className="space-y-4">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Enter your registered email"
              className="w-full rounded-xl border border-[#292929] bg-[#171717] px-4 py-2.5 text-sm text-white focus:border-[#FF6B00] focus:outline-none"
            />
            <button className="w-full rounded-xl bg-[#FF6B00] py-2.5 text-sm font-semibold text-black hover:bg-[#FF8A00]">
              Generate Reset Code
            </button>
          </form>
        ) : (
          <form onSubmit={completeReset} className="space-y-4">
            <input
              type="text"
              required
              value={resetToken}
              onChange={(e) => setResetToken(e.target.value)}
              placeholder="Reset Code"
              className="w-full rounded-xl border border-[#292929] bg-[#171717] px-4 py-2.5 text-sm text-white"
            />
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="New Password (min 8 chars)"
              className="w-full rounded-xl border border-[#292929] bg-[#171717] px-4 py-2.5 text-sm text-white"
            />
            <button className="w-full rounded-xl bg-[#FF6B00] py-2.5 text-sm font-semibold text-black hover:bg-[#FF8A00]">
              Update Password
            </button>
          </form>
        )}

        <div className="mt-5 text-center text-xs">
          <Link to="/login" className="text-[#A3A3A3] hover:text-white">
            Back to Login
          </Link>
        </div>
      </div>
    </div>
  );
};

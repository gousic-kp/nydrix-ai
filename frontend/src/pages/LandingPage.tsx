import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  Compass,
  Eye,
  Lock,
  Moon,
  ShieldCheck,
  Sliders,
  Sparkles,
  Sun,
  Wifi,
} from 'lucide-react';
import { FuturisticAiNodeVisual, GlowingRoadBackground } from '../components/BrandVisuals';
import { useApp } from '../context/AppContext';

export const LandingPage: React.FC = () => {
  const { themeMode, toggleTheme } = useApp();
  return (
    <div className="min-h-screen bg-[#080808] text-white">
      {/* Sticky Navigation */}
      <header className="sticky top-0 z-50 border-b border-[#292929] bg-[#080808]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <a href="#home" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#FF6B00]/15 border border-[#FF6B00]/50">
              <Compass className="h-5 w-5 text-[#FF6B00]" />
            </div>
            <div>
              <span className="font-display text-lg font-bold tracking-wider">NYDRIX AI</span>
            </div>
          </a>

          <nav className="hidden md:flex items-center gap-7 text-sm text-[#A3A3A3]">
            <a href="#home" className="hover:text-white transition">Home</a>
            <a href="#features" className="hover:text-white transition">Features</a>
            <a href="#technology" className="hover:text-white transition">Technology</a>
            <a href="#how-it-works" className="hover:text-white transition">How It Works</a>
            <a href="#about" className="hover:text-white transition">About</a>
            <a href="#contact" className="hover:text-white transition">Contact</a>
          </nav>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle Day/Night Mode"
              title={themeMode === 'night' ? 'Switch to Day Mode' : 'Switch to Night Mode'}
              className="flex items-center gap-1.5 rounded-xl border border-[#292929] px-3 py-2 text-xs font-medium text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white transition"
            >
              {themeMode === 'night' ? (
                <>
                  <Sun className="h-4 w-4 text-[#FF8A00]" />
                  <span className="hidden sm:inline">Day</span>
                </>
              ) : (
                <>
                  <Moon className="h-4 w-4 text-[#FF6B00]" />
                  <span className="hidden sm:inline">Night</span>
                </>
              )}
            </button>
            <Link
              to="/login"
              className="rounded-xl border border-[#292929] px-4 py-2 text-sm font-medium text-[#A3A3A3] hover:border-[#FF6B00] hover:text-white transition"
            >
              Login
            </Link>
            <Link
              to="/register"
              className="rounded-xl bg-[#FF6B00] px-4 py-2 text-sm font-semibold text-black hover:bg-[#FF8A00] transition shadow-orange-sm"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section id="home" className="relative overflow-hidden border-b border-[#292929] py-20 lg:py-28">
        <GlowingRoadBackground />
        <div className="relative z-10 mx-auto grid max-w-7xl grid-cols-1 items-center gap-12 px-6 lg:grid-cols-2">
          <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.55 }}>
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-[#FF6B00]/40 bg-[#FF6B00]/10 px-3.5 py-1 text-xs font-medium text-[#FF8A00]">
              <Sparkles className="h-3.5 w-3.5" />
              Intelligence That Understands the Driver
            </div>
            <h1 className="font-display text-4xl font-bold tracking-tight sm:text-5xl lg:text-6xl leading-tight">
              <span className="text-[#FF6B00] nydrix-text-glow">NYDRIX AI</span>
              <br />
              Intelligent Cognitive Load Detection for Safer Driving.
            </h1>
            <p className="mt-6 max-w-xl text-base leading-relaxed text-[#A3A3A3] sm:text-lg">
              An AI-powered driver intelligence system that analyses behavioural signals and driving conditions to
              estimate cognitive workload and provide adaptive safety assistance.
            </p>
            <div className="mt-8 flex flex-wrap gap-4">
              <a
                href="#features"
                className="inline-flex items-center gap-2 rounded-xl border border-[#292929] bg-[#171717] px-6 py-3.5 text-sm font-semibold text-white hover:border-[#FF6B00] transition"
              >
                Explore NYDRIX
              </a>
              <Link
                to="/monitoring"
                className="inline-flex items-center gap-2 rounded-xl bg-[#FF6B00] px-6 py-3.5 text-sm font-semibold text-black hover:bg-[#FF8A00] transition shadow-orange"
              >
                Start Monitoring <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </motion.div>

          <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.6 }}>
            <FuturisticAiNodeVisual />
          </motion.div>
        </div>
      </section>

      {/* Platform Introduction & Features */}
      <section id="features" className="mx-auto max-w-7xl px-6 py-20">
        <div className="max-w-2xl">
          <h2 className="font-display text-3xl font-bold">Core Intelligence Modules</h2>
          <p className="mt-3 text-[#A3A3A3]">
            Built around real-time computer vision, individualized behavioural baselines, contextual risk scoring, and
            strict privacy controls.
          </p>
        </div>
        <div className="mt-10 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {[
            {
              icon: Eye,
              title: 'Live Webcam Landmark Tracking',
              desc: 'Tracks 478 MediaPipe facial landmarks, eye aspect ratio, blink rate, head pose, and estimated gaze zones over WebSocket.',
            },
            {
              icon: Sliders,
              title: 'Personal Cognitive Baseline',
              desc: 'Calibrates to each driver’s baseline blink frequency, head motion, and gaze variance before estimating workload changes.',
            },
            {
              icon: BrainCircuit,
              title: 'Multi-Signal Workload Engine',
              desc: 'Combines observable behavioural deviations with driving context into transparent, explainable experimental estimates.',
            },
            {
              icon: Activity,
              title: 'Separate Fatigue Analysis',
              desc: 'Monitors PERCLOS, prolonged eye closure events, and head nods independently of cognitive workload without medical claims.',
            },
            {
              icon: ShieldCheck,
              title: 'Adaptive Safety Alerts & Focus Mode',
              desc: 'Cooldown-protected advisories escalate from silent monitoring to Focus Mode distraction reduction—never controlling the vehicle.',
            },
            {
              icon: Wifi,
              title: 'NYDRIX Intelligence & Scenario Lab',
              desc: 'Explore 9 isolated driving scenarios (clearly marked SIMULATED) and query a data-grounded AI Companion.',
            },
          ].map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="glass-card rounded-2xl p-6 hover:border-[#FF6B00]/50 transition">
                <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[#FF6B00]/15 text-[#FF6B00]">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="font-display text-lg font-semibold">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#A3A3A3]">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Technology Overview */}
      <section id="technology" className="border-y border-[#292929] bg-[#111111] py-20">
        <div className="mx-auto max-w-7xl px-6">
          <h2 className="font-display text-3xl font-bold">Technology Stack & Architecture</h2>
          <p className="mt-2 max-w-2xl text-[#A3A3A3]">
            End-to-end modular pipeline connecting browser webcam streams to OpenCV, MediaPipe Face Landmarker,
            scikit-learn feature scaling, FastAPI WebSockets, and SQLite/PostgreSQL storage.
          </p>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { tag: 'VISION', title: 'OpenCV + MediaPipe', body: 'Real-time EAR, iris gaze offset, PnP head pose, and lighting health gating.' },
              { tag: 'ML / AI', title: 'Scikit-Learn + NumPy', body: 'Baseline-normalized experimental scoring with confidence and sensor reliability checks.' },
              { tag: 'BACKEND', title: 'FastAPI + WebSockets', body: 'Low-latency bidirectional telemetry, JWT + bcrypt auth, and ReportLab PDF export.' },
              { tag: 'FRONTEND', title: 'React + TypeScript + Recharts', body: 'Obsidian & neon-orange cockpit with Focus Mode, Bilingual EN/TA UI, and live charts.' },
            ].map((item) => (
              <div key={item.tag} className="rounded-2xl border border-[#292929] bg-[#171717] p-5">
                <div className="text-[11px] font-mono font-semibold text-[#FF8A00]">{item.tag}</div>
                <div className="mt-1 font-display text-base font-semibold">{item.title}</div>
                <p className="mt-2 text-xs leading-relaxed text-[#A3A3A3]">{item.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-6 py-20">
        <h2 className="font-display text-3xl font-bold">How NYDRIX AI Works</h2>
        <div className="mt-10 grid gap-6 md:grid-cols-4">
          {[
            ['01', 'Grant Permission & Calibrate', 'Activate webcam locally, verify lighting quality, and capture your personal baseline.'],
            ['02', 'Extract Behavioural Signals', 'Measure blink cadence, eye closure duration, head motion, and gaze zone shifts.'],
            ['03', 'Estimate Context & Workload', 'Combine behavioural deltas with traffic/weather context into explainable estimates.'],
            ['04', 'Adapt & Review Insights', 'Trigger gentle advisories, Focus Mode, AI Companion insights, and PDF session reports.'],
          ].map(([step, title, desc]) => (
            <div key={step} className="rounded-2xl border border-[#292929] bg-[#171717] p-6">
              <div className="font-mono text-2xl font-bold text-[#FF6B00]">{step}</div>
              <h3 className="mt-3 font-display text-base font-semibold">{title}</h3>
              <p className="mt-2 text-xs leading-relaxed text-[#A3A3A3]">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Privacy & Security + About */}
      <section id="about" className="border-t border-[#292929] bg-[#111111] py-20">
        <div className="mx-auto grid max-w-7xl gap-10 px-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-[#292929] bg-[#171717] p-8">
            <div className="flex items-center gap-3 text-[#FF6B00]">
              <Lock className="h-6 w-6" />
              <h2 className="font-display text-2xl font-bold text-white">Privacy & Security First</h2>
            </div>
            <ul className="mt-5 space-y-3 text-sm text-[#A3A3A3]">
              <li>• Camera activates only after explicit user permission.</li>
              <li>• Zero continuous video storage by default—only derived numerical metrics are saved.</li>
              <li>• Unreliable sensor frames (no face / poor lighting) stop workload estimation instead of fabricating values.</li>
              <li>• Bcrypt password hashing, JWT authentication, RBAC fleet privacy, and one-click personal data deletion.</li>
            </ul>
          </div>

          <div id="contact" className="rounded-2xl border border-[#292929] bg-[#171717] p-8">
            <h2 className="font-display text-2xl font-bold">About & Contact</h2>
            <p className="mt-3 text-sm leading-relaxed text-[#A3A3A3]">
              NYDRIX AI is designed as an explainable, privacy-conscious driver cognitive workload research and safety
              intelligence platform. All workload percentages are experimental estimates rather than clinical diagnoses.
            </p>
            <div className="mt-6 space-y-2 text-sm text-[#A3A3A3]">
              <div>
                <span className="text-white font-medium">Demo Driver Account:</span>{' '}
                <code className="text-[#FF8A00]">driver@nydrix.ai</code> / <code className="text-[#FF8A00]">Nydrix@2026</code>
              </div>
              <div>
                <span className="text-white font-medium">Demo Fleet Admin:</span>{' '}
                <code className="text-[#FF8A00]">fleet@nydrix.ai</code> / <code className="text-[#FF8A00]">FleetAdmin@2026</code>
              </div>
              <div>
                <span className="text-white font-medium">Platform Support:</span> engineering@nydrix.ai
              </div>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-[#292929] bg-[#080808] py-8">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-6 text-xs text-[#A3A3A3] sm:flex-row">
          <div>© {new Date().getFullYear()} NYDRIX AI — Intelligence That Understands the Driver.</div>
          <div className="flex gap-6">
            <Link to="/login" className="hover:text-white">Login</Link>
            <Link to="/register" className="hover:text-white">Get Started</Link>
            <Link to="/privacy" className="hover:text-white">Privacy Centre</Link>
          </div>
        </div>
      </footer>
    </div>
  );
};

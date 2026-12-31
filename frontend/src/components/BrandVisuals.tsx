import React, { useEffect, useRef } from 'react';

export const GlowingRoadBackground: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animId = 0;
    let offset = 0;

    const resize = () => {
      canvas.width = canvas.offsetWidth;
      canvas.height = canvas.offsetHeight;
    };
    resize();
    window.addEventListener('resize', resize);

    const draw = () => {
      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      // Horizon glow
      const horizonY = h * 0.48;
      const rad = ctx.createRadialGradient(w * 0.5, horizonY, 10, w * 0.5, horizonY, w * 0.48);
      rad.addColorStop(0, 'rgba(255, 107, 0, 0.22)');
      rad.addColorStop(0.5, 'rgba(255, 138, 0, 0.06)');
      rad.addColorStop(1, 'rgba(8, 8, 8, 0)');
      ctx.fillStyle = rad;
      ctx.fillRect(0, 0, w, h);

      // Perspective highway grid
      ctx.strokeStyle = 'rgba(255, 107, 0, 0.16)';
      ctx.lineWidth = 1;
      const vanishX = w * 0.5;
      const roadSpread = w * 0.65;

      for (let i = -5; i <= 5; i++) {
        ctx.beginPath();
        ctx.moveTo(vanishX + i * 18, horizonY);
        ctx.lineTo(vanishX + i * (roadSpread / 5), h);
        ctx.stroke();
      }

      // Moving horizon-to-foreground lane pulses
      offset = (offset + 0.014) % 1;
      for (let k = 0; k < 10; k++) {
        const t = ((k / 10 + offset) % 1);
        const y = horizonY + Math.pow(t, 2.2) * (h - horizonY);
        const alpha = Math.min(0.45, t * 0.5);
        ctx.strokeStyle = `rgba(255, 138, 0, ${alpha})`;
        ctx.beginPath();
        ctx.moveTo(vanishX - t * roadSpread, y);
        ctx.lineTo(vanishX + t * roadSpread, y);
        ctx.stroke();
      }

      // Center glowing highway dashes
      ctx.strokeStyle = 'rgba(255, 138, 0, 0.65)';
      ctx.lineWidth = 2.5;
      for (let k = 0; k < 7; k++) {
        const t1 = (k / 7 + offset) % 1;
        const t2 = Math.min(1, t1 + 0.06);
        const y1 = horizonY + Math.pow(t1, 2.2) * (h - horizonY);
        const y2 = horizonY + Math.pow(t2, 2.2) * (h - horizonY);
        ctx.beginPath();
        ctx.moveTo(vanishX, y1);
        ctx.lineTo(vanishX, y2);
        ctx.stroke();
      }

      animId = requestAnimationFrame(draw);
    };

    draw();
    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener('resize', resize);
    };
  }, []);

  return <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 h-full w-full opacity-80" />;
};

export const FuturisticAiNodeVisual: React.FC = () => {
  return (
    <div className="relative mx-auto flex h-72 w-full max-w-md items-center justify-center rounded-2xl border border-[#292929] bg-[#111111]/90 p-6 shadow-orange">
      <svg viewBox="0 0 360 220" className="h-full w-full">
        <defs>
          <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FF8A00" stopOpacity="0.65" />
            <stop offset="100%" stopColor="#FF6B00" stopOpacity="0" />
          </radialGradient>
        </defs>
        <circle cx="180" cy="110" r="88" fill="url(#coreGlow)" />
        <circle cx="180" cy="110" r="68" fill="none" stroke="#292929" strokeWidth="1.5" strokeDasharray="6 6" />
        <circle cx="180" cy="110" r="46" fill="none" stroke="#FF6B00" strokeOpacity="0.55" strokeWidth="1.5" />

        {/* Telemetry links */}
        {[
          [48, 45],
          [312, 45],
          [42, 175],
          [318, 175],
          [180, 22],
          [180, 198],
        ].map(([nx, ny], idx) => (
          <g key={idx}>
            <line x1="180" y1="110" x2={nx} y2={ny} stroke="#FF6B00" strokeOpacity="0.4" strokeWidth="1.2" />
            <circle cx={nx} cy={ny} r="5" fill="#171717" stroke="#FF8A00" strokeWidth="1.8" />
          </g>
        ))}

        {/* Stylized driver eye / sensor reticle */}
        <path
          d="M 135 110 Q 180 72 225 110 Q 180 148 135 110 Z"
          fill="#080808"
          stroke="#FF8A00"
          strokeWidth="2"
        />
        <circle cx="180" cy="110" r="14" fill="none" stroke="#FF6B00" strokeWidth="2" />
        <circle cx="180" cy="110" r="5" fill="#FF8A00" />
      </svg>
      <div className="absolute bottom-3 left-4 right-4 flex items-center justify-between text-[11px] font-mono text-[#A3A3A3]">
        <span>FACE LANDMARKER · 478 PTS</span>
        <span className="text-[#FF8A00]">ADAPTIVE ENGINE</span>
      </div>
    </div>
  );
};

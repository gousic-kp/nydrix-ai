/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        nydrix: {
          bg: '#080808',
          secondary: '#111111',
          card: '#171717',
          orange: '#FF6B00',
          glow: '#FF8A00',
          border: '#292929',
          muted: '#A3A3A3',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Space Grotesk', 'Inter', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      boxShadow: {
        orange: '0 0 24px rgba(255, 107, 0, 0.28)',
        'orange-sm': '0 0 12px rgba(255, 138, 0, 0.22)',
      },
    },
  },
  plugins: [],
};

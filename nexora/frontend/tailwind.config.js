/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        obsidian: '#090b10',
        panel: '#0f121a',
        elevated: '#151925',
        border: '#222838',
        accent: '#7c6cf6',
        accent2: '#38bdf8',
        muted: '#8b93a7',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 40px -12px rgba(124, 108, 246, 0.35)',
      },
    },
  },
  plugins: [],
}

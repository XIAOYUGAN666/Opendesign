/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: '#1E293B',
          hover: '#0F172A',
          light: '#E0F2FE',
        },
        secondary: '#0891B2',
        cta: {
          DEFAULT: '#16A34A',
          hover: '#15803D',
        },
        brand: {
          magenta: '#DB2777',
          subtle: '#FDF2F8',
        },
        background: '#F6F8FA',
        surface: '#FFFFFF',
        subtle: '#F1F5F9',
        text: {
          DEFAULT: '#0F172A',
          muted: '#475569',
          light: '#F8FAFC',
        },
        border: '#CBD5E1',
        line: '#E2E8F0',
        status: {
          success: '#16A34A',
          running: '#0891B2',
          warning: '#D97706',
          danger: '#DC2626',
          muted: '#64748B',
        },
      },
      fontFamily: {
        sans: ['Fira Sans', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['Fira Code', 'monospace'],
      },
      animation: {
        'fade-in': 'fadeIn 0.18s ease-out',
        'slide-up': 'slideUp 0.22s ease-out',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { transform: 'translateY(10px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        }
      }
    },
  },
  plugins: [],
}

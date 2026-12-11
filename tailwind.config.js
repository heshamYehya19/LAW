/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        forest: { 50: '#eef5f0', 100: '#d5e7db', 200: '#a9cfb6', 400: '#4f8a64', 600: '#1f5a3a', 700: '#17482e', 800: '#113823', 900: '#0b2618' },
        cream: { 50: '#fdfbf6', 100: '#f8f3e8', 200: '#efe6d2', 300: '#e3d5b6' },
        gold: { 300: '#e2c78b', 400: '#cfa95a', 500: '#b88d3b', 600: '#946f2a' },
        ink: { 500: '#5b5f58', 700: '#33372f', 900: '#1b1e19' },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans Arabic"', 'system-ui', 'sans-serif'],
        serif: ['"Amiri"', '"IBM Plex Sans Arabic"', 'serif'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(17,56,35,.06), 0 8px 28px -12px rgba(17,56,35,.18)',
      },
      keyframes: {
        rise: { '0%': { opacity: 0, transform: 'translateY(10px)' }, '100%': { opacity: 1, transform: 'none' } },
        shimmer: { '0%': { backgroundPosition: '100% 0' }, '100%': { backgroundPosition: '-100% 0' } },
        floaty: { '0%,100%': { transform: 'translateY(0)' }, '50%': { transform: 'translateY(-4px)' } },
      },
      animation: { shimmer: 'shimmer 1.4s linear infinite', rise: 'rise .5s ease-out both', floaty: 'floaty 3.5s ease-in-out infinite' },
    },
  },
  plugins: [],
};

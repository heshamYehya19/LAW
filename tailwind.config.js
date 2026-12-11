/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // forest-800/900 = deep navy (structure, headings); forest-50…700 = rich emerald (accents, success)
        forest: { 50: '#ecf6f1', 100: '#d3ebe0', 200: '#a6d6c1', 400: '#3f9a7c', 600: '#14765a', 700: '#0f5c46', 800: '#15294a', 900: '#0d1b33' },
        emerald: { 600: '#14765a', 700: '#0f5c46' },
        // ivory surfaces and soft stone borders
        cream: { 50: '#fbf9f4', 100: '#f5f1e8', 200: '#e9e3d6', 300: '#d9d1c1' },
        // restrained champagne
        gold: { 300: '#e7d6ae', 400: '#cbac6e', 500: '#b08f52', 600: '#866a35' },
        ink: { 500: '#5b5f58', 700: '#33372f', 900: '#1b1e19' },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans Arabic"', 'system-ui', 'sans-serif'],
        serif: ['"Amiri"', '"IBM Plex Sans Arabic"', 'serif'],
        display: ['"Alexandria"', '"IBM Plex Sans Arabic"', 'sans-serif'],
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

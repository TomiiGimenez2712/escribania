/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        notaria: {
          50: '#f4f7fb',
          100: '#e6eef7',
          200: '#c7dbf0',
          500: '#2d5a8c',
          600: '#1f4470',
          700: '#173457',
          800: '#102540',
        },
      },
    },
  },
  plugins: [],
}

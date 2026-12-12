/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f0f5fa',
          100: '#dce7f3',
          600: '#1e4e8c',
          700: '#163b6d',
          800: '#0f2b52',
          900: '#091c38',
        },
        saffron: {
          50: '#fff7ed',
          100: '#ffedd5',
          500: '#f97316',
          600: '#ea580c',
        },
        indiaGreen: {
          50: '#f0fdf4',
          600: '#15803d',
          700: '#166534',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Noto Sans Tamil', 'Noto Sans Devanagari', 'Noto Sans Oriya', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}

/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/web/templates/**/*.html",
    "./app/web/static/**/*.js"
  ],
  theme: {
    extend: {
      colors: {
        brand: '#11485B',
      },
    },
  },
  plugins: [],
}


/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        panel: "#12161f",
        panel2: "#171c27",
        edge: "#232a38",
        accent: "#38bdf8",
      },
    },
  },
  plugins: [],
};

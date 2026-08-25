/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        void: "#0a0d12",
        panel: "#12161c",
        raised: "#171d26",
        hairline: "#232a36",
        ink: "#e8ecf1",
        dim: "#7d8798",
        signal: "#2dd4bf",
        amber: "#f5a524",
        crimson: "#ef4444",
        go: "#22c55e",
        edge: "#232a36",
        panel2: "#171d26",
        accent: "#2dd4bf",
      },
      fontFamily: {
        display: ["Space Grotesk", "sans-serif"],
        body: ["IBM Plex Sans", "sans-serif"],
        mono: ["IBM Plex Mono", "monospace"],
      },
    },
  },
  plugins: [],
};

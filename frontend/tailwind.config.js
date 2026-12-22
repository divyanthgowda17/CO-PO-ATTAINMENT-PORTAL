/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ['"Inter"', "ui-sans-serif", "system-ui", "Segoe UI", "Roboto", "sans-serif"] },
      colors: {
        navy: { 50: "#f1f5fb", 100: "#dfe8f5", 200: "#c0d1ea", 300: "#93b0d9", 400: "#5f86c2", 500: "#3d66a8", 600: "#2c4f8c", 700: "#243f70", 800: "#1c3157", 900: "#14223d", 950: "#0c1528" },
      },
      boxShadow: { card: "0 1px 2px rgba(16,24,40,.06), 0 1px 3px rgba(16,24,40,.08)" },
    },
  },
  plugins: [],
};

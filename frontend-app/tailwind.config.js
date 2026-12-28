/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        brand: {
          primary: "#2563EB",
          secondary: "#6366F1",
          accent: "#14B8A6",
          success: "#16A34A",
          warning: "#F59E0B",
          error: "#DC2626",
        },
      },
    },
  },
  plugins: [],
};

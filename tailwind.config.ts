import type { Config } from "tailwindcss";

const config: Config = {
  future: { hoverOnlyWhenSupported: true },
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      borderRadius: {
        lg: "4px",
        xl: "6px",
        "2xl": "8px",
        "3xl": "10px",
      },
      colors: {
        slate: {
          50: "#f3faf5", 100: "#e6f4eb", 200: "#d3e8da", 300: "#b8d6c2",
          400: "#6c977b", 500: "#4c7359", 600: "#42664e", 700: "#365d44",
          800: "#2b543b", 900: "#215136", 950: "#18502f",
        },
        farm: {
          50: "rgb(var(--farm-50) / <alpha-value>)",
          100: "rgb(var(--farm-100) / <alpha-value>)",
          200: "rgb(var(--farm-200) / <alpha-value>)",
          300: "rgb(var(--farm-300) / <alpha-value>)",
          400: "rgb(var(--farm-400) / <alpha-value>)",
          500: "rgb(var(--farm-500) / <alpha-value>)",
          600: "rgb(var(--farm-600) / <alpha-value>)",
          700: "rgb(var(--farm-700) / <alpha-value>)",
          800: "rgb(var(--farm-800) / <alpha-value>)",
          900: "rgb(var(--farm-900) / <alpha-value>)",
          950: "rgb(var(--farm-950) / <alpha-value>)"
        },
        ink: "rgb(var(--ink-color) / <alpha-value>)",
        canvas: "rgb(var(--canvas-color) / <alpha-value>)"
      },
      boxShadow: {
        card: "0 1px 2px rgba(18, 45, 29, 0.04), 0 8px 24px rgba(18, 45, 29, 0.05)",
        float: "0 18px 50px rgba(15, 41, 25, 0.18)"
      },
      fontFamily: {
        sans: ["Nunito", "Segoe UI", "Arial", "sans-serif"]
      }
    },
  },
  plugins: [],
};

export default config;

import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "var(--background)",
        foreground: "var(--foreground)",
        editorial: {
          bg: "#07090e",
          surface: "#0e121a",
          card: "#131824",
          cardHover: "#182030",
          border: "#20283a",
          borderLight: "#2c3850",
          muted: "#3b4864",
          subtle: "#505f80",
        },
        ivory: {
          50: "#fcfbf9",
          100: "#f6f3eb",
          200: "#ebe5d8",
          300: "#ded5c2",
          400: "#ccbfa8",
          500: "#b5a386",
          600: "#8e7e64",
          700: "#6e614b",
          800: "#4e4433",
          900: "#312a1f",
        },
        signal: {
          50: "#fff7ed",
          100: "#ffedd5",
          200: "#fed7aa",
          300: "#fdba74",
          400: "#fb923c",
          500: "#f97316",
          600: "#ea580c",
          700: "#c2410c",
          800: "#9a3412",
          900: "#7c2d12",
        },
        epistemic: {
          observation: "#10b981",
          reanalysis: "#0ea5e9",
          hydrological: "#06b6d4",
          geospatial: "#14b8a6",
          news: "#f59e0b",
          archived: "#8b5cf6",
          allegation: "#f43f5e",
          hypothesis: "#a855f7",
        },
      },
      fontFamily: {
        serif: ["Georgia", "Cambria", '"Times New Roman"', "serif"],
        mono: ['"JetBrains Mono"', '"Fira Code"', "Menlo", "Monaco", "Consolas", "monospace"],
        sans: ['-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', '"Helvetica Neue"', 'Arial', 'sans-serif'],
      },
      boxShadow: {
        glow: "0 0 20px -3px rgba(249, 115, 22, 0.25)",
        "glow-lg": "0 0 35px -5px rgba(249, 115, 22, 0.35)",
        "card-subtle": "0 4px 20px -2px rgba(0, 0, 0, 0.5)",
      },
      animation: {
        "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "radar-sweep": "radarSweep 6s linear infinite",
        "float-slow": "float 5s ease-in-out infinite",
      },
      keyframes: {
        radarSweep: {
          "0%": { transform: "rotate(0deg)" },
          "100%": { transform: "rotate(360deg)" },
        },
        float: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-6px)" },
        },
      },
    },
  },
  plugins: [],
};

export default config;

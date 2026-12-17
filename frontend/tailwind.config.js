/** @type {import('tailwindcss').Config} */
// Tokens mirror frontend/DESIGN.md. Components must read these — no ad-hoc hex.
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        // Neutral + surface tokens are CSS-variable driven so a `.dark` class can
        // remap them platform-wide. Light values equal the previous hex exactly,
        // so light mode renders identically. See index.css :root / .dark.
        ink: {
          950: "rgb(var(--c-ink-950) / <alpha-value>)",
          900: "rgb(var(--c-ink-900) / <alpha-value>)",
          800: "rgb(var(--c-ink-800) / <alpha-value>)",
          700: "rgb(var(--c-ink-700) / <alpha-value>)",
        },
        // Elevated dark surfaces (formerly bg-ink-*): buttons, sidebar, headers.
        invert: {
          950: "rgb(var(--c-invert-950) / <alpha-value>)",
          900: "rgb(var(--c-invert-900) / <alpha-value>)",
          800: "rgb(var(--c-invert-800) / <alpha-value>)",
        },
        // Card / panel surface (formerly bg-white).
        surface: {
          DEFAULT: "rgb(var(--c-surface) / <alpha-value>)",
          2: "rgb(var(--c-surface-2) / <alpha-value>)",
        },
        slate: {
          50: "rgb(var(--c-slate-50) / <alpha-value>)",
          100: "rgb(var(--c-slate-100) / <alpha-value>)",
          200: "rgb(var(--c-slate-200) / <alpha-value>)",
          300: "rgb(var(--c-slate-300) / <alpha-value>)",
          400: "rgb(var(--c-slate-400) / <alpha-value>)",
          500: "rgb(var(--c-slate-500) / <alpha-value>)",
          600: "rgb(var(--c-slate-600) / <alpha-value>)",
          700: "rgb(var(--c-slate-700) / <alpha-value>)",
          800: "rgb(var(--c-slate-800) / <alpha-value>)",
          900: "rgb(var(--c-slate-900) / <alpha-value>)",
          950: "rgb(var(--c-slate-950) / <alpha-value>)",
        },
        // Company navy (lareitcloudsolutions.com). CSS-variable driven so dark
        // mode can lighten it; values live in index.css :root / .dark.
        brand: {
          50: "rgb(var(--c-brand-50) / <alpha-value>)",
          100: "rgb(var(--c-brand-100) / <alpha-value>)",
          200: "rgb(var(--c-brand-200) / <alpha-value>)",
          300: "rgb(var(--c-brand-300) / <alpha-value>)",
          400: "rgb(var(--c-brand-400) / <alpha-value>)",
          500: "rgb(var(--c-brand-500) / <alpha-value>)",
          600: "rgb(var(--c-brand-600) / <alpha-value>)",
          700: "rgb(var(--c-brand-700) / <alpha-value>)",
          800: "rgb(var(--c-brand-800) / <alpha-value>)",
          900: "rgb(var(--c-brand-900) / <alpha-value>)",
        },
        // Fixed company navy for always-dark marketing surfaces (does not flip in dark mode).
        navy: {
          950: "#060D1F",
          900: "#0A1633",
          800: "#0F2149",
          700: "#122951",
          600: "#1B3A6B",
          300: "#AEC1E4",
        },
        // Company gold.
        amber: {
          50: "#FFF8E6",
          100: "#FFF0C2",
          200: "#FFE49A",
          300: "#FFDE8A",
          400: "#FFC94A",
          500: "#F5B60D",
          600: "#A67C00",
          700: "#8A6600",
          800: "#7A5600",
        },
        teal: {
          400: "#2DD4BF",
          500: "#0D9488",
          600: "#0F766E",
        },
        rose: {
          500: "#E11D48",
          600: "#BE123C",
        },
      },
      fontFamily: {
        display: ['"Sora"', "system-ui", "sans-serif"],
        sans: ['"Inter Tight"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      borderRadius: {
        sm: "8px",
        md: "12px",
        lg: "16px",
        xl: "24px",
      },
      boxShadow: {
        card: "0 1px 2px rgba(10,22,51,0.05), 0 14px 36px -14px rgba(10,22,51,0.20)",
        lift: "0 24px 50px -18px rgba(10,22,51,0.35)",
        gold: "0 10px 30px -8px rgba(245,182,13,0.65)",
        navy: "0 12px 30px -10px rgba(10,22,51,0.55)",
      },
      keyframes: {
        "xp-fill": { from: { width: "0%" }, to: { width: "var(--xp)" } },
        "pop-in": {
          "0%": { transform: "scale(0.8)", opacity: "0" },
          "100%": { transform: "scale(1)", opacity: "1" },
        },
        float: {
          "0%,100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-6px)" },
        },
      },
      animation: {
        "xp-fill": "xp-fill 700ms ease-out forwards",
        "pop-in": "pop-in 220ms ease-out both",
        float: "float 4s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

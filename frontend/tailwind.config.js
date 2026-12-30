/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Space Grotesk"', "Inter", "system-ui", "sans-serif"],
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        card: "0 1px 1px rgba(0,0,0,0.45), 0 12px 32px -12px rgba(0,0,0,0.75), inset 0 1px 0 rgba(255,255,255,0.06)",
        "card-hover":
          "0 2px 4px rgba(0,0,0,0.55), 0 18px 40px -12px rgba(0,0,0,0.85), inset 0 1px 0 rgba(255,255,255,0.10)",
        pill: "0 1px 2px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,255,255,0.09)",
        nav: "0 1px 0 rgba(255,255,255,0.06), 0 10px 30px -10px rgba(0,0,0,0.85)",
        "glow-teal":
          "0 0 24px -6px rgba(45,212,191,0.45), inset 0 1px 0 rgba(255,255,255,0.35)",
      },
      keyframes: {
        "fade-in-up": {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "fade-in-up": "fade-in-up 220ms cubic-bezier(0.16, 1, 0.3, 1) both",
      },
    },
  },
  plugins: [],
};

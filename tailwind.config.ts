import type { Config } from 'tailwindcss';
const config: Config = { content: ['./src/**/*.{js,ts,jsx,tsx,mdx}'], theme: { extend: { colors: { ink: '#17211d', muted: '#78827d', line: '#e7ebe8', canvas: '#f7f9f7', brand: '#197a59', mint: '#e8f4ed' }, boxShadow: { soft: '0 8px 30px rgba(23,33,29,.06)' } } }, plugins: [] };
export default config;
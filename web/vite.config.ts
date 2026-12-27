import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  base: './', // works at the root of the Flask server and in a folder on GitHub Pages
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
});

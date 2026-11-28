import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/events': { target: 'http://127.0.0.1:8765', changeOrigin: true },
      '/answer': { target: 'http://127.0.0.1:8765', changeOrigin: true },
      '/connect': { target: 'http://127.0.0.1:8765', changeOrigin: true },
    },
  },
});

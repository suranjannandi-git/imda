import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const backendPort = process.env.BACKEND_PORT ?? env.BACKEND_PORT ?? '9000';
  const target = `http://localhost:${backendPort}`;
  return {
    plugins: [react()],
    server: {
      proxy: {
        '/api': target,
      },
    },
    preview: {
      proxy: {
        '/api': target,
      },
    },
  };
});

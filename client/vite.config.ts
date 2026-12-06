import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// No host/port is hardcoded here: Vite defaults to localhost:5173 for `npm run dev`.
// Production builds are served by FastAPI from client/dist.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
});

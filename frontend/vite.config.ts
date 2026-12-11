
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Allow the dev server to serve the shared ../avatar folder.
    fs: { allow: ['..'] },
  },
})

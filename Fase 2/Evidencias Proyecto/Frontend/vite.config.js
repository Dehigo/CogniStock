import react from '@vitejs/plugin-react'
import fs from 'node:fs'
import { defineConfig } from 'vite'

// Modo celular (npm run dev:celular, puerto 5443): HTTPS con un certificado propio, porque el navegador del
// celular solo permite usar la cámara en páginas seguras. El certificado se crea con npm run cert.
function httpsCelular(mode) {
  if (mode !== 'celular') return undefined;
  return { key: fs.readFileSync('.cert/dev.key'), cert: fs.readFileSync('.cert/dev.crt') };
}

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  server: {
    allowedHosts: true,
    https: httpsCelular(mode),
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false,
      }
    }
  }
}));

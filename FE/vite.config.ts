import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  // Địa chỉ BE mới (thư mục BE). Đổi bằng biến VITE_BACKEND_URL trong FE/.env.local
  const backend = loadEnv(mode, process.cwd(), '').VITE_BACKEND_URL || 'http://localhost:8001'

  return {
    devtools: {
      // Remove this `apply` property to enable devtools for build as well
      apply: 'serve',
    },
    plugins: [react()],
    server: {
      proxy: {
        '/api': backend,
        '/search': backend,
        '/ocr-search': backend,
        '/keyframes': backend,
        '/video': backend,
      },
    },
  }
})

import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
    plugins: [react()],
    base: './',
    build: { outDir: '../src/punchdrop/web', emptyOutDir: true },
    server: { port: 5173, strictPort: true },
})

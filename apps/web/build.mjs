import { build } from 'esbuild'
import { copyFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

process.chdir(fileURLToPath(new URL('.', import.meta.url)))
await build({
  entryPoints: ['src/index.tsx'],
  bundle: true,
  minify: true,
  target: ['es2022'],
  outdir: 'dist/assets',
  jsx: 'automatic',
  loader: { '.woff2': 'file' },
  define: { 'process.env.NODE_ENV': '"production"' },
})
await copyFile('index.html', 'dist/index.html')
await copyFile('node_modules/@fontsource-variable/geist/LICENSE', 'dist/assets/Geist-OFL.txt')
await copyFile('node_modules/@fontsource-variable/jetbrains-mono/LICENSE', 'dist/assets/JetBrains-Mono-OFL.txt')
await copyFile('favicon.ico', 'dist/assets/favicon.ico')

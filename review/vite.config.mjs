// Isolated build of the actual public components, without app services.
// Never use this entrypoint for deployment.
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
const require = createRequire(new URL('../../../client/package.json', import.meta.url));
const root = fileURLToPath(new URL('.', import.meta.url));
export default {
  root,
  base: './',
  publicDir: false,
  resolve: { alias: Object.fromEntries([
    'react', 'react-dom', 'react-router-dom', 'react-i18next', 'i18next', 'lucide-react',
  ].map(name => [name, fileURLToPath(new URL(`../../../client/node_modules/${name}`, import.meta.url))])) },
  plugins: [require('@vitejs/plugin-react').default()],
  build: { outDir: '/tmp/capsize-uwuchat-review' },
};

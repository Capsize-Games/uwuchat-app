import config from '../../../client/eslint.config.js';
import { fileURLToPath } from 'node:url';

// Use the existing rules on project files outside the framework client root.
export default config.map(entry => ({
  ...entry,
  basePath: fileURLToPath(new URL('../client', import.meta.url)),
}));

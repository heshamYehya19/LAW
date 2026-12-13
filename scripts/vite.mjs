// Runs Vite with NODE_PATH pointing at this project's node_modules.
// Node never searches a folder that is itself named `node_modules` (this project may live in one), so Vite's
// CommonJS lookups (e.g. the rolldown native binding) fail without it. Harmless anywhere else.
import { spawn } from 'node:child_process';
import { delimiter, dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = dirname(dirname(fileURLToPath(import.meta.url)));
export const viteBin = join(root, 'node_modules', 'vite', 'bin', 'vite.js');

export function nodeEnv(env = process.env) {
  const deps = join(root, 'node_modules');
  return { ...env, NODE_PATH: env.NODE_PATH ? `${deps}${delimiter}${env.NODE_PATH}` : deps };
}

const invokedDirectly = process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
if (invokedDirectly) {
  const child = spawn(process.execPath, [viteBin, ...process.argv.slice(2)], { cwd: root, stdio: 'inherit', env: nodeEnv() });
  child.on('exit', (code, signal) => { process.exitCode = signal ? 1 : code ?? 1; });
}

// Starts the legislation API (Python) and the Vite dev server together. Ctrl+C stops both.
// If either process exits (crash, missing database, port in use), the other is stopped too and the
// exit code is non-zero. Paths are resolved from this file, not from the terminal's working directory.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { pythonInvocation } from './python.mjs';
import { nodeEnv } from './vite.mjs';

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const viteBin = join(root, 'node_modules', 'vite', 'bin', 'vite.js');
if (!existsSync(viteBin)) {
  console.error('[dev:all] Vite is not installed. Run `npm ci` in the project folder first.');
  process.exit(1);
}

const python = pythonInvocation(['-m', 'pipeline.api', '--port', '8787']);
const children = [
  { name: 'api', proc: spawn(python.command, python.args, { cwd: root, stdio: 'inherit' }) },
  // Run Vite's own entry with this Node binary: no shell, so the PID we hold is the real server.
  { name: 'vite', proc: spawn(process.execPath, [viteBin], { cwd: root, stdio: 'inherit', env: nodeEnv() }) },
];

let stopping = false;
function killTree(proc) {
  if (proc.exitCode !== null || proc.signalCode !== null || !proc.pid) return;
  if (process.platform === 'win32') {
    // The `py` launcher starts python.exe as a child; kill the whole tree.
    spawnSync('taskkill', ['/pid', String(proc.pid), '/T', '/F'], { stdio: 'ignore' });
  } else {
    proc.kill('SIGTERM');
  }
}
function stop(code) {
  if (stopping) return;
  stopping = true;
  for (const { proc } of children) killTree(proc);
  process.exit(code);
}

process.on('SIGINT', () => stop(0));
process.on('SIGTERM', () => stop(0));
process.on('SIGHUP', () => stop(0));

for (const { name, proc } of children) {
  proc.on('error', (error) => {
    if (name === 'api' && error.code === 'ENOENT') {
      console.error('[dev:all] Python 3 was not found. Install Python 3.10+ or set PYTHON to its executable path.');
    } else {
      console.error(`[dev:all] Could not start ${name}: ${error.message}`);
    }
    stop(1);
  });
  proc.on('exit', (code, signal) => {
    if (stopping) return;
    if (name === 'api' && process.platform === 'win32' && !process.env.PYTHON && code === 112) {
      console.error('[dev:all] Python 3 is not installed. Install Python 3.10+ or set PYTHON to its executable path.');
    } else if (name === 'api' && code === 2) {
      console.error('[dev:all] The API stopped because the legislation database is missing (see the message above).');
    } else {
      console.error(`[dev:all] ${name} exited (${signal ?? `code ${code}`}); stopping the other process.`);
    }
    stop(code || 1);
  });
}

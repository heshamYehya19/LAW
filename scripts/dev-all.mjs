// Starts the legislation API (Python) and the Vite dev server together. Ctrl+C stops both.
import { spawn } from 'node:child_process';
import { pythonInvocation } from './python.mjs';

const python = pythonInvocation(['-m', 'pipeline.api', '--port', '8787']);
const procs = [
  spawn(python.command, python.args, { stdio: 'inherit' }),
  spawn('npx', ['vite'], { stdio: 'inherit', shell: true }),
];
const stop = () => { for (const p of procs) p.kill(); process.exit(); };
process.on('SIGINT', stop);
process.on('SIGTERM', stop);
for (const p of procs) p.on('error', (error) => {
  if (error.code === 'ENOENT') console.error('Python 3 was not found. Install Python 3.10+ or set PYTHON to its executable path.');
  else console.error(`Could not start a development process: ${error.message}`);
  stop();
});
for (const p of procs) p.on('exit', (code) => {
  if (code) {
    if (process.platform === 'win32' && !process.env.PYTHON && code === 112) {
      console.error('Python 3 is not installed. Install Python 3.10+ or set PYTHON to its executable path.');
    } else {
      console.error(`process exited with ${code}`);
    }
    stop();
  }
});

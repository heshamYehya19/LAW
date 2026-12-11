// Runs a Python module consistently on Windows and Unix-like systems.
// Set PYTHON to an absolute interpreter path when a virtual environment is used.
import { spawn } from 'node:child_process';
import { dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = dirname(dirname(fileURLToPath(import.meta.url)));

export function pythonInvocation(args) {
  const configured = process.env.PYTHON;
  if (configured) return { command: configured, args };
  return process.platform === 'win32'
    ? { command: 'py', args: ['-3', ...args] }
    : { command: 'python3', args };
}

export function runPython(args, options = {}) {
  const invocation = pythonInvocation(args);
  // `-m pipeline...` needs the project root as working directory.
  const child = spawn(invocation.command, invocation.args, { cwd: root, stdio: 'inherit', ...options });
  child.once('error', (error) => {
    if (error.code === 'ENOENT') {
      console.error('Python 3 was not found. Install Python 3.10+ or set PYTHON to its executable path.');
    } else {
      console.error(`Could not start Python: ${error.message}`);
    }
  });
  return child;
}

const invokedDirectly = process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
if (invokedDirectly) {
  const child = runPython(process.argv.slice(2));
  child.on('exit', (code, signal) => {
    if (process.platform === 'win32' && !process.env.PYTHON && code === 112) {
      console.error('Python 3 is not installed. Install Python 3.10+ (and enable the Python launcher), or set PYTHON to its executable path.');
    }
    if (signal) process.exitCode = 1;
    else process.exitCode = code ?? 1;
  });
}

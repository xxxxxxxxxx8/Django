import { loadPyodide } from 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs';

async function start() {
  const [python, archive] = await Promise.all([
    loadPyodide(),
    fetch('app.zip').then(reply => reply.arrayBuffer()),
  ]);
  python.unpackArchive(archive, 'zip', { extractDir: '/app' });
  python.runPython('import sys; sys.path.insert(0, "/app")');
  return python.pyimport('browser').answer;
}

const lastLine = error => String(error).trim().split('\n').at(-1);
const app = start();
app.then(() => postMessage({ started: true }), error => postMessage({ failed: lastLine(error) }));

onmessage = async ({ data: { id, method, path, body } }) => {
  const answer = await app;
  try {
    postMessage({ id, reply: JSON.parse(answer(method, path, body)) });
  } catch (error) {
    postMessage({ id, error: lastLine(error) });
  }
};

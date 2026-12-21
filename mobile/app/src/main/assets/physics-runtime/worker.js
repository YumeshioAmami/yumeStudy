importScripts('pyodide.js');

const runtime = (async () => {
  const py = await loadPyodide({ indexURL: new URL('.', self.location.href).href });
  await py.loadPackage('pydantic');
  const [sources, bridge] = await Promise.all([
    fetch('sources.json').then(response => response.json()),
    fetch('bridge.py').then(response => response.text()),
  ]);
  py.FS.mkdir('/backend');
  for (const [name, source] of Object.entries(sources)) py.FS.writeFile('/backend/' + name, source);
  await py.runPythonAsync(bridge);
  return py;
})();

self.onmessage = async ({ data: { id, name, args } }) => {
  try {
    const py = await runtime;
    if (name.startsWith('math_')) await py.loadPackage('sympy');
    const run = py.globals.get('run_tool');
    try {
      self.postMessage({ id, result: run(name, args) });
    } finally {
      run.destroy();
    }
  } catch (error) {
    self.postMessage({ id, error: String(error.message || error).trim().split('\n').at(-1) });
  }
};

importScripts('pyodide.js');

self.onmessage = async ({ data: { args } }) => {
  try {
    const root = new URL('.', self.location.href);
    const py = await loadPyodide({ indexURL: root.href, jsglobals: Object.create(null) });
    await py.loadPackage([
      'lxml', 'pillow', 'typing-extensions',
      new URL('chardet-5.2.0-py3-none-any.whl', root).href,
      new URL('python_docx-1.1.2-py3-none-any.whl', root).href,
      new URL('xlsxwriter-3.2.9-py3-none-any.whl', root).href,
      new URL('python_pptx-1.0.2-py3-none-any.whl', root).href,
      new URL('pypdf-6.12.0-py3-none-any.whl', root).href,
      new URL('reportlab-4.2.5-py3-none-any.whl', root).href,
    ]);
    const { code, inputs } = JSON.parse(args);
    py.FS.mkdir('/study');
    py.FS.chdir('/study');
    py.FS.mkdir('input');
    py.FS.mkdir('output');
    const manifest = inputs.map(({ id, name, path, data }) => {
      py.FS.writeFile(path, Uint8Array.from(atob(data), char => char.charCodeAt(0)));
      return { id, name, path };
    });
    py.FS.writeFile('inputs.json', JSON.stringify(manifest));
    const runner = await fetch('sandbox.py').then(response => response.text());
    py.runPython(runner);
    const run = py.globals.get('run_script');
    const result = run(code);
    run.destroy();
    self.postMessage({ result });
  } catch (error) {
    self.postMessage({ error: String(error.message || error).trim().split('\n').at(-1) });
  }
};

import { createHash } from 'node:crypto';
import { copyFile, mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { loadPyodide } from 'pyodide';

const output = resolve(process.argv[2]);
const wheelCache = resolve(process.argv[3]);
const dist = resolve('node_modules/pyodide');
const lock = JSON.parse(await readFile(join(dist, 'pyodide-lock.json'), 'utf8'));
const staticAssets = 'mobile/app/src/main/assets/physics-runtime';
const digest = content => createHash('sha256').update(content).digest('hex');

await Promise.all([mkdir(output, { recursive: true }), mkdir(wheelCache, { recursive: true })]);
const wheels = ['annotated-types', 'pydantic', 'pydantic-core', 'typing-extensions', 'lxml', 'pillow',
  'sympy', 'mpmath'].map(name => lock.packages[name]);
wheels.push({
  file_name: 'chardet-5.2.0-py3-none-any.whl',
  url: 'https://files.pythonhosted.org/packages/38/6f/f5fbc992a329ee4e0f288c1fe0e2ad9485ed064cac731ed2fe47dcc38cbf/chardet-5.2.0-py3-none-any.whl',
  sha256: 'e1cf59446890a00105fe7b7912492ea04b6e6f06d4b742b2c788469e34c82970',
}, {
  file_name: 'python_docx-1.1.2-py3-none-any.whl',
  url: 'https://files.pythonhosted.org/packages/3e/3d/330d9efbdb816d3f60bf2ad92f05e1708e4a1b9abe80461ac3444c83f749/python_docx-1.1.2-py3-none-any.whl',
  sha256: '08c20d6058916fb19853fcf080f7f42b6270d89eac9fa5f8c15f691c0017fabe',
}, {
  file_name: 'reportlab-4.2.5-py3-none-any.whl',
  url: 'https://files.pythonhosted.org/packages/73/12/6444906db1bc65d3a8118afb089d53c7eeca0726164f51eb3599de1d0665/reportlab-4.2.5-py3-none-any.whl',
  sha256: 'eb2745525a982d9880babb991619e97ac3f661fae30571b7d50387026ca765ee',
});
await Promise.all(wheels.map(async ({ file_name: file, sha256, url }) => {
  const cached = join(wheelCache, file);
  let bytes = await readFile(cached).catch(error => {
    if (error.code !== 'ENOENT') throw error;
    return null;
  });
  if (!bytes || digest(bytes) !== sha256) {
    const response = await fetch(url ?? `https://cdn.jsdelivr.net/pyodide/v${lock.info.version}/full/${file}`,
      { signal: AbortSignal.timeout(45_000) });
    if (!response.ok) throw new Error(`Pyodide dependency ${file}: HTTP ${response.status}`);
    bytes = Buffer.from(await response.arrayBuffer());
    if (digest(bytes) !== sha256) throw new Error(`Unexpected SHA-256 for ${file}`);
    await writeFile(cached, bytes);
  }
  await writeFile(join(output, file), bytes);
}));

await Promise.all(['pyodide.js', 'pyodide.asm.js', 'pyodide.asm.wasm', 'pyodide-lock.json', 'python_stdlib.zip']
  .map(file => copyFile(join(dist, file), join(output, file))));

const modules = (await readdir('backend')).filter(name =>
  /^(?:contracts|physics_\w+|pack_\w+|study_drawing|study_(?:math|408)_\w+)\.py$/.test(name));
const sources = Object.fromEntries(await Promise.all(modules.map(async name => [name, await readFile(join('backend', name), 'utf8')])));
await writeFile(join(output, 'sources.json'), JSON.stringify(sources));

const python = await loadPyodide({ indexURL: dist + '/', packageCacheDir: wheelCache });
await python.loadPackage('pydantic');
python.FS.mkdir('/backend');
for (const [name, source] of Object.entries(sources)) python.FS.writeFile('/backend/' + name, source);
try {
  python.runPython(await readFile(join(staticAssets, 'bridge.py'), 'utf8'));
  await writeFile(join(output, 'catalog.json'), python.runPython('catalog()'));
  await writeFile(join(output, 'drawing-tool.json'), python.runPython('json.dumps(study_drawing.definition(), ensure_ascii=False)'));
} catch (error) {
  throw new Error(String(error.message || error));
}

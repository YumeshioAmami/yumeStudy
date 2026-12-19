import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { mkdtemp, readFile, readdir, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import net from 'node:net';

const root = resolve(import.meta.dirname, '..');
const temporary = await mkdtemp(join(tmpdir(), 'yumestudy-startup-'));
const data = join(temporary, 'data');
const profile = join(temporary, 'chromium');
const server = net.createServer();
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const port = server.address().port;
await new Promise(resolve => server.close(resolve));
const flags = ['--remote-debugging-port=' + port, '--user-data-dir=' + profile];
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const started = performance.now();
const executable = join(root, 'build/release/win-unpacked/yumeStudy.exe');
const launch = () => spawn('cmd.exe', ['/d', '/c', 'start.cmd', ...flags], {
  cwd: root, env: { ...process.env, YUMESTUDY_DATA: data }, windowsHide: true, stdio: 'ignore',
});
let socket;
let initialProcess;
try {
  launch();
  let page;
  for (let attempt = 0; attempt < 160; attempt++) {
    try {
      const pages = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
      page = pages.find(item => item.type === 'page');
      if (page) break;
    } catch {}
    await delay(100);
  }
  assert.ok(page, 'a window opens on first launch');
  console.log('Window available after ' + Math.round(performance.now() - started) + ' ms');
  socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true });
    socket.addEventListener('error', reject, { once: true });
  });
  let sequence = 0;
  const pending = new Map();
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.id) pending.get(message.id)?.(message);
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++sequence;
    pending.set(id, message => {
      pending.delete(id);
      if (message.error) reject(Error(message.error.message));
      else resolve(message.result);
    });
    socket.send(JSON.stringify({ id, method, params }));
  });
  const state = async () => {
    const result = await send('Runtime.evaluate', {
      expression: '({ready:!!document.querySelector(".shell"),text:document.body.innerText,origin:location.origin})',
      returnByValue: true,
    });
    return result.result?.value;
  };
  let current;
  for (let attempt = 0; attempt < 200; attempt++) {
    current = await state();
    if (current?.ready) break;
    await delay(100);
  }
  assert.ok(current?.ready, current?.text);
  console.log('Workbench ready after ' + Math.round(performance.now() - started) + ' ms');
  const entries = await readdir(data);
  assert.ok(!entries.some(name => name.startsWith('sandbox-python')), 'startup defers the sandbox runtime copy');
  const processIds = () => execFileSync('powershell.exe', ['-NoProfile', '-Command',
    "Get-CimInstance Win32_Process -Filter \"Name='yumeStudy.exe'\" | Where-Object { $_.CommandLine -like '*--remote-debugging-port=" + port + "*' -and $_.CommandLine -notlike '*--type=*' } | Select-Object -ExpandProperty ProcessId"],
    { encoding: 'utf8', windowsHide: true }).trim().split(/\s+/);
  initialProcess = processIds();
  assert.equal(initialProcess.length, 1);
  launch();
  await delay(1500);
  assert.deepEqual(processIds(), initialProcess);
  assert.equal((await fetch('http://127.0.0.1:' + port + '/json/list').then(r => r.json()))
    .filter(item => item.type === 'page').length, 1);
  assert.ok((await state()).ready);
  assert.ok((await readFile(join(data, 'startup.log'), 'utf8')).includes('Workbench ready'));
  const screenshot = await send('Page.captureScreenshot', { format: 'png' });
  await writeFile(join(root, 'build/startup-verified.png'), Buffer.from(screenshot.data, 'base64'));
  console.log('PASS: normal launcher, cold startup, duplicate launch, backend lifetime, deferred sandbox');
} finally {
  socket?.close();
  // Only stop the application using this test's unique Chromium profile.
  const command = 'Get-CimInstance Win32_Process -Filter "Name=\'yumeStudy.exe\'" | ' +
    'Where-Object { $_.ExecutablePath -eq \'' + executable.replaceAll("'", "''") + '\' -and ' +
    '$_.CommandLine -like \'*' + profile.replaceAll("'", "''") + '*\' -and $_.CommandLine -notlike \'*--type=*\' } | ' +
    'ForEach-Object { taskkill.exe /PID $_.ProcessId /T /F | Out-Null }';
  execFileSync('powershell.exe', ['-NoProfile', '-Command', command], { windowsHide: true, stdio: 'ignore' });
}

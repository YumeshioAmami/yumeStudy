const { app, BrowserWindow, shell } = require('electron');
const { spawn } = require('node:child_process');
const { join } = require('node:path');
const { cpSync, mkdirSync, readFileSync, renameSync, writeFileSync, existsSync } = require('node:fs');
const { randomUUID } = require('node:crypto');
const net = require('node:net');

let backend;
let core;

async function localPort() {
  const server = net.createServer();
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  const { port } = server.address();
  await new Promise(resolve => server.close(resolve));
  return port;
}

async function openWindow() {
  const port = await localPort();
  const root = app.getAppPath();
  const resources = app.isPackaged ? process.resourcesPath : join(root, 'resources');
  const data = process.env.YUMESTUDY_DATA || join(app.getPath('userData'), 'study');
  mkdirSync(data, { recursive: true });
  const identity = join(data, 'device_id');
  if (!existsSync(identity)) writeFileSync(identity, randomUUID(), { flag: 'wx' });
  const device = readFileSync(identity, 'utf8').trim();
  const jar = join(resources, 'yumeCoreHost.jar');
  let coreUrl = process.env.YUMESTUDY_CORE_URL;
  if (!coreUrl && existsSync(jar)) {
    const corePort = await localPort();
    const bundledJava = join(resources, 'java', 'bin', 'java.exe');
    core = spawn(process.env.YUMESTUDY_JAVA || (existsSync(bundledJava) ? bundledJava : 'java'), [
      '-jar', jar, '--port', String(corePort), '--product-id', 'yumeStudy', '--device-id', device,
      '--db', join(data, 'core.db'), '--modules', join(app.isPackaged ? resources : root, 'modules'),
    ], { windowsHide: true, stdio: 'inherit' });
    core.on('error', error => console.error(error));
    coreUrl = 'http://127.0.0.1:' + corePort;
  }
  const python = process.env.YUMESTUDY_PYTHON || join(root, '.venv', 'Scripts', 'python.exe');
  const launch = app.isPackaged ? join(resources, 'backend', 'yumestudy-backend.exe') : python;
  const runner = app.isPackaged ? [] : ['-m', 'uvicorn', 'backend.main:app'];
  const sandbox = app.isPackaged ? join(data, 'sandbox-python-' + app.getVersion()) : join(root, 'build', 'sandbox-python');
  if (app.isPackaged && !existsSync(sandbox)) {
    const staging = sandbox + '.staging';
    cpSync(join(resources, 'sandbox-python'), staging, { recursive: true });
    renameSync(staging, sandbox);
  }
  backend = spawn(launch, [...runner, '--host', '127.0.0.1', '--port', String(port)], {
    cwd: app.isPackaged ? resources : root,
    env: { ...process.env, YUMESTUDY_DATA: data, YUMESTUDY_DEVICE_ID: device,
      YUMESTUDY_CORE_URL: coreUrl || '',
      YUMESTUDY_WEB: join(app.isPackaged ? resources : root, 'dist'),
      YUMESTUDY_SANDBOX_PYTHON: join(sandbox, 'python.exe') },
    windowsHide: true,
    stdio: 'inherit',
  });
  let startupError;
  backend.on('error', error => { startupError = error; });
  const url = 'http://127.0.0.1:' + port;
  for (let attempt = 0; attempt < 100; attempt++) {
    if (startupError) throw startupError;
    if (backend.exitCode !== null) throw new Error('后端已退出');
    const response = await fetch(url + '/api/v1/partners').catch(() => null);
    if (response?.ok) {
      const window = new BrowserWindow({
        width: 1120, height: 780, minWidth: 560, minHeight: 480,
        title: 'yumeStudy',
        webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false },
      });
      window.removeMenu();
      window.webContents.on('will-navigate', event => event.preventDefault());
      window.webContents.setWindowOpenHandler(({ url: destination }) => {
        if (destination.startsWith('https://') || destination.startsWith('http://')) void shell.openExternal(destination);
        return { action: 'deny' };
      });
      window.webContents.session.on('will-download', (_event, item) => {
        item.setSaveDialogOptions({ defaultPath: item.getFilename() });
      });
      await window.loadURL(url);
      return;
    }
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error('后端启动超时');
}

app.whenReady().then(openWindow).catch(error => {
  console.error(error);
  backend?.kill();
  core?.kill();
  app.exit(1);
});
app.on('window-all-closed', () => app.quit());
app.on('before-quit', () => {
  backend?.kill();
  core?.kill();
});

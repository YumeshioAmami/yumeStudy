const { app, BrowserWindow, ipcMain, shell, session } = require('electron');
const { spawn } = require('node:child_process');
const { join } = require('node:path');
const { mkdirSync, readFileSync, writeFileSync, existsSync, openSync, closeSync, appendFileSync } = require('node:fs');
const { randomUUID } = require('node:crypto');
const net = require('node:net');

let backend;
let core;
let window;
let workbenchUrl;
let logPath;
let quitting = false;

function statusPage(message, detail = '') {
  const escape = value => String(value).replace(/[&<>"]/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
  })[character]);
  const html = '<!doctype html><meta charset="utf-8"><title>yumeStudy</title>' +
    '<style>body{margin:0;background:#faf8f3;color:#272b2f;font:14px/1.7 "Microsoft YaHei UI",sans-serif;' +
    'min-height:100vh;display:grid;place-content:center}main{max-width:620px;padding:32px}' +
    'h1{font-size:22px}p{color:#626761;white-space:pre-wrap;overflow-wrap:anywhere}</style>' +
    '<main><h1>' + escape(message) + '</h1><p>' + escape(detail) + '</p></main>';
  return 'data:text/html;charset=utf-8,' + encodeURIComponent(html);
}

async function showError(error) {
  if (quitting || !window || window.isDestroyed()) return;
  const message = error instanceof Error ? error.message : String(error);
  if (logPath) appendFileSync(logPath, '\n' + message + '\n');
  backend?.kill();
  core?.kill();
  await window.loadURL(statusPage('yumeStudy 启动失败', message + '\n可关闭窗口后重新打开。\n日志位置 ' + logPath));
}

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
  const workbench = session.fromPartition('workbench', { cache: false });
  await workbench.setProxy({ mode: 'direct' });
  window = new BrowserWindow({
    width: 1120, height: 780, minWidth: 560, minHeight: 480,
    title: 'yumeStudy', backgroundColor: '#faf8f3',
    webPreferences: {
      session: workbench, contextIsolation: true, sandbox: true, nodeIntegration: false,
      preload: join(__dirname, 'preload.cjs'),
    },
  });
  window.removeMenu();
  window.webContents.on('will-navigate', event => event.preventDefault());
  window.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith('https://') || url.startsWith('http://')) void shell.openExternal(url);
    return { action: 'deny' };
  });
  workbench.on('will-download', (_event, item) => {
    item.setSaveDialogOptions({ defaultPath: item.getFilename() });
  });
  window.webContents.on('render-process-gone', (_event, details) => {
    void showError(new Error('界面进程已退出，' + details.reason));
  });
  await window.loadURL(statusPage('正在启动 yumeStudy', '正在准备学习工作台…'));

  const port = await localPort();
  const root = app.getAppPath();
  const resources = app.isPackaged ? process.resourcesPath : join(root, 'resources');
  const data = process.env.YUMESTUDY_DATA || join(app.getPath('userData'), 'study');
  mkdirSync(data, { recursive: true });
  logPath = join(data, 'startup.log');
  writeFileSync(logPath, new Date().toISOString() + ' yumeStudy ' + app.getVersion() + '\n');
  window.webContents.on('console-message', (_event, details) => {
    if (details.level === 'error') appendFileSync(logPath, details.message + '\n');
  });
  const identity = join(data, 'device_id');
  if (!existsSync(identity)) writeFileSync(identity, randomUUID(), { flag: 'wx' });
  const device = readFileSync(identity, 'utf8').trim();
  const jar = join(resources, 'yumeCoreHost.jar');
  let coreUrl = process.env.YUMESTUDY_CORE_URL;
  const output = openSync(logPath, 'a');
  let startupError;
  try {
    if (!coreUrl && existsSync(jar)) {
      const corePort = await localPort();
      const bundledJava = join(resources, 'java', 'bin', 'java.exe');
      core = spawn(process.env.YUMESTUDY_JAVA || (existsSync(bundledJava) ? bundledJava : 'java'), [
        '-jar', jar, '--port', String(corePort), '--product-id', 'yumeStudy', '--device-id', device,
        '--db', join(data, 'core.db'), '--modules', join(app.isPackaged ? resources : root, 'modules'),
        '--assets', join(data, 'files'),
      ], { windowsHide: true, stdio: ['ignore', output, output] });
      core.on('error', error => appendFileSync(logPath, error.message + '\n'));
      coreUrl = 'http://127.0.0.1:' + corePort;
    }
    const python = process.env.YUMESTUDY_PYTHON || join(root, '.venv', 'Scripts', 'python.exe');
    const launch = app.isPackaged ? join(resources, 'backend', 'yumestudy-backend.exe') : python;
    const runner = app.isPackaged ? [] : ['-m', 'uvicorn', 'backend.main:app'];
    const sandbox = app.isPackaged ? join(data, 'sandbox-python-' + app.getVersion()) : join(root, 'build', 'sandbox-python');
    backend = spawn(launch, [...runner, '--host', '127.0.0.1', '--port', String(port)], {
      cwd: app.isPackaged ? resources : root,
      env: { ...process.env, YUMESTUDY_DATA: data, YUMESTUDY_DEVICE_ID: device,
        YUMESTUDY_CORE_URL: coreUrl || '',
        YUMESTUDY_WEB: join(app.isPackaged ? resources : root, 'dist'),
        YUMESTUDY_SANDBOX_SOURCE: app.isPackaged ? join(resources, 'sandbox-python') : '',
        YUMESTUDY_SANDBOX_PYTHON: join(sandbox, 'python.exe') },
      windowsHide: true,
      stdio: ['ignore', output, output],
    });
    backend.on('error', error => { startupError = error; });
  } finally {
    closeSync(output);
  }
  workbenchUrl = 'http://127.0.0.1:' + port;
  for (let attempt = 0; attempt < 100; attempt++) {
    if (quitting) return;
    if (startupError) throw startupError;
    if (backend.exitCode !== null) throw new Error('本机服务已退出，请查看启动日志。');
    const response = await fetch(workbenchUrl + '/api/v1/partners', { signal: AbortSignal.timeout(1000) }).catch(() => null);
    if (response?.ok) {
      await window.loadURL(workbenchUrl);
      const mounted = await window.webContents.executeJavaScript(
        'new Promise(resolve => { const check = () => !!document.querySelector(".shell");' +
        'if (check()) return resolve(true); const timer = setInterval(() => {' +
        'if (check()) { clearInterval(timer); resolve(true); } }, 100);' +
        'setTimeout(() => { clearInterval(timer); resolve(check()); }, 10000); })');
      if (!mounted) throw new Error('学习工作台加载失败，请查看启动日志。');
      appendFileSync(logPath, 'Workbench ready\n');
      return;
    }
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error('本机服务启动超时，请查看启动日志。');
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  ipcMain.on('study-window:preview', (event, file) => {
    if (!workbenchUrl || event.sender !== window?.webContents ||
        event.senderFrame !== event.sender.mainFrame ||
        !event.senderFrame.url.startsWith(workbenchUrl + '/') ||
        typeof file?.id !== 'string' || !/^[a-zA-Z0-9_-]{1,128}$/.test(file.id)) return;
    const preview = new BrowserWindow({
      width: 1050, height: 800, minWidth: 480, minHeight: 400,
      title: '文件预览 - yumeStudy', backgroundColor: '#f5f4ef',
      webPreferences: { session: session.fromPartition('workbench'), contextIsolation: true,
        sandbox: true, nodeIntegration: false },
    });
    preview.removeMenu();
    preview.webContents.on('will-navigate', e => e.preventDefault());
    preview.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    const url = new URL('/preview.html', workbenchUrl);
    url.searchParams.set('id', file.id);
    url.searchParams.set('name', String(file.name || '文件'));
    url.searchParams.set('mime', String(file.mime || ''));
    void preview.loadURL(url.toString());
  });
  ipcMain.on('study-window:set-zoom', (event, percent) => {
    if (!workbenchUrl || event.sender !== window?.webContents ||
        event.senderFrame !== event.sender.mainFrame ||
        !event.senderFrame.url.startsWith(workbenchUrl + '/')) return;
    if (Number.isInteger(percent) && percent >= 70 && percent <= 150 && percent % 10 === 0) {
      event.sender.setZoomFactor(percent / 100);
    }
  });
  app.on('second-instance', () => {
    if (window && !window.isDestroyed()) {
      if (window.isMinimized()) window.restore();
      window.show();
      window.focus();
    }
  });
  app.whenReady().then(openWindow).catch(showError);
  app.on('window-all-closed', () => app.quit());
  app.on('before-quit', () => {
    quitting = true;
    backend?.kill();
    core?.kill();
  });
}

let physicsWorker;
window.runTool = (id, name, args) => {
  const sandbox = name === 'run_code';
  const worker = sandbox ? new Worker('sandbox-worker.js') : (physicsWorker ??= new Worker('worker.js'));
  function finish(result, error) {
    if (sandbox) worker.terminate();
    StudyPhysics.receive(id, result ?? '', error ?? '');
  }
  worker.onmessage = ({ data: { result, error } }) => finish(result, error);
  worker.onerror = event => {
    worker.terminate();
    if (!sandbox) physicsWorker = undefined;
    finish('', event.message || '计算进程异常。');
  };
  worker.postMessage({ id, name, args });
};

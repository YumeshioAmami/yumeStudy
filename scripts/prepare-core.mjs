import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const expected = '19562e030e692191f37282687b4a96bc045082f11a88aa7b424a4395766eaffa';
const directory = join(import.meta.dirname, '..', 'resources');
const target = join(directory, 'yumeCoreHost.jar');
const hash = data => createHash('sha256').update(data).digest('hex');

if (!existsSync(target) || hash(readFileSync(target)) !== expected) {
  const response = await fetch('https://github.com/YumeshioAmami/yumeCore/releases/download/v0.2.0/yumeCoreHost.jar');
  if (!response.ok) throw new Error('yumeCore 下载失败，HTTP ' + response.status);
  const data = Buffer.from(await response.arrayBuffer());
  if (hash(data) !== expected) throw new Error('yumeCore SHA-256 与发布版不符');
  mkdirSync(directory, { recursive: true });
  writeFileSync(target, data);
}

import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {pages} from './site-pages.mjs';

const dist = fileURLToPath(new URL('../dist/', import.meta.url));
const routes = new Map(pages.map(page => [page.route, page.outputFile]));
const mime = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8', '.ico': 'image/x-icon',
  '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.csv': 'text/csv; charset=utf-8',
  '.md': 'text/plain; charset=utf-8', '.zip': 'application/zip',
};

export function createPreviewServer(repo = 'fhl') {
  if (repo && !/^[a-z0-9_-][a-z0-9._-]*$/i.test(repo)) throw new Error('Invalid repository name');
  const base = repo ? '/' + repo + '/' : '/';
  return createServer(async (request, response) => {
    const url = new URL(request.url, 'http://localhost');
    if (repo && (url.pathname === '/' || url.pathname === base.slice(0, -1))) {
      response.writeHead(302, {location: base + url.search}).end();
      return;
    }
    let relative;
    try { relative = decodeURIComponent(url.pathname.slice(base.length)); }
    catch { response.writeHead(400).end(); return; }
    if (url.pathname.startsWith(base) && relative && !relative.endsWith('/') && routes.has(relative + '/')) {
      response.writeHead(308, {location: base + relative + '/' + url.search}).end();
      return;
    }
    relative = routes.get(relative) ?? relative;
    if (!url.pathname.startsWith(base) || !/^[\p{L}\p{N}_.·\-]+(?:\/[\p{L}\p{N}_.·\-]+)*$/u.test(relative) ||
        relative.split('/').some(segment => segment === '..' || segment === '.')) {
      response.writeHead(404).end('Not found');
      return;
    }
    try {
      const body = await readFile(path.join(dist, relative));
      response.writeHead(200, {'content-type': mime[path.extname(relative)] || 'application/octet-stream'});
      response.end(request.method === 'HEAD' ? undefined : body);
    } catch {
      response.writeHead(404).end('Not found');
    }
  });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { await readFile(path.join(dist, 'index.html')); }
  catch { console.error('Run npm run build first.'); process.exit(1); }
  const repo = process.argv[2] || 'fhl';
  const port = Number(process.env.PORT || 4173);
  createPreviewServer(repo).listen(port, '127.0.0.1', () => {
    console.log('Preview at http://127.0.0.1:' + port + '/' + repo + '/');
  });
}

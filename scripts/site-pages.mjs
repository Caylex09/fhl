import {readFileSync} from 'node:fs';

const config = JSON.parse(readFileSync(new URL('../src/pages.json', import.meta.url), 'utf8'));
const names = new Set();
export const pages = config.pages.map(page => {
  if (!/^[a-z0-9][a-z0-9-]*\.html$/.test(page.file) || names.has(page.file)) {
    throw new Error('Invalid or duplicated page: ' + page.file);
  }
  names.add(page.file);
  const route = page.file === 'index.html' ? '' : page.file.slice(0, -5) + '/';
  return {...page, route, outputFile: route + 'index.html'};
});
if (!names.has('index.html')) throw new Error('The site needs an index.html');

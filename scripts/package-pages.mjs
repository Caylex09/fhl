import {execFileSync} from 'node:child_process';
import {access} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {pages} from './site-pages.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const dist = path.join(root, 'dist');
const target = path.join(root, 'dist-pages.zip');
const required = new Set(['.nojekyll', ...pages.flatMap(page => [page.outputFile, page.file])]);
if (process.platform !== 'win32') throw new Error('This ZIP command uses the Windows inbox tar.exe.');

for (const name of required) await access(path.join(dist, name));

execFileSync('tar.exe', ['-a', '-c', '-f', target, '-C', dist, '.'], {cwd: root, stdio: 'inherit'});
const names = execFileSync('tar.exe', ['-t', '-f', target], {cwd: root, encoding: 'utf8'}).split(/\r?\n/).map(name => name.replace(/^\.\//, ''));
for (const name of required) {
  if (!names.some(entry => entry === name || entry === name + '/')) throw new Error('ZIP package is missing ' + name);
}
if (names.some(name => /(?:^|\/)local-resources\.csv$|(?:^|\/)(?:extraction|research)(?:\/|$)|\.test\.mjs$/i.test(name))) {
  throw new Error('ZIP package contains development or research files');
}
console.log('Packaged ' + names.filter(Boolean).length + ' static site files in dist-pages.zip');


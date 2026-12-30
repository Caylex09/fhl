import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pages} from '../scripts/site-pages.mjs';

test('四个页面的浏览器页签使用官网 ICO', () => {
  const path = 'assets/wcfhl-official-favicon.ico';
  const ico = readFileSync(new URL('../dist/' + path, import.meta.url));
  assert.deepEqual(ico, readFileSync(new URL('../' + path, import.meta.url)));
  assert.equal(ico.readUInt16LE(0), 0);
  assert.equal(ico.readUInt16LE(2), 1);
  assert.equal(ico.readUInt16LE(4), 1);
  assert.deepEqual([...ico.subarray(6, 8)], [64, 64]);

  for (const {outputFile, route} of pages) {
    const html = readFileSync(new URL('../dist/' + outputFile, import.meta.url), 'utf8');
    assert.deepEqual(html.match(/<link\b[^>]*\brel="(?:shortcut )?icon"[^>]*>/gi), [
      '<link rel="icon" href="' + (route ? '../' : './') + path + '" type="image/x-icon" sizes="64x64">'
    ], outputFile);
  }
});

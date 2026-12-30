import {copyFile, lstat, mkdir, readFile, realpath, rm, stat, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {catalogScript, makeCatalog} from '../data/build.mjs';
import {pages} from './site-pages.mjs';

const root = await realpath(fileURLToPath(new URL('../', import.meta.url)));
const output = path.join(root, 'dist');
const template = await readFile(path.join(root, 'src/site-template.html'), 'utf8');
const catalog = makeCatalog();
const rosterArt = [...new Set(catalog.people.flatMap(person => [person.avatar, ...Object.values(person.images || {}).map(image => image.src)]).filter(source => source?.startsWith('data/roster-art/')))];
const gearImages=[...new Set([...Object.values(catalog.gear.setImages),...Object.values(catalog.gear.partImages).flatMap(parts=>Object.values(parts))])];
if(gearImages.length!==150)throw new Error('Expected one equipment set icon and five item icons for all 25 sets');
for(const source of gearImages)if(!/^data\/gear-icons\/(?:套装图标\/[\u3400-\u9fff]+\.png|部位图标\/[\u3400-\u9fff]+\/[\u3400-\u9fff]+·(?:冠|衣|靴|饰|佩)\.png)$/.test(source))throw new Error('Unexpected equipment image path: '+source);
const completeArt = catalog.people.filter(person => ['avatar', 'card', 'standing'].every(kind => person.images?.[kind]?.src));
if (completeArt.length !== 152 || rosterArt.length !== 460) {
  throw new Error('Expected 460 verified images, including three for each of 152 people');
}
for (const source of rosterArt) {
  if (!/^data\/roster-art\/[a-z0-9_-]+-(?:avatar|standing|card)\.webp$/i.test(source)) {
    throw new Error('Unexpected roster image path: ' + source);
  }
}
const portraits = [...new Set(catalog.people.map(person => person.avatar).filter(source => source && source.startsWith('data/portraits/')))];
for (const portrait of portraits) {
  if (!/^data\/portraits\/[a-z0-9._-]+\.(?:png|webp|jpe?g)$/i.test(portrait)) {
    throw new Error('Unexpected portrait path: ' + portrait);
  }
}
for (const script of pages.flatMap(page => page.scripts)) {
  if (!/^assets\/[a-z0-9-]+\.js$/i.test(script)) throw new Error('Unexpected script path: ' + script);
}

const copy = new Set(['data/UPDATE.md', 'data/roster-art/catalog.json', ...portraits, ...rosterArt, ...gearImages]);
const published = new Set([...copy, 'data/catalog.js', ...pages.flatMap(page => [page.outputFile, page.file])]);
const escapeHtml = value => String(value).replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[c]));

function render(templateText, values) {
  return templateText.replace(/{{([A-Z_]+)}}/g, (_match, name) => {
    if (!Object.hasOwn(values, name)) throw new Error('Unknown template field: ' + name);
    return values[name];
  });
}

function validateLinks(html, page) {
  const site = new URL('https://example.invalid/repository/');
  const pageUrl = new URL(page.route, site);
  for (const [, href] of html.matchAll(/\b(?:href|src)="([^"]+)"/g)) {
    if (/^(?:https?:|mailto:|tel:|#)/i.test(href)) continue;
    const url = new URL(href, pageUrl);
    if (!url.href.startsWith(site.href)) throw new Error(page.file + ' points outside the site: ' + href);
    const relative = decodeURIComponent(url.pathname.slice(site.pathname.length));
    const file = url.pathname.endsWith('/') ? relative + 'index.html' : relative;
    if (/^assets\/[a-z0-9_-]+\.(?:css|js|ico|png|svg|webp|jpe?g)$/i.test(file)) {
      copy.add(file);
      published.add(file);
    }
    if (!published.has(file)) throw new Error(page.file + ' points to an unpublished file: ' + href);
  }
}

const builtPages = [];
for (const page of pages) {
  const siteRoot = page.route ? '../' : './';
  const navigation = pages.map(item => {
    const current = item.file === page.file ? ' aria-current="page"' : '';
    return '        <a href="' + siteRoot + item.route + '"' + current + '><span class="icon" data-icon="' +
      escapeHtml(item.icon) + '" aria-hidden="true"></span>' + escapeHtml(item.label) + '</a>';
  }).join('\n');
  const scripts = page.scripts.map(src => '  <script defer src="' + siteRoot + src + '"></script>').join('\n');
  const content = (await readFile(path.join(root, 'src/pages', page.file), 'utf8')).trimEnd();
  const html = render(template, {
    SITE_ROOT: siteRoot,
    TITLE: escapeHtml(page.title),
    DESCRIPTION: escapeHtml(page.description),
    MAIN_CLASS: page.mainClass ? ' ' + escapeHtml(page.mainClass) : '',
    NAVIGATION: navigation,
    SCRIPTS: scripts,
    CONTENT: content,
  });
  validateLinks(html, page);
  builtPages.push([page.outputFile, html]);
  if (page.route) {
    // Drop retired source anchors on the two reference pages and preserve other fragments.
    const hash = ['people/', 'gear/'].includes(page.route) ? '(location.hash === "#sources" ? "" : location.hash)' : 'location.hash';
    builtPages.push([page.file, [
      '<!doctype html>',
      '<html lang="zh-CN">',
      '<meta charset="utf-8">',
      '<title>' + escapeHtml(page.title) + '</title>',
      '<script>location.replace(' + JSON.stringify(page.route) + ' + (location.protocol === "file:" ? "index.html" : "") + location.search + ' + hash + ');</script>',
      '<a href="' + page.route + '">前往' + escapeHtml(page.label) + '</a>',
      '</html>\n',
    ].join('\n')]);
  }
}

for (const file of copy) {
  if (!(await stat(path.join(root, file))).isFile()) throw new Error('Missing site file: ' + file);
}

// Only replace the generated dist directory, never the target of a link or junction.
const existing = await lstat(output).catch(error => {
  if (error.code !== 'ENOENT') throw error;
});
if (existing) {
  if (!existing.isDirectory() || await realpath(output) !== output) {
    throw new Error('Refusing to replace a linked or invalid dist directory');
  }
  await rm(output, {recursive: true});
}

for (const file of copy) {
  const target = path.join(output, file);
  await mkdir(path.dirname(target), {recursive: true});
  await copyFile(path.join(root, file), target);
}
await writeFile(path.join(output, 'data/catalog.js'), catalogScript(catalog), 'utf8');
for (const [name, html] of builtPages) {
  const target = path.join(output, name);
  await mkdir(path.dirname(target), {recursive: true});
  await writeFile(target, html, 'utf8');
}
await writeFile(path.join(output, '.nojekyll'), '');
const customDomain = (await readFile(path.join(root, 'CNAME'), 'utf8')).trim();
if (!/^(?:[a-z0-9-]+\.)+[a-z]{2,}$/i.test(customDomain)) throw new Error('CNAME must contain one valid domain name');
await writeFile(path.join(output, 'CNAME'), customDomain + '\n', 'utf8');
console.log('Built ' + pages.length + ' pages and ' + (published.size + 2) + ' files in dist/');

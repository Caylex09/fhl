import test from 'node:test';
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {readdir, readFile} from 'node:fs/promises';
import {makeCatalog, catalogScript} from '../data/build.mjs';
import {createPreviewServer} from '../scripts/preview.mjs';
import {pages} from '../scripts/site-pages.mjs';
import {runInNewContext} from 'node:vm';

const read = source => readFile(new URL('../' + source, import.meta.url), 'utf8');
const siteFooter = /<footer class="shell site-footer">[\s\S]*?<\/footer>/g;

test('shared layout is the only source for favicon, navigation and page landmarks', async () => {
  assert.equal((await read('CNAME')).trim(), 'fhl.cyx2009.top');
  assert.equal((await read('dist/CNAME')).trim(), 'fhl.cyx2009.top');
  assert.equal(await read('dist/.nojekyll'), '');
  const template = await read('src/site-template.html');
  assert.equal(template.match(/rel="icon"/g).length, 1);
  assert.equal(template.match(siteFooter)?.length, 1);
  assert.doesNotMatch(template, /site-label|<span[^>]*>玩家工具<\/span>/);
  assert.match(await read('assets/site.css'), /\.site-nav a \{[^}]*font-size:15px/);
  assert.match(await read('assets/site.css'), /\.site-nav a \{ min-height:42px; padding-inline:6px; font-size:14px \}/);
  assert.deepEqual(pages.map(page => page.label), ['首页', '名士图鉴', '灵器图鉴', '洗练清单']);
  const home = await read('src/pages/index.html');
  assert.deepEqual([...home.matchAll(/<a class="directory-row" href="([^"]+)"/g)].map(match => match[1]), ['people/', 'gear/', 'reforge/']);
  for (const {file, route, outputFile} of pages) {
    const fragment = await read('src/pages/' + file);
    assert.doesNotMatch(fragment, /rel="icon"|class="site-header"|\bsite-footer\b|<main\b/);
    const html = await read('dist/' + outputFile);
    assert.match(html, /<main id="main" class="shell(?: home-shell)?">[\s\S]+<\/main>/);
    assert.ok(html.includes('<a href="' + (route ? '../' : './') + route + '" aria-current="page">'));
    assert.equal(html.match(/aria-current="page"/g).length, 1);
    assert.doesNotMatch(html, /{{[A-Z_]+}}/);
    assert.doesNotMatch(html, /href="[^":]*\.html(?:[?#]|")/);
  }
  assert.match(await read('dist/index.html'), /class="shell home-shell"/);
});

test('every page footer includes copyright, creator credit, repository and official site', async () => {
  assert.match(await read('dist/assets/site.css'), /\.footer-note \.heart\s*\{[^}]*color:\s*#e34b61\b[^}]*vertical-align:\s*-2px\b/);
  for (const {route, outputFile} of pages) {
    const html = await read('dist/' + outputFile);
    const footers = html.match(siteFooter);
    assert.equal(footers?.length, 1, outputFile);
    const [footer] = footers;
    const root = route ? '../' : './';
    assert.match(footer, /class="footer-copyright">《忘川风华录》相关游戏名称、角色与素材的版权归其权利人所有。本工具由热心玩家制作，仅供交流使用。/);
    assert.doesNotMatch(footer, /资料来源|gear\/#sources/);
    assert.match(footer, /© 2026 忘川工具箱 · Built with <svg class="heart"[^>]*width="14" height="14"[^>]*aria-label="love"><path fill="currentColor"[\s\S]*?<\/svg> by <a href="https:\/\/github\.com\/Caylex09" target="_blank" rel="noopener noreferrer">Caylex<\/a> · 《忘川风华录》非官方玩家工具<\/p>/);
    assert.match(footer, /href="https:\/\/github\.com\/Caylex09\/fhl" target="_blank" rel="noopener noreferrer">GitHub 仓库/);
    assert.match(footer, /href="https:\/\/dream\.163\.com\/"/);
  }
});

test('dist contains only site files, current catalog data and referenced portraits', async () => {
  const inventory = await readdir(new URL('../dist/', import.meta.url), {recursive: true, withFileTypes: true});
  assert.equal(await read('dist/.nojekyll'), '');
  assert.equal((await readdir(new URL('../dist/data/', import.meta.url))).includes('local-resources.csv'), false);
  assert.equal((await readdir(new URL('../dist/data/', import.meta.url))).includes('sources.md'), false);
  assert.equal(await read('dist/data/catalog.js'), catalogScript());
  for (const entry of inventory.filter(entry => entry.isFile())) {
    assert.doesNotMatch(entry.name, /(?:\.test\.mjs|\.pyc?|\.bundle|\.unityweb)$/);
    assert.doesNotMatch(entry.parentPath, /[\\/](?:extraction|research)(?:[\\/]|$)/);
  }
  const oldPortraitDirectory = new URL('../dist/data/portraits/', import.meta.url);
  let copiedPortraits = [];
  try { copiedPortraits = (await readdir(oldPortraitDirectory)).sort(); } catch (error) { assert.equal(error.code, 'ENOENT'); }
  const oldPortraits = [...new Set(makeCatalog().people.map(person => person.avatar).filter(source => source?.startsWith('data/portraits/')).map(source => source.split('/').at(-1)))].sort();
  assert.deepEqual(copiedPortraits, oldPortraits);
  const art = JSON.parse(await read('data/roster-art/catalog.json'));
  assert.equal(art.sourceRecordCount, 156);
  assert.equal(art.completeImageSetCount, 152);
  assert.equal(art.totalImageCount, 460);
  const equipment=JSON.parse(await read('data/gear-icons/catalog.json'));
  assert.equal(Object.keys(makeCatalog().gear.setImages).length,25);
  assert.equal(Object.values(makeCatalog().gear.partImages).reduce((sum,parts)=>sum+Object.keys(parts).length,0),125);
  assert.equal(Object.keys(makeCatalog().gear.partNames).length,25);
  assert.equal(makeCatalog().gear.partNames['坤地']['靴'],'履霜安行靴');
  for(const icon of equipment.icons.filter(item=>item.name&&(item.kind==='套装'||['冠','衣','靴','饰','佩'].includes(item.kind))))assert.equal((await read('data/gear-icons/'+icon.file)).length>0,true,icon.file);
  assert.equal(await read('dist/data/roster-art/catalog.json'), await read('data/roster-art/catalog.json'));
  const roster = makeCatalog().people;
  assert.equal(roster.filter(person => ['avatar', 'card', 'standing'].every(kind => person.images?.[kind]?.src)).length, 152);
  assert.equal(roster.length,156);
  assert.equal(roster.flatMap(person => Object.values(person.images || {})).length, 460);
  const people = await read('dist/people/index.html');
  assert.match(people, /id="gallery"/);
  assert.doesNotMatch(people, /素材与名录来源|id="sources"|href="#sources"/);
  assert.doesNotMatch(people, /people-manual-add|手动添加名士/);
});

test('gear catalog and static output include verified set and part icons for every named set',async()=>{
  const catalog=makeCatalog();
  assert.equal(Object.keys(catalog.gear.setImages).length,25);
  assert.equal(Object.values(catalog.gear.partImages).reduce((sum,parts)=>sum+Object.keys(parts).length,0),125);
  for(const source of [...Object.values(catalog.gear.setImages),...Object.values(catalog.gear.partImages).flatMap(parts=>Object.values(parts))]){
    assert.equal(await read('dist/'+source),await read(source.replace(/^data\//,'data/')),source);
  }
  const gear=await read('dist/gear/index.html'),reforge=await read('dist/reforge/index.html');
  assert.doesNotMatch(gear,/gear-set-picker|预览套装/);
  assert.match(gear,/id="gear-categories"/);
  assert.match(gear,/id="set-list"[\s\S]*?id="part-illustrations"[\s\S]*?id="part-info"/);
  assert.doesNotMatch(gear,/id="part-nav"/);
  const source=await read('assets/reforge.js');
  assert.match(source,/class="gear-part-icon"/);
  assert.match(source,/class="plan-set-icon"/);
  assert.match(await read('assets/reference.js'),/data\.gear\.partNames/);
  assert.match(await read('assets/reforge.js'),/class="part-name"/);
});

test('gear edit dialog numbers the three main slots and only enables Youxu slot 3', async () => {
  const nodes = new Map(), listeners = new Map();
  function get(id) {
    if (!nodes.has(id)) nodes.set(id, {
      value: '', classList: {toggle() {}}, showModal() {}, querySelectorAll: () => [],
      addEventListener: (event, fn) => listeners.set(id + ':' + event, fn),
    });
    return nodes.get(id);
  }
  const ctx = {window: {}, location: {search: ''}, URLSearchParams, addEventListener() {},
    localStorage: {getItem: () => null},
    document: {...get('document'), documentElement: {dataset: {siteRoot: '../'}}, getElementById: get}};
  for (const file of ['data/catalog.js', 'assets/common.js', 'assets/plans.js', 'assets/reforge.js']) {
    runInNewContext(await read('dist/' + file), ctx);
  }
  for (const [part, stats] of Object.entries(ctx.window.FHL_DATA.gear.parts)) {
    const button = {dataset: {editRow: part}, hasAttribute: () => false, closest: () => ({dataset: {plan: 'yingzheng'}})};
    get('suite-type').value = '宝墟';
    await listeners.get('document:click')({target: {closest: () => button}});
    for (const type of ['宝墟', '幽墟', '宝墟']) {
      if (get('suite-type').value !== type) {
        get('suite-type').value = type;
        listeners.get('suite-type:change')();
      }
      const html = get('term-fields').innerHTML;
      assert.deepEqual([...html.matchAll(/>([主辅]灵韵 \d)</g)].map(m => m[1]),
        ['主灵韵 1', '主灵韵 2', '主灵韵 3', '辅灵韵 1', '辅灵韵 2', '辅灵韵 3', '辅灵韵 4']);
      assert.deepEqual([...html.matchAll(/class="fixed-term">([^<]*)</g)].map(m => m[1]),
        Array.from(type === '宝墟' ? stats.baoxu : stats.youxuFixed));
      assert.equal((html.match(/data-kind="main"/g) || []).length, type === '幽墟' ? 1 : 0);
      if (type === '幽墟') assert.match(html, /<label for="main-term">主灵韵 3<\/label><select/);
      assert.equal((html.match(/class="fields\b/g) || []).length, 2);
    }
  }
  const css = await read('dist/assets/site.css');
  assert.match(css, /\.fields\s*\{\s*display:grid;\s*grid-template-columns:repeat\(2,minmax\(0,1fr\)\)/);
  assert.match(css, /\.fields>\.field\s*\{\s*margin:0/);
  assert.match(css, /\.main-term-editor\s*\{\s*grid-template-columns:repeat\(3,minmax\(0,1fr\)\)\s*\}/);
});

test('the checklist aligns all three main targets into a responsive three-column grid', async () => {
  const source = await read('assets/reforge.js');
  const css = await read('dist/assets/site.css');
  assert.match(source, /mainTerms\.push\(checkbox\(c,r,r\.main,0,fixed\.length===2\?'主灵韵 3':'主灵韵目标'\)\)/);
  assert.match(source, /while\(mainTerms\.length<3\)mainTerms\.push\('<span class="main-slot-empty"/);
  assert.match(source, /class="main-terms" role="group" aria-label="主灵韵"/);
  assert.match(source, /class="main-term-head"[\s\S]*?主灵韵 1[\s\S]*?主灵韵 2[\s\S]*?主灵韵 3/);
  assert.match(css, /\.main-term-head,\.main-terms\s*\{[^}]*grid-template-columns:repeat\(3,minmax\(0,1fr\)\)/);
  assert.match(css, /\.main-term-head,\.main-terms\s*\{[^}]*gap:5px/);
  assert.doesNotMatch(css, /\.main-term-head\s*\{\s*gap:/);
  assert.match(css, /\.gear-row>\.main-terms\s*\{\s*grid-row:2;\s*grid-column:1\/-1\s*\}/);
  assert.match(css, /\.table-head,\.gear-row\s*\{[^}]*grid-template-columns:minmax\(115px,\.95fr\) minmax\(230px,1\.8fr\)/);
  assert.ok(css.includes('@media(max-width:960px) {'));
  assert.ok(css.includes('.gear-row { grid-template-columns:minmax(0,1fr) 54px 35px;'));
});

test('reference pages no longer show source controls and the roster starts with any state for all three assets', async () => {
  assert.doesNotMatch(await read('dist/index.html'), /home-note|清单保存在当前浏览器/);
  assert.doesNotMatch(await read('dist/gear/index.html'), /资料来源与覆盖范围|id="sources"/);
  const people = await read('dist/people/index.html');
  assert.doesNotMatch(people, /来源|头像状态|(?:source|avatar|art)-filter"/);
  assert.match(people, /id="asset-filter-toggle" aria-expanded="false" aria-controls="asset-filters"/);
  assert.match(people, /id="asset-filter-reset">恢复默认/);
  const filters = people.match(/<div class="asset-filters" id="asset-filters" hidden>([\s\S]*?)<div class="asset-filter-actions">/)?.[1];
  assert.ok(filters);
  assert.deepEqual([...filters.matchAll(/<legend>([^<]+)<\/legend>/g)].map(([,label]) => label), ['头像', '卡面', '立绘']);
  assert.deepEqual([...filters.matchAll(/name="(avatar|card|standing)" value="([^"]+)"( checked)?/g)].map(([,kind,value,checked]) => [kind,value,Boolean(checked)]),
    ['avatar', 'card', 'standing'].flatMap(kind => ['with', 'without', 'any'].map(value => [kind,value,value === 'any'])));
});

test('old page bookmarks lead to the directory URL with their query and fragment intact', async () => {
  for (const {file, route} of pages.filter(page => page.route)) {
    const html = await read('dist/' + file);
    const legacy = new URL(file + '?person=%E5%AC%B4%E6%94%BF#main', 'https://example.invalid/repo/');
    let destination;
    runInNewContext(html.match(/<script>(.*?)<\/script>/s)[1], {
      location: {search: legacy.search, hash: legacy.hash, replace: value => { destination = new URL(value, legacy); }},
    });
    assert.equal(destination.href, new URL(route + legacy.search + legacy.hash, legacy).href);
    assert.ok(html.includes('<a href="' + route + '">'));
  }
});

test('retired source fragments get dropped from legacy reference URLs', async () => {
  for (const [file, expected] of [['people.html', 'people/'], ['gear.html', 'gear/']]) {
    const html = await read('dist/' + file);
    let destination;
    runInNewContext(html.match(/<script>(.*?)<\/script>/s)[1], {
      location: {search: '', hash: '#sources', replace: value => { destination = value; }},
    });
    assert.equal(destination, expected);
  }
});

test('GitHub Pages project URL serves all four pages, local links and portrait files', async t => {
  const server = createPreviewServer('sample-repo').listen(0, '127.0.0.1');
  t.after(() => new Promise(resolve => server.close(resolve)));
  await once(server, 'listening');
  const root = 'http://127.0.0.1:' + server.address().port;
  const base = root + '/sample-repo/';
  const gearIcon = await fetch(base + 'data/gear-icons/%E5%A5%97%E8%A3%85%E5%9B%BE%E6%A0%87/%E8%B8%8F%E7%A0%B4.png');
  assert.equal(gearIcon.status, 200);
  assert.equal(gearIcon.headers.get('content-type'), 'image/png');
  assert.equal((await fetch(root)).url, base);
  const query = '?person=' + encodeURIComponent('嬴政');
  const direct = await fetch(base + 'reforge' + query);
  assert.equal(direct.status, 200);
  assert.equal(direct.url, base + 'reforge/' + query);
  assert.match(await direct.text(), /id="editor"/);
  assert.equal((await fetch(root + '/gear/')).status, 404);

  const resources = new Set(makeCatalog().people.flatMap(person => [person.avatar, ...Object.values(person.images || {}).map(image => image.src)]).filter(Boolean).map(source => base + source));
  for (const {route} of pages) {
    const pageUrl = base + route;
    const response = await fetch(pageUrl);
    assert.equal(response.status, 200, pageUrl);
    assert.match(response.headers.get('content-type'), /^text\/html/);
    for (const [, href] of (await response.text()).matchAll(/\b(?:href|src)="([^"]+)"/g)) {
      if (/^(?:https?:|mailto:|tel:|#)/i.test(href)) continue;
      const link = new URL(href, pageUrl);
      assert.ok(link.href.startsWith(base), href);
      link.hash = '';
      resources.add(link.href);
    }
  }
  for (const url of resources) {
    const response = await fetch(url, {method: 'HEAD'});
    assert.equal(response.status, 200, url);
    if (url.endsWith('.ico')) assert.equal(response.headers.get('content-type'), 'image/x-icon');
  }
});

test('directory URLs also work when the site is served at the domain root', async t => {
  const server = createPreviewServer('').listen(0, '127.0.0.1');
  t.after(() => new Promise(resolve => server.close(resolve)));
  await once(server, 'listening');
  const root = 'http://127.0.0.1:' + server.address().port + '/';
  const html = await (await fetch(root)).text();
  for (const [, href] of html.matchAll(/\b(?:href|src)="([^"]+)"/g)) {
    if (/^(?:https?:|mailto:|tel:|#)/i.test(href)) continue;
    const response = await fetch(new URL(href, root));
    assert.equal(response.status, 200, href);
  }
  for (const {route} of pages.filter(page => page.route)) {
    const projectResponse = await fetch(root + route);
    assert.equal(projectResponse.status, 200, route);
    const rendered = await projectResponse.text();
    assert.match(rendered, /rel="icon" href="\.\.\/assets\/wcfhl-official-favicon\.ico"/);
  }
});

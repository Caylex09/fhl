import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const read=p=>JSON.parse(readFileSync(new URL(p,import.meta.url),'utf8').replace(/^\uFEFF/,''));const data=read('../data/gear.json');
test('套装库和每部位灵韵池完整',()=>{assert.equal(data.sets['宝墟'].length,15);assert.equal(data.sets['幽墟'].length,10);assert.deepEqual(Object.keys(data.parts),['冠','衣','靴','饰','佩']);for(const [name,p] of Object.entries(data.parts)){assert.equal(p.baoxu.length,3,name);assert.equal(p.youxuFixed.length,2,name);assert.ok(p.youxuRandom.length>=3,name);assert.ok(p.sub.includes('忘川风华'),name)}});
test('名士头像路径都能从工作区读取',()=>{const people=read('../data/people.json');assert.ok(people.length>=80);assert.equal(new Set(people.map(p=>p.name)).size,people.length);for(const person of people)if(person.avatar)assert.equal(existsSync(new URL('../'+person.avatar,import.meta.url)),true,person.name)});
test('旧版勾选清单保留五件装备及目标',()=>{const s=read('../data/legacy-presets.json');assert.equal(s.version,1);assert.equal(s.chars.length,3);for(const c of s.chars){assert.deepEqual(c.items.map(r=>r.part),['冠','衣','靴','饰','佩']);assert.ok(c.items.every(r=>r.checked.length===5&&r.type))}});
test('来源说明明确标注攻略转载、历史图鉴、用户截图与待核版本',()=>{assert.match(data.sources.guide,/233leyuan/);assert.match(data.sources.wiki,/wiki.biligame/);assert.ok(data.sources.userScreenshot);assert.ok(data.notes.some(n=>n.includes('现行')))});

function openRoster(people) {
  const nodes=new Map(), listeners=new Map();
  const states={avatar:'any',card:'any',standing:'any'};
  const get=id=>{
    if(id==='set-list'||id==='home-progress')return null;
    if(!nodes.has(id))nodes.set(id,{
      value:'',hidden:id==='asset-filters',
      addEventListener:(event,fn)=>listeners.set(id+event,fn),
      querySelector:selector=>({value:states[selector.match(/name="([^"]+)"/)[1]]}),
      querySelectorAll:selector=>id==='asset-filters'&&selector==='input[type="radio"]'?
        Object.keys(states).flatMap(kind=>['with','without','any'].map(value=>({defaultChecked:value==='any',set checked(checked){if(checked)states[kind]=value}}))):[],
      contains(target){return this===target||this===target?.parent},
      setAttribute(key,value){this[key]=value},
      focus(){this.focused=true},showModal(){this.open=true},
    });
    return nodes.get(id);
  };
  const ctx={window:{},document:{documentElement:{dataset:{siteRoot:'../'}},getElementById:get,
    querySelectorAll:()=>[],addEventListener:(event,fn)=>listeners.set('document'+event,fn)},location:{hash:''},addEventListener:()=>{}};
  for(const name of ['data/catalog.js','assets/common.js','assets/reference.js']){
    if(name==='assets/reference.js'&&people)ctx.window.FHL_DATA.people=people;
    runInNewContext(readFileSync(new URL('../dist/'+name,import.meta.url),'utf8'),ctx);
  }
  return {
    get,window:ctx.window,
    fire:(id,event,value)=>listeners.get(id+event)(value),
    setAssets(options){Object.assign(states,options);listeners.get('asset-filterschange')()},
    names:()=>[...get('people-list').innerHTML.matchAll(/<strong>([^<]+)<\/strong>/g)].map(([,name])=>name),
    preview:name=>listeners.get('people-listclick')({target:{closest:()=>({dataset:{gallery:name}})}}),
  };
}

test('图鉴默认将三类素材设为任意，筛选后可预览仅有头像的名士',()=>{
  const ui=openRoster(),{get}=ui;
  const roster=read('../data/people.json');
  assert.equal(ui.window.FHL_DATA.people.length,roster.length);
  assert.ok(roster.every((p,i)=>p.index===i+1));
  assert.equal(get('people-count').textContent,'显示 156 位名士');
  assert.equal(get('asset-filter-summary').textContent,'头像任意 · 卡面任意 · 立绘任意');
  const list=get('people-list').innerHTML;
  assert.match(ui.window.FHL_UI.avatar('嬴政'),/src="\.\.\/data\/roster-art\/yingzheng-avatar\.webp"/);
  assert.match(list,/src="\.\.\/data\/roster-art\/yingzheng-avatar\.webp"/);
  assert.doesNotMatch(list,/· 客户端素材|图鉴头像|添加|reforge\//);
  ui.preview('嬴政');
  assert.equal(get('gallery').open,true);
  assert.match(get('gallery-body').innerHTML,/href="\.\.\/data\/roster-art\/yingzheng-standing\.webp"/);
  assert.deepEqual([...get('gallery-body').innerHTML.matchAll(/<h3>([^<]+)<\/h3>/g)].map(([,title])=>title),['头像','卡面','立绘']);
  ui.setAssets({card:'without',standing:'without'});
  assert.deepEqual(ui.names(),['孙权','谢安','楚庄王','柳宗元']);
  ui.preview('谢安');
  assert.match(get('gallery-body').innerHTML,/href="\.\.\/data\/roster-art\/xiean-avatar\.webp"/);
  assert.doesNotMatch(get('gallery-body').innerHTML,/<h3>(卡面|立绘)<\/h3>/);
  ui.setAssets({avatar:'any',card:'any',standing:'any'});
  assert.equal(get('people-count').textContent,'显示 '+roster.length+' 位名士');
  get('rank-filter').value='黄'; ui.fire('rank-filter','change');
  assert.deepEqual(ui.names(),roster.filter(p=>p.rank==='黄').map(p=>p.name));
  assert.ok(ui.names().includes('因因'));
  assert.doesNotMatch(get('people-list').innerHTML,/<strong>嬴政<\/strong>/);
});

test('头像、卡面和立绘独立匹配三种状态，并能叠加姓名或别名与品级',()=>{
  const files={avatar:{src:'data/portraits/a.png'},card:{src:'data/roster-art/a-card.webp'},standing:{src:'data/roster-art/a-standing.webp'}};
  const kinds=Object.keys(files);
  const people=Array.from({length:8},(_,mask)=>({name:'名士'+mask,aliases:['Alias'+mask],rank:mask%2?'天':'黄',
    images:Object.fromEntries(kinds.filter((_,bit)=>mask&(1<<bit)).map(kind=>[kind,files[kind]]))}));
  people[1].images=null;
  people[1].avatar=files.avatar.src;
  const ui=openRoster(people),{get}=ui;
  assert.deepEqual(ui.names(),people.map(p=>p.name));
  for(const avatar of ['with','without','any'])for(const card of ['with','without','any'])for(const standing of ['with','without','any']){
    ui.setAssets({avatar,card,standing});
    const expected=people.filter((_,mask)=>[avatar,card,standing].every((state,bit)=>state==='any'||Boolean(mask&(1<<bit))===(state==='with')));
    assert.deepEqual(ui.names(),expected.map(p=>p.name),[avatar,card,standing].join('/'));
  }
  ui.setAssets({avatar:'without',card:'with',standing:'any'});
  get('people-search').value=' ALIAS6 '; ui.fire('people-search','input');
  assert.deepEqual(ui.names(),['名士6']);
  get('rank-filter').value='天'; ui.fire('rank-filter','change');
  assert.match(get('people-list').innerHTML,/没有符合条件的名士/);
  get('rank-filter').value='黄'; ui.fire('rank-filter','change');
  get('people-search').value='名士2'; ui.fire('people-search','input');
  assert.deepEqual(ui.names(),['名士2']);
  ui.fire('asset-filter-toggle','click');
  assert.equal(get('asset-filters').hidden,false);
  assert.equal(get('asset-filter-toggle')['aria-expanded'],'true');
  ui.fire('people-filters','keydown',{key:'Escape',preventDefault(){}});
  assert.equal(get('asset-filters').hidden,true);
  assert.equal(get('asset-filter-toggle')['aria-expanded'],'false');
  assert.equal(get('asset-filter-toggle').focused,true);
  assert.deepEqual(ui.names(),['名士2']);
});

test('素材下拉支持一键恢复默认，移出焦点或点击外部会收起',()=>{
  const ui=openRoster(),{get}=ui;
  const popup=get('asset-filters'),filterButton=get('asset-filter-toggle'),reset=get('asset-filter-reset');
  reset.parent=popup;
  ui.fire('asset-filter-toggle','click');
  ui.setAssets({avatar:'with',card:'with',standing:'with'});
  ui.fire('document','pointerdown',{target:reset});
  assert.equal(popup.hidden,false);
  ui.fire('asset-filter-reset','click');
  assert.equal(get('people-count').textContent,'显示 156 位名士');
  assert.equal(popup.hidden,false);
  ui.fire('people-filters','focusout',{target:filterButton,relatedTarget:reset});
  assert.equal(popup.hidden,false);
  ui.fire('people-filters','focusout',{target:reset,relatedTarget:get('people-search')});
  assert.equal(popup.hidden,true);
  ui.fire('asset-filter-toggle','click');
  ui.fire('document','pointerdown',{target:get('people-list')});
  assert.equal(popup.hidden,true);
  assert.equal(filterButton['aria-expanded'],'false');
});

test('直接打开本地文件时，工具导航和带参数的链接仍指向页面',()=>{
  const links=['../','../people/','../reforge/?add=1','../gear/#main','#main','https://dream.163.com/'];
  const anchors=links.map((href,i)=>({getAttribute:()=>href,setAttribute:(key,value)=>{links[i]=value}}));
  const ctx={window:{},document:{documentElement:{dataset:{siteRoot:'../'}},getElementById:()=>null,
    querySelectorAll:selector=>selector==='a[href]'?anchors:[]},location:{protocol:'file:',hash:''},addEventListener:()=>{}};
  runInNewContext(readFileSync(new URL('../dist/assets/common.js',import.meta.url),'utf8'),ctx);
  assert.deepEqual(links,['../index.html','../people/index.html','../reforge/index.html?add=1','../gear/index.html#main','#main','https://dream.163.com/']);
  assert.equal(ctx.window.FHL_UI.sitePath('reforge/?person=test'),'../reforge/index.html?person=test');
});


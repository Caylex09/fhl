import {readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const file = name => new URL(name, import.meta.url);
const read = source => JSON.parse(readFileSync(source, 'utf8').replace(/^\uFEFF/, ''));
const parseCsvLine = line => {
  const values=[]; let value='', quoted=false;
  for(let i=0;i<line.length;i++){
    const char=line[i];
    if(char==='"'&&quoted&&line[i+1]==='"'){value+='"';i++;continue}
    if(char==='"'){quoted=!quoted;continue}
    if(char===','&&!quoted){values.push(value);value='';continue}
    value+=char;
  }
  values.push(value);
  return values;
};
const readPartNames = source => {
  const lines=readFileSync(source,'utf8').replace(/^\uFEFF/,'').split(/\r?\n/).filter(Boolean);
  const [header,...rows]=lines.map(parseCsvLine), index=Object.fromEntries(header.map((name,i)=>[name,i]));
  const expected=['分组','套装','冠','衣','靴','饰','佩'];
  if(expected.some(name=>index[name]===undefined))throw new Error('灵器部位名称清单缺少必要字段');
  const names={};
  for(const row of rows){
    const type=row[index['分组']], set=row[index['套装']];
    if(!type&&!set)continue;
    if(!names[set])names[set]={};
    for(const part of expected.slice(2))names[set][part]=row[index[part]];
  }
  return names;
};

export function makeCatalog(rosterFile = file('people.json'), artFile = file('roster-art/catalog.json')) {
  const people = read(rosterFile);
  const art = read(artFile);
  if (!Array.isArray(art.people) || art.sourceRecordCount !== 156 || art.completeImageSetCount !== 152) {
    throw new Error('Verified 156-person roster art index with 152 complete image sets is missing');
  }
  const byName = new Map(art.people.map(person => [person.name, person.images]));
  const merged = people.map(person => {
    const images = byName.get(person.name) || null;
    return {
      ...person,
      images,
      avatar: images?.avatar?.src || person.avatar || '',
    };
  });
  const gear=read(file('gear.json'));
  gear.partNames=readPartNames(file('gear-parts.csv'));
  const gearIcons=read(file('gear-icons/catalog.json'));
  const gearImages=new Map(gearIcons.icons.map(icon=>[icon.file,icon]));
  gear.setImages={};
  gear.partImages={};
  for(const [type,names] of Object.entries(gear.sets))for(const name of names){
    if(!gear.partNames[name]||Object.keys(gear.parts).some(part=>!gear.partNames[name][part]))throw new Error('Missing verified equipment name: '+name);
    const setAsset=gearImages.get('套装图标/'+name+'.png');
    if(!setAsset||setAsset.group!==type||setAsset.name!==name||setAsset.kind!=='套装')throw new Error('Missing verified equipment set icon: '+name);
    gear.setImages[name]='data/gear-icons/'+setAsset.file;
    gear.partImages[name]={};
    for(const part of Object.keys(gear.parts)){
      const asset=gearImages.get('部位图标/'+name+'/'+name+'·'+part+'.png');
      if(!asset||asset.group!==type||asset.name!==name||asset.kind!==part)throw new Error('Missing verified equipment part icon: '+name+' '+part);
      gear.partImages[name][part]='data/gear-icons/'+asset.file;
    }
  }
  return {
    gear,
    people: merged,
    defaultPlan: read(file('default-plan.json')),
  };
}

export function catalogScript(catalog = makeCatalog()) {
  return 'window.FHL_DATA = ' + JSON.stringify(catalog) + ';\n';
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const index = process.argv[3] || file('catalog.js');
  const art = process.argv[4] || file('roster-art/catalog.json');
  writeFileSync(index, catalogScript(makeCatalog(process.argv[2], art)));
}

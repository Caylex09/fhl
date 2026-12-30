(() => {
  'use strict';
  const {gear,defaultPlan}=window.FHL_DATA;
  const parts=Object.keys(gear.parts), types=['宝墟','幽墟','自定义'];
  const key='wcfhl-lingqi-todo-v2';
  const windflower='忘川风华';
  const setType=set=>types.find(t=>gear.sets[t]?.includes(set))||'自定义';
  const text=(v,max)=>typeof v==='string' && v.length<=max;
  const term=v=>v==='待确认'?'':v;
  const terms=row=>[row.main,...row.sub];
  const blank=(part,type='自定义',set='')=>({part,type,set,main:'',sub:['','','',''],checked:[false,false,false,false,false],note:''});
  function make(id,name,type='自定义',set='',note='') {
    const items=parts.map(part=>{
      const row=blank(part,type,set),pool=options(part,type,'main');
      row.main=variableMainOptions(part,type)[0]||'';
      row.sub=[windflower,windflower,pool[1]||pool[0]||'',pool[2]||pool[0]||''];
      return row;
    });
    return {id,name,set,status:'',note,items};
  }
  function defaults() {
    const {name,type,set}=defaultPlan;
    return {version:1,chars:[make('yingzheng',name,type,set)]};
  }
  function load(storage) {
    const raw=storage.getItem(key);
    if(raw!==null){
      const saved=normalize(JSON.parse(raw)),fresh=defaults().chars[0];
      const isUntouchedDefault=saved.chars.length===1&&saved.chars[0].id===fresh.id&&saved.chars[0].name===fresh.name&&saved.chars[0].set===fresh.set&&
        !saved.chars[0].note&&!saved.chars[0].status&&saved.chars[0].items.every(row=>!row.main&&row.sub.every(value=>!value)&&row.checked.every(value=>!value)&&!row.note);
      return isUntouchedDefault?defaults():saved;
    }
    const legacy=storage.getItem('wcfhl-lingqi-todo-v1');
    return legacy===null?defaults():normalize(JSON.parse(legacy));
  }
  function normalize(data) {
    if(!data||data.version!==1||!Array.isArray(data.chars)||data.chars.length>150) throw Error('文件不是有效的洗练清单。');
    const ids=new Set();
    const chars=data.chars.map(c=>{
      if(!c||!text(c.id,90)||!c.id||c.id==='all'||ids.has(c.id)||!text(c.name,40)||!c.name.trim()||!Array.isArray(c.items)||c.items.length!==parts.length) throw Error('有一位名士的数据格式不正确。');
      ids.add(c.id);
      const set=text(c.set,40)?c.set:'', note=text(c.note,500)?c.note:'', status=text(c.status,40)?c.status:'';
      const seen=new Set();
      const items=c.items.map(r=>{
        if(!r||!parts.includes(r.part)||seen.has(r.part)||!text(r.main,50)||!Array.isArray(r.sub)||r.sub.length!==4||!r.sub.every(v=>text(v,50))||!Array.isArray(r.checked)||r.checked.length!==5||!r.checked.every(v=>typeof v==='boolean')||!text(r.note,500)) throw Error('有一个部位的词条或勾选格式不正确。');
        seen.add(r.part);
        const type=types.includes(r.type)?r.type:setType(set), slotSet=text(r.set,40)?r.set:set;
        const sub=r.sub.map(term);
        const main=normalizeMain(r.part,type,term(r.main));
        if(sub.filter(value=>value===windflower).length>2)throw Error(c.name+'的'+r.part+'最多设置两条忘川风华。');
        const before=[term(r.main),...r.sub.map(term)],after=[main,...sub];
        return {part:r.part,type,set:slotSet,main,sub,note:r.note,checked:r.checked.map((v,i)=>Boolean(v&&before[i]===after[i]&&after[i]))};
      });
      return {id:c.id,name:c.name.trim(),set,note,status,items:parts.map(p=>items.find(r=>r.part===p))};
    });
    return {version:1,chars};
  }
  function progress(row) {
    const values=row.type==='宝墟'?row.sub:terms(row);
    return {total:values.filter(Boolean).length, done:values.filter((v,i)=>v&&row.checked[row.type==='宝墟'?i+1:i]).length};
  }
  function complete(row) {const {total,done}=progress(row);return total>0&&done===total}
  function summarize(rows) {
    const stats={total:0,done:0,parts:0};
    for(const r of rows){
      const {total,done}=progress(r);
      stats.total+=total; stats.done+=done; if(total&&done===total)stats.parts++;
    }
    return stats;
  }
  function updateRow(old,changes) {
    const next={...old,...changes};
    next.main=normalizeMain(next.part,next.type,next.main);
    if(next.sub.filter(value=>value===windflower).length>2)throw Error(next.part+'最多设置两条忘川风华。');
    const before=terms(old), after=terms(next);
    const sameSet=old.type===next.type&&old.set===next.set;
    next.checked=old.checked.map((v,i)=>Boolean(sameSet&&v&&after[i]&&before[i]===after[i]));
    return next;
  }
  function options(part,type,kind) {
    const p=gear.parts[part];
    if(kind==='sub')return p.sub;
    if(type==='宝墟')return p.baoxu;
    if(type==='幽墟')return [...new Set([...p.youxuFixed,...p.youxuRandom])];
    return [...new Set([...p.baoxu,...p.youxuFixed,...p.youxuRandom])];
  }
  function fixedMain(part,type) {
    if(type==='宝墟')return [...gear.parts[part].baoxu];
    if(type==='幽墟')return [...gear.parts[part].youxuFixed];
    return [];
  }
  function variableMainOptions(part,type) {
    if(type==='宝墟')return [];
    if(type==='幽墟')return [...new Set(gear.parts[part].youxuRandom)];
    return options(part,type,'main');
  }
  function normalizeMain(part,type,value) {
    if(type==='宝墟')return '';
    if(type==='幽墟'&&(!value||(fixedMain(part,type).includes(value)&&!variableMainOptions(part,type).includes(value))))return variableMainOptions(part,type)[0]||'';
    return value;
  }
  window.FHL_PLANS={parts,types,key,blank,make,defaults,load,normalize,terms,progress,complete,summarize,updateRow,options,fixedMain,variableMainOptions,normalizeMain,windflower};
})();

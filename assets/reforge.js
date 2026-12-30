(() => {
  'use strict';
  const data=window.FHL_DATA, model=window.FHL_PLANS, {esc,icon,avatar}=window.FHL_UI;
  const $=id=>document.getElementById(id), editor=$('editor'), body=$('editor-body'), confirmBox=$('confirm');
  const {parts,types,key,windflower}=model;
  let state, selected='all', filter='all', edit=null, toastTimer, storage='ready';
  try {
    const hadCurrent=localStorage.getItem(key)!==null, hadLegacy=localStorage.getItem('wcfhl-lingqi-todo-v1')!==null;
    state=model.load(localStorage);
    storage=hadCurrent?'saved':hadLegacy?'migration':'new';
    if(storage==='migration')save();
  } catch { state=model.defaults(); storage='unreadable'; }
  const find=id=>state.chars.find(c=>c.id===id);
  const percent=(n,d)=>d?Math.round(n/d*100):0;
  const count=(c)=>model.summarize(c.items);
  const suite=(c)=>c.items.every(r=>r.set===c.items[0].set&&r.type===c.items[0].type)?c.items[0].set:'';
  function toast(message,error=false){
    const node=$('toast');
    node.innerHTML=icon(error?'warning':'check')+'<span>'+esc(message)+'</span>';
    node.classList.toggle('is-error',error);
    node.classList.add('show'); clearTimeout(toastTimer);
    toastTimer=setTimeout(()=>node.classList.remove('show'),2600);
  }
  function save(){
    try{localStorage.setItem(key,JSON.stringify(state));storage='saved';return true}
    catch{storage='failed';return false}
  }
  function drawStats(){
    const stats=model.summarize(state.chars.flatMap(c=>c.items));
    const {total,done,parts:finished}=stats;
    const n=state.chars.length*parts.length;
    $('overview').innerHTML='<div class="stat"><span>词条达成</span><strong>'+done+' / '+total+'</strong><progress aria-label="词条达成进度" value="'+done+'" max="'+(total||1)+'"></progress></div><div class="stat"><span>部位完成</span><strong>'+finished+' / '+n+'</strong></div><div class="stat"><span>名士</span><strong>'+state.chars.length+' 位</strong></div>';
  }
  function drawNav(){
    const nav=$('plan-nav');
    nav.innerHTML='<button type="button" class="plan-link" data-select="all" aria-pressed="'+(selected==='all')+'"><span class="avatar">'+icon('people')+'</span><span>全部名士</span></button>'+state.chars.map(c=>{
      const {total,done}=count(c);
      return '<button type="button" class="plan-link" data-select="'+esc(c.id)+'" aria-pressed="'+(selected===c.id)+'">'+avatar(c.name)+'<span>'+esc(c.name)+'</span><span class="plan-progress">'+(total?percent(done,total)+'%':'—')+'</span></button>';
    }).join('');
    $('count').textContent=state.chars.length+' 位';
    const note=$('save');
    note.classList.toggle('bad',['failed','unreadable'].includes(storage));
    note.textContent=storage==='unreadable'?'无法读取本地清单，可导入 JSON 备份。':storage==='failed'?'无法保存到浏览器，请导出备份。':'保存在当前浏览器';
  }
  function checkbox(c,r,t,i,fieldLabel){
    if(!t)return '<span class="term unset">'+(i===0?'未设置':'—')+'</span>';
    return '<label class="term"><input type="checkbox" data-tick="'+i+'" aria-label="'+esc(c.name+' '+r.part+' '+(fieldLabel||(i?'辅灵韵 '+i:'主灵韵'))+' '+t)+'"'+(r.checked[i]?' checked':'')+'><span>'+esc(t)+'</span></label>';
  }
  function drawRow(c,r){
    const p=model.progress(r);
      const partImage=data.gear.partImages?.[r.set]?.[r.part];
      const itemName=data.gear.partNames?.[r.set]?.[r.part]||r.set+'·'+r.part;
      const fixed=model.fixedMain(r.part,r.type);
      const mainTerms=fixed.map(value=>'<span class="fixed-term">'+esc(value)+'</span>');
      if(r.type!=='宝墟')mainTerms.push(checkbox(c,r,r.main,0,fixed.length===2?'主灵韵 3':'主灵韵目标'));
      while(mainTerms.length<3)mainTerms.push('<span class="main-slot-empty" aria-hidden="true"></span>');
      return '<div class="gear-row'+(model.complete(r)?' is-done':'')+'" data-row="'+esc(r.part)+'"><div class="part">'+(partImage?'<img class="gear-part-icon" src="'+esc(window.FHL_UI.sitePath(partImage))+'" width="34" height="34" alt="">':'')+'<span class="part-name" title="'+esc(itemName)+'">'+esc(itemName)+'</span>'+(r.set?'<span class="tag" title="'+esc(r.type+' '+r.set)+'">'+esc(r.set)+'</span>':'')+'</div><div class="main-terms" role="group" aria-label="主灵韵">'+mainTerms.join('')+'</div><div class="terms">'+r.sub.map((t,i)=>checkbox(c,r,t,i+1)).join('')+'</div><span class="row-progress" aria-label="部位进度">'+(p.total?p.done+'/'+p.total:'—')+'</span><button type="button" class="icon-button" data-edit-row="'+esc(r.part)+'" title="编辑'+esc(r.part)+'" aria-label="编辑'+esc(c.name+r.part)+'">'+icon('edit')+'</button>'+(r.note?'<p class="row-note">'+esc(r.note)+'</p>':'')+'</div>';
  }
  function drawGroups(){
    const current=find(selected);
    $('scope').textContent=current?.name||'全部名士';
    document.querySelectorAll('[data-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.filter===filter)));
    const chars=current?[current]:state.chars;
    $('groups').innerHTML=chars.map(c=>{
      const rows=c.items.filter(r=>filter==='all'||model.complete(r)===(filter==='done'));
      if(!rows.length)return '';
      const set=suite(c);
      const hasChecks=c.items.some(r=>r.checked.some(Boolean));
      const setImage=data.gear.setImages?.[set]||'';
      return '<article class="panel plan-group" data-plan="'+esc(c.id)+'"><header class="panel-header group-head"><div class="group-name">'+avatar(c.name)+'<h3>'+esc(c.name)+'</h3>'+(set?'<span class="plan-suite">'+(setImage?'<img class="plan-set-icon" src="'+esc(window.FHL_UI.sitePath(setImage))+'" width="32" height="32" alt="">':'')+'<span class="pill">'+esc(set)+'</span></span>':'')+'</div><button type="button" class="button small" data-edit-plan>'+icon('edit')+' 编辑计划</button></header>'+(c.note?'<p class="plan-note">'+esc(c.note)+'</p>':'')+'<div class="table-head" aria-hidden="true"><span>部位 / 套装</span><span class="main-term-head"><span>主灵韵 1</span><span>主灵韵 2</span><span>主灵韵 3</span></span><span>辅灵韵</span><span>达成</span></div><div>'+rows.map(r=>drawRow(c,r)).join('')+'</div>'+(hasChecks?'<footer class="group-footer"><button type="button" class="link-button" data-clear>清空勾选</button></footer>':'')+'</article>';
    }).join('')||'<div class="panel empty">'+(state.chars.length?'<p>没有符合条件的部位。</p><button class="button small" type="button" data-filter="all">查看全部</button>':'<p>还没有名士配装计划。</p><button type="button" class="button small" data-add>添加名士</button>')+'</div>';
  }
  function render(){drawStats();drawNav();drawGroups()}
  function preserveFocus(selector,active=true){
    if(active) document.querySelector(selector)?.focus({preventScroll:true});
  }
  const escSel=value=>CSS.escape(value);
  function formField(title,html){return '<label class="field"><span>'+title+'</span>'+html+'</label>'}
  function options(list,selected,empty='未指定'){return list.map(v=>'<option value="'+esc(v)+'"'+(v===selected?' selected':'')+'>'+esc(v||empty)+'</option>').join('')}
  function setFields(type){
    return '<div class="fields">'+formField('套装类别','<select id="suite-type">'+options(types,type)+'</select>')+'<div class="field" id="set-field"></div></div>';
  }
  function getSet(){return $('suite-set').value.trim()}
  function wireSets(set,callback){
    const typeSelect=$('suite-type');
    function draw(value){
      const list=data.gear.sets[typeSelect.value];
      $('set-field').innerHTML='<label for="suite-set">套装</label>'+(list?'<select id="suite-set">'+options(['',...new Set([...list,...(value?[value]:[])])],value)+'</select>':'<input id="suite-set" maxlength="40" value="'+esc(value)+'" placeholder="输入套装名称">');
      $('suite-set').addEventListener('change',()=>callback?.(typeSelect.value));
    }
    draw(set);
    typeSelect.addEventListener('change',()=>{draw('');callback?.(typeSelect.value)});
  }
  function picker(part,type,kind,id,value,label){
    const pool=kind==='main'?model.variableMainOptions(part,type):model.options(part,type,kind);
    const custom=Boolean(value&&!pool.includes(value));
    return '<div class="field"><label for="'+id+'">'+label+'</label><select class="term-select" id="'+id+'" data-kind="'+kind+'"><option value="">未设置</option>'+options(pool,value)+'<option value="@manual"'+(custom?' selected':'')+'>'+ '手动输入…</option></select><input class="custom-term" id="'+id+'-manual" aria-label="手动输入'+label+'" maxlength="50" value="'+esc(custom?value:'')+'"'+(custom?'':' hidden')+'></div>';
  }
  function readTerm(id){const field=$(id);return field?(field.value==='@manual'?$(id+'-manual').value:field.value).trim():''}
  function drawTerms(r,type){
    const fixed=model.fixedMain(r.part,type);
    const mainFields=fixed.map((value,index)=>'<div class="field"><span>主灵韵 '+(index+1)+'</span><span class="fixed-term">'+esc(value)+'</span></div>');
    if(type!=='宝墟')mainFields.push(picker(r.part,type,'main','main-term',r.main,type==='幽墟'?'主灵韵 3':'主灵韵目标'));
    const subFields=r.sub.map((value,index)=>picker(r.part,type,'sub','sub-term-'+(index+1),value,'辅灵韵 '+(index+1)));
    const fields=$('term-fields');
    fields.innerHTML='<div class="fields main-term-editor" role="group" aria-label="主灵韵">'+mainFields.join('')+'</div><div class="fields" role="group" aria-label="辅灵韵">'+subFields.join('')+'</div>';
    fields.querySelectorAll('.term-select').forEach(s=>s.addEventListener('change',()=>{
      const input=$(s.id+'-manual');input.hidden=s.value!=='@manual';if(!input.hidden)input.focus();
    }));
  }
  function show(el,pointer){el.classList.toggle('pointer-open',Boolean(pointer));el.showModal()}
  function inputError(message){
    const detail=$('confirm-detail'), node=$('confirm'), title=$('confirm-title'),action=$('confirm-action');
    title.textContent='请检查辅灵韵目标';detail.textContent=message;action.textContent='知道了';action.value='accept';
    const cancel=node.querySelector('[value="cancel"]');cancel.textContent='返回修改';
    node.addEventListener('close',()=>{cancel.textContent='取消';action.textContent='';action.value='accept';node.returnValue='';if(editor.open)editor.focus()},{once:true});
    show(node,false);
  }
  function openPerson(c,requestedName='',pointer=false){
    edit={id:c?.id};
    $('editor-title').textContent=c?'编辑名士计划':'添加名士';
    $('delete').hidden=!c;
    const set=c?suite(c):'', type=set?c.items[0].type:'自定义';
    const name=esc(c?.name||requestedName);
    body.innerHTML='<div class="field"><label for="plan-name">名士名称</label><input id="plan-name" maxlength="40" required value="'+name+'" placeholder="搜索名士或手动输入" autocomplete="off"'+(c?'':' autofocus')+'></div>'+(c?'':'<div id="name-results" class="name-results" aria-label="图鉴名士"></div><p id="name-hint" class="hint" role="status"></p>')+setFields(type)+(c?'<label class="apply-suite"><input type="checkbox" id="apply-suite">将套装应用到全部五个部位</label><p class="hint">可以在清单里单独编辑部位。套装变化会清空受影响部位的勾选。</p>':'<p class="hint">宝墟每件灵器固定三条主灵韵。幽墟固定两条，并选择一条随机主灵韵。</p>')+formField('备注','<textarea id="plan-note" maxlength="500" placeholder="选填">'+esc(c?.note||'')+'</textarea>');
    wireSets(set,()=>{if(c)$('apply-suite').checked=true});
    if(!c){
      const field=$('plan-name'), results=$('name-results'), hint=$('name-hint');
      function suggest(){
        const q=field.value.trim();
        const choices=q?data.people.filter(p=>p.name.includes(q)):data.people;
        results.innerHTML=choices.map(p=>'<button type="button" class="plan-link" data-name="'+esc(p.name)+'">'+avatar(p.name)+'<span>'+esc(p.name)+'</span><span class="plan-progress">'+esc(p.rank||'')+'</span></button>').join('');
        results.hidden=!choices.length;
        results.scrollTop=0;
        hint.textContent=choices.length?'从图鉴选择，或直接填写名称。':'没有匹配的名士，可用当前名称保存。';
      }
      suggest();
      field.addEventListener('input',suggest);
      results.addEventListener('click',e=>{const b=e.target.closest('[data-name]');if(!b)return;field.value=b.dataset.name;results.hidden=true;field.focus()});
    }
    show(editor,pointer);
  }
  function openRow(c,part,pointer){
    const r=c.items.find(x=>x.part===part);
    edit={id:c.id,part};
    $('editor-title').textContent=c.name+' / '+part;
    $('delete').hidden=true;
    body.innerHTML=setFields(r.type)+'<div id="term-fields" class="term-fields"></div>'+formField('部位备注','<textarea id="row-note" maxlength="500" placeholder="选填">'+esc(r.note)+'</textarea>');
    drawTerms(r,r.type);
    wireSets(r.set,type=>{
      const keep={part,main:readTerm('main-term')||model.variableMainOptions(part,type)[0]||'',sub:r.sub.map((_,i)=>readTerm('sub-term-'+(i+1)))};
      drawTerms(keep,type);
    });
    show(editor,pointer);
  }
  function confirmAction(title,message,label,pointer){
    $('confirm-title').textContent=title; $('confirm-detail').textContent=message; $('confirm-action').textContent=label;
    confirmBox.returnValue=''; show(confirmBox,pointer);
    return new Promise(resolve=>confirmBox.addEventListener('close',()=>resolve(confirmBox.returnValue==='accept'),{once:true}));
  }
  $('editor-form').addEventListener('submit',e=>{
    e.preventDefault();
    const c=find(edit.id), part=edit.part;
    if(c&&part){
      const i=c.items.findIndex(r=>r.part===part), old=c.items[i],sub=old.sub.map((_,j)=>readTerm('sub-term-'+(j+1)));
      if(sub.filter(value=>value===windflower).length>2){inputError('每个部位最多只能设置两条忘川风华。请移除多出的风华后再保存。');return}
      c.items[i]=model.updateRow(old,{type:$('suite-type').value,set:getSet(),main:readTerm('main-term'),sub,note:$('row-note').value.trim()});
      c.set=suite(c);
    }else{
      const nameField=$('plan-name'),name=nameField.value.trim(),note=$('plan-note').value.trim(),type=$('suite-type').value,set=getSet();
      if(!name){nameField.setCustomValidity('请输入名士名称');nameField.reportValidity();nameField.addEventListener('input',()=>nameField.setCustomValidity(''),{once:true});return}
      if(c){
        c.name=name; c.note=note;
        if($('apply-suite').checked){c.items=c.items.map(r=>model.updateRow(r,{type,set}));c.set=set}
      }else{
        if(state.chars.length>=150){toast('清单最多可保存 150 位名士。',true);return}
        const id=globalThis.crypto?.randomUUID?.()||'c'+Date.now()+Math.random().toString(36).slice(2);
        state.chars.push(model.make(id,name,type,set,note));selected=id;filter='all';
      }
    }
    editor.close(); const ok=save();render();
    if(part) preserveFocus('[data-plan="'+escSel(c.id)+'"] [data-edit-row="'+escSel(part)+'"]');
    else if(c) preserveFocus('[data-plan="'+escSel(c.id)+'"] [data-edit-plan]');
    else preserveFocus('[data-select="'+escSel(selected)+'"]');
    toast(ok?'计划已保存':'计划暂存于本页，请导出备份',!ok);
  });
  $('delete').addEventListener('click',async e=>{
    const c=find(edit.id);if(!c)return;
    if(await confirmAction('删除 '+c.name+' 的计划？','该名士的所有部位设置和勾选进度都会删除。','删除计划',e.detail>0)){
      state.chars=state.chars.filter(x=>x.id!==c.id);if(selected===c.id)selected='all';
      editor.close();const ok=save();render();$('add').focus();toast(ok?'计划已删除':'未能保存，请导出备份',!ok);
    }
  });
  $('groups').addEventListener('change',e=>{
    const b=e.target.closest('[data-tick]');if(!b)return;
    const id=b.closest('[data-plan]').dataset.plan, part=b.closest('[data-row]').dataset.row, i=+b.dataset.tick;
    const r=find(id)?.items.find(x=>x.part===part);if(!r||!model.terms(r)[i])return;
    r.checked[i]=b.checked;const active=b===document.activeElement;
    const ok=save();render();if(active){const replacement=document.querySelector('[data-plan="'+escSel(id)+'"] [data-row="'+escSel(part)+'"] [data-tick="'+i+'"]');(replacement||document.querySelector('.list-toolbar [data-filter="'+filter+'"]'))?.focus({preventScroll:true})}
    if(!ok)toast('无法保存到浏览器，请导出备份。',true);
  });
  document.addEventListener('click',async e=>{
    const b=e.target.closest('button');
    if(!e.target.closest('#backup'))$('backup').open=false;
    if(!b)return;
    if(b.hasAttribute('data-dismiss')){editor.close();return}
    if(b.id==='add'||b.hasAttribute('data-add')){openPerson(null,'',e.detail>0);return}
    if(b.dataset.select!==undefined){const value=b.dataset.select;selected=value;drawNav();drawGroups();preserveFocus('[data-select="'+escSel(value)+'"]');return}
    if(b.dataset.filter){filter=b.dataset.filter;drawGroups();preserveFocus('.list-toolbar [data-filter="'+filter+'"]');return}
    const c=find(b.closest('[data-plan]')?.dataset.plan);
    if(!c)return;
    if(b.hasAttribute('data-edit-plan')){openPerson(c,'',e.detail>0);return}
    if(b.dataset.editRow){openRow(c,b.dataset.editRow,e.detail>0);return}
    if(b.hasAttribute('data-clear')&&await confirmAction('清空 '+c.name+' 的勾选？','套装、灵韵目标和备注都会保留。','清空勾选',e.detail>0)){
      c.items.forEach(r=>r.checked.fill(false));const ok=save();render();preserveFocus('[data-plan="'+escSel(c.id)+'"] [data-edit-plan]');toast(ok?'勾选已清空':'未能保存，请导出备份',!ok);
    }
  });
  $('import').addEventListener('click',()=>{$('backup').open=false;$('file').click()});
  $('export').addEventListener('click',()=>{
    $('backup').open=false;
    const url=URL.createObjectURL(new Blob([JSON.stringify(state,null,2)],{type:'application/json'})),a=document.createElement('a');
    a.href=url;a.download='忘川洗练清单_'+new Date().toISOString().slice(0,10)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1500);
    toast('清单已导出');
  });
  $('restore-default').addEventListener('click',async()=>{
    $('backup').open=false;
    if(!await confirmAction('恢复默认清单？','这会替换当前清单，只保留嬴政的踏破计划。建议先导出备份。','恢复默认清单',false))return;
    state=model.defaults();selected='all';filter='all';const ok=save();render();
    toast(ok?'已恢复嬴政踏破默认清单':'未能保存默认清单，请检查浏览器存储',!ok);
  });
  $('file').addEventListener('change',async()=>{
    const f=$('file').files[0]; if(!f)return;
    $('file').value='';
    try{
      if(f.size>2_000_000)throw Error('JSON 文件超过 2 MB。');
      let contents;try{contents=JSON.parse((await f.text()).replace(/^\uFEFF/,''))}catch{throw Error('无法读取 JSON，请选择清单备份文件。')}
      const next=model.normalize(contents);
      if(await confirmAction('导入清单？','将导入 '+next.chars.length+' 位名士，替换当前清单。','确认导入',false)){
        state=next;selected='all';filter='all';const ok=save();render();toast(ok?'清单已导入':'清单已载入，请另行导出备份',!ok);
      }
    }catch(e){toast(e.message,true)}
  });
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('backup').open){$('backup').open=false;$('backup').querySelector('summary').focus()}});
  render();
  const query=new URLSearchParams(location.search), requested=data.people.find(p=>p.name===query.get('person'));
  if(requested||query.get('add')==='1')openPerson(null,requested?.name||'');
})();

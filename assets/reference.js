(() => {
  'use strict';
  const data=window.FHL_DATA || {}, {esc,icon,sitePath}=window.FHL_UI, $=id=>document.getElementById(id);
  const search=$('people-search');
  if (search) {
    const roster=Array.isArray(data.people)?data.people:[];
    const imageKinds=[['avatar','头像'],['card','卡面'],['standing','立绘']];
    const filterBox=$('people-filters'),assetFilters=$('asset-filters'),toggle=$('asset-filter-toggle'),rankFilter=$('rank-filter');
    const imageFor=(person,kind)=>{
      const image=person.images?.[kind];
      return image?.src?image:kind==='avatar'&&person.avatar?{src:person.avatar}:null;
    };
    const records=roster.map((p,i)=>({
      p,number:p.index??i+1,
      query:[p.name,...(Array.isArray(p.aliases)?p.aliases:[])].join(' ').toLocaleLowerCase(),
      images:Object.fromEntries(imageKinds.map(([kind])=>[kind,imageFor(p,kind)])),
    }));
    const avatarFor=(p,avatar)=>avatar?'<img class="avatar person-avatar" src="'+esc(sitePath(avatar.src))+'" width="56" height="56" loading="lazy" alt="'+esc(p.name)+'头像">':'<span class="avatar avatar-missing" role="img" aria-label="缺少'+esc(p.name)+'头像">'+icon('warning')+'</span>';
    const setExpanded=expanded=>{
      toggle.setAttribute('aria-expanded',String(expanded));
      assetFilters.hidden=!expanded;
    };
    const isInDropdown=target=>toggle.contains(target)||assetFilters.contains(target);
    toggle.addEventListener('click',()=>setExpanded(assetFilters.hidden));
    filterBox.addEventListener('keydown',event=>{
      if(event.key!=='Escape'||assetFilters.hidden)return;
      event.preventDefault();
      setExpanded(false);
      toggle.focus();
    });
    filterBox.addEventListener('focusout',event=>{
      if(!assetFilters.hidden&&event.relatedTarget&&isInDropdown(event.target)&&!isInDropdown(event.relatedTarget))setExpanded(false);
    });
    document.addEventListener('pointerdown',event=>{
      if(!assetFilters.hidden&&!isInDropdown(event.target))setExpanded(false);
    });
    const render=()=>{
      const q=search.value.trim().toLocaleLowerCase(),rank=rankFilter.value;
      const filters=imageKinds.map(([kind,label])=>({kind,label,state:assetFilters.querySelector('input[name="'+kind+'"]:checked')?.value??'with'}));
      const list=records.filter(({p,query,images})=>(!q||query.includes(q))&&(!rank||p.rank===rank)&&filters.every(({kind,state})=>state==='any'||Boolean(images[kind])===(state==='with')));
      $('people-count').textContent='显示 '+list.length+' 位名士';
      $('asset-filter-summary').textContent=filters.map(({label,state})=>state==='any'?label+'任意':(state==='with'?'有':'无')+label).join(' · ');
      $('people-list').innerHTML=list.map(({p,number,images})=>{
        const aliases=Array.isArray(p.aliases)&&p.aliases.length?'<small class="person-alias">别名：'+esc(p.aliases.join('、'))+'</small>':'';
        const actions=imageKinds.some(([kind])=>images[kind])?'<span class="person-actions"><button class="button small gallery-open" type="button" data-gallery="'+esc(p.name)+'" aria-label="预览'+esc(p.name)+'的素材">'+icon('image')+'<span class="gallery-label">预览</span></button></span>':'';
        return '<article class="person"><span class="person-number" aria-label="目录编号 '+number+'">'+String(number).padStart(2,'0')+'</span>'+avatarFor(p,images.avatar)+'<div class="person-info"><strong>'+esc(p.name)+'</strong><small>'+esc(p.rank||'品级未核实')+'</small>'+aliases+'</div>'+actions+'</article>';
      }).join('')||'<p class="empty">没有符合条件的名士。试试调整筛选或搜索条件。</p>';
    };
    $('people-total').textContent=roster.length+' 位';
    search.addEventListener('input',render);
    rankFilter.addEventListener('change',render);
    assetFilters.addEventListener('change',render);
    $('asset-filter-reset').addEventListener('click',()=>{
      for(const input of assetFilters.querySelectorAll('input[type="radio"]'))input.checked=input.defaultChecked;
      render();
    });
    render();
    const gallery=$('gallery'),galleryTitle=$('gallery-title'),galleryBody=$('gallery-body');
    const close=()=>{if(gallery?.open)gallery.close()};
    if (gallery && galleryTitle && galleryBody && gallery.querySelectorAll) $('people-list').addEventListener('click',event=>{
      const button=event.target.closest('[data-gallery]');
      if(!button)return;
      const record=records.find(({p})=>p.name===button.dataset.gallery);
      if(!record)return;
      const {p,images}=record;
      galleryTitle.textContent=p.name+' · '+(p.rank||'名士');
      galleryBody.innerHTML=imageKinds.filter(([key])=>images[key]).map(([key,label])=>{
        const image=images[key];
        const src=esc(sitePath(image.src));
        const size=image.width&&image.height?' width="'+esc(image.width)+'" height="'+esc(image.height)+'"':'';
        return '<section class="gallery-item"><h3>'+label+'</h3><a class="gallery-image gallery-image-'+key+'" href="'+src+'" target="_blank" rel="noopener"><img src="'+src+'"'+size+' alt="'+esc(p.name+label)+'"></a>'+(size?'<p>'+esc(image.layer)+'<span>'+esc(image.width)+' × '+esc(image.height)+'</span></p>':'')+'</section>';
      }).join('');
      if(!galleryBody.innerHTML)return;
      gallery.showModal();
    });
    if (gallery && gallery.querySelectorAll) {
      gallery.addEventListener('click',event=>{if(event.target===gallery)close()});
      gallery.querySelectorAll('[data-dismiss]').forEach(button=>button.addEventListener('click',close));
    }
  }
  if ($('set-list')) {
    const groups=Object.entries(data.gear.sets),parts=data.gear.parts;
    $('set-count').textContent=groups.reduce((n,[,sets])=>n+sets.length,0)+' 套';
    const setImage=name=>data.gear.setImages?.[name]?'<img class="set-icon" src="'+esc(sitePath(data.gear.setImages[name]))+'" width="38" height="38" alt="">':'';
    const categoryButtons=$('gear-categories');
    categoryButtons.innerHTML=groups.map(([type,sets],index)=>'<button type="button" class="gear-category" data-category="'+esc(type)+'" aria-pressed="'+(index===0)+'"><span>'+esc(type)+'</span><span class="gear-category-count">'+sets.length+' 套</span></button>').join('');
    let selectedType=groups[0][0],selectedSet=groups[0][1][0],selectedPart=Object.keys(parts)[0];
    const renderSets=()=>{
      const names=data.gear.sets[selectedType]||[];
      $('set-list').setAttribute('aria-label',selectedType+' 套装，共 '+names.length+' 套');
      $('gear-selection-note').textContent='选中套装后，点击灵器查看部位词条。';
      $('set-list').innerHTML='<ul class="set-terms">'+names.map(name=>'<li class="set-card"><button class="set-choice" type="button" data-set="'+esc(name)+'" aria-pressed="'+(name===selectedSet)+'" aria-label="选择'+esc(name)+'套灵器">'+setImage(name)+'<span>'+esc(name)+'</span></button></li>').join('')+'</ul>';
      for(const button of categoryButtons.children)button.setAttribute('aria-pressed',String(button.dataset.category===selectedType));
    };
    function show(part) {
      selectedPart=part;
      $('part-heading').textContent=selectedSet;
      $('gear-detail-type').textContent=selectedType;
      $('gear-detail-icon').innerHTML=setImage(selectedSet);
      const p=parts[part];
      $('part-illustrations').setAttribute('aria-label',selectedSet+' 五个灵器部位');
      $('part-illustrations').innerHTML=Object.keys(parts).map(name=>{const itemName=data.gear.partNames?.[selectedSet]?.[name]||selectedSet+'·'+name;return '<button type="button" class="part-illustration'+(name===selectedPart?' is-current':'')+'" data-part="'+esc(name)+'" aria-pressed="'+(name===selectedPart)+'" aria-label="查看'+esc(itemName)+'词条"><img src="'+esc(sitePath(data.gear.partImages?.[selectedSet]?.[name]||''))+'" width="54" height="54" alt=""><span>'+esc(itemName)+'</span></button>'}).join('');
      const rows=selectedType==='宝墟'?[['宝墟主灵韵',p.baoxu],['辅灵韵词条',p.sub]]:[['幽墟固定主灵韵',p.youxuFixed],['幽墟随机主灵韵',p.youxuRandom],['辅灵韵词条',p.sub]];
      const selectedItemName=data.gear.partNames?.[selectedSet]?.[selectedPart]||selectedSet+'·'+selectedPart;
      $('part-info').innerHTML='<h3 class="part-info-heading">'+esc(selectedItemName)+'</h3><dl>'+rows.map(([label,terms])=>'<div><dt>'+label+'</dt><dd><ul class="chips">'+terms.map(t=>'<li class="tag">'+esc(t)+'</li>').join('')+'</ul></dd></div>').join('')+'</dl>';
    }
    categoryButtons.addEventListener('click',event=>{const button=event.target.closest('[data-category]');if(!button||button.dataset.category===selectedType)return;selectedType=button.dataset.category;selectedSet=data.gear.sets[selectedType][0];renderSets();show(selectedPart)});
    $('set-list').addEventListener('click',event=>{const button=event.target.closest('[data-set]');if(!button)return;selectedSet=button.dataset.set;renderSets();show(selectedPart);$('gear-preview').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'nearest'})});
    $('part-illustrations').addEventListener('click',event=>{const button=event.target.closest('[data-part]');if(button)show(button.dataset.part)});
    renderSets();show(selectedPart);
  }
})();

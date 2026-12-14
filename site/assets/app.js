(function(){
  var root=document.documentElement;
  var btn=document.querySelector('.theme-btn');
  if(btn)btn.addEventListener('click',function(){
    var dark=root.dataset.theme?root.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme=dark?'light':'dark';
    try{localStorage.setItem('theme',root.dataset.theme)}catch(e){}
  });

  // 阅读进度条和目录高亮
  var bar=document.querySelector('.progress span');
  var prose=document.querySelector('.prose');
  if(bar&&prose){
    var links=[].slice.call(document.querySelectorAll('.toc a'));
    var heads=links.map(function(a){return document.getElementById(decodeURIComponent(a.hash.slice(1)))}).filter(Boolean);
    var tick=function(){
      var r=prose.getBoundingClientRect(),h=r.height-innerHeight;
      bar.style.width=Math.max(0,Math.min(1,-r.top/(h>0?h:1)))*100+'%';
      var cur=null;heads.forEach(function(el){if(el.getBoundingClientRect().top<120)cur=el.id});
      links.forEach(function(a){a.classList.toggle('on',decodeURIComponent(a.hash.slice(1))===cur)});
    };
    addEventListener('scroll',tick,{passive:true});tick();
  }

  // 首页：专题筛选和搜索
  var months=document.getElementById('months');
  if(!months)return;
  var topic='';
  var filters=[].slice.call(document.querySelectorAll('.filter'));
  function applyTopic(){
    [].forEach.call(months.querySelectorAll('.month'),function(sec){
      var shown=0;
      [].forEach.call(sec.querySelectorAll('.post-item'),function(li){
        var ok=!topic||(' '+li.dataset.topics).indexOf(' '+topic+' ')>=0;
        li.hidden=!ok;if(ok)shown++;
      });
      sec.hidden=!shown;
    });
  }
  filters.forEach(function(b){b.addEventListener('click',function(){
    filters.forEach(function(x){x.classList.remove('on')});b.classList.add('on');
    topic=b.dataset.topic;applyTopic();
  })});

  var q=document.getElementById('q'),out=document.getElementById('results'),data=null;
  function esc(s){return s.replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function run(){
    var v=q.value.trim().toLowerCase();
    if(!v){out.hidden=true;months.hidden=false;return}
    if(!data){fetch('search.json').then(function(r){return r.json()}).then(function(d){data=d;run()});return}
    var words=v.split(/\s+/);
    var hits=data.filter(function(p){var t=(p.t+' '+p.s+' '+p.e).toLowerCase();return words.every(function(w){return t.indexOf(w)>=0})});
    months.hidden=true;out.hidden=false;
    out.innerHTML=hits.length?'<p class="page-sub">找到 '+hits.length+' 篇</p><ul class="post-list">'+hits.slice(0,80).map(function(p){
      return '<li class="post-item"><a class="post-link" href="'+p.u+'"><div class="post-meta">'+(p.o?'<span class="chip chip-old">旧文</span>':'<time>'+p.d+'</time>')+'</div><h3 class="post-title">'+esc(p.t)+'</h3><p class="post-sum">'+esc(p.s)+'</p></a></li>'
    }).join('')+'</ul>':'<p class="empty">没有找到相关文章，换个词试试。</p>';
  }
  var timer;q.addEventListener('input',function(){clearTimeout(timer);timer=setTimeout(run,120)});
})();

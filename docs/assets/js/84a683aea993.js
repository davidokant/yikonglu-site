(function(){var O=document.getElementById('ywk');if(!O)return;var L=JSON.parse(O.dataset.l),Z=JSON.parse(O.dataset.z),B=O.querySelector('.ywkb'),NS='http://www.w3.org/2000/svg';
O.querySelector('.ywkt').textContent=L[1];O.querySelector('.ywko').textContent=L[2];O.querySelector('.ywkx').textContent='× '+L[3];
function el(n,a,p){var e=document.createElementNS(NS,n);for(var k in a)e.setAttribute(k,a[k]);if(p)p.appendChild(e);return e}
var T0=null;function shut(){O.hidden=true;B.textContent='';document.documentElement.classList.remove('ywkon');if(T0&&T0.focus)try{T0.focus({preventScroll:true})}catch(e){}T0=null}
O.querySelector('.ywkx').onclick=shut;O.addEventListener('click',function(e){if(e.target===O||e.target===B)shut()});addEventListener('keydown',function(e){if(O.hidden)return;if(e.key==='Escape')shut();else if(e.key==='Tab'){var f=[].slice.call(O.querySelectorAll('a[href],button')),i=f.indexOf(document.activeElement);if(e.shiftKey){if(i<=0){e.preventDefault();f[f.length-1].focus()}}else if(i<0||i===f.length-1){e.preventDefault();f[0].focus()}}});
document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.pg[data-k]');if(!a||e.ctrlKey||e.metaKey||e.shiftKey)return;e.preventDefault();
var K=JSON.parse(a.dataset.k),zs=a.dataset.zs==='1',pgs=[],first=null;K.forEach(function(b){if(pgs.indexOf(b[0])<0)pgs.push(b[0])});B.textContent='';O.querySelector('.ywko').href=a.href;
pgs.forEach(function(pg){var sz=Z[pg],W=sz[0],H=sz[1],u=a.href.replace(/p(\d+)\.jpg(\?[^#]*)?/,function(m,n){return +n===pg?m:'p'+('00'+pg).slice(-3)+'.jpg'}),f=document.createElement('figure');B.appendChild(f);
var sv=el('svg',{viewBox:'0 0 '+W+' '+H,role:'img'},f);el('image',{href:u,width:W,height:H},sv);var d='M0 0H'+W+'V'+H+'H0Z';
K.forEach(function(b){if(b[0]!==pg)return;d+='M'+b[1]+' '+b[2]+'v'+b[4]+'h'+b[3]+'v'+(-b[4])+'Z'});el('path',{d:d,'fill-rule':'evenodd','class':'ywkm'},sv);
K.forEach(function(b){if(b[0]!==pg)return;var r=el('rect',{x:b[1],y:b[2],width:b[3],height:b[4],'class':'ywkr'},sv);if(!first)first=r});
if(zs&&pg===K[0][0]){var b=K[0],t=el('text',{x:b[1]+b[3]+30,y:b[2]+6,'class':'ywkl','writing-mode':'tb'},sv);t.textContent=L[0]}
var c=document.createElement('figcaption');c.textContent=(document.documentElement.lang.indexOf('zh')===0?'原页 ':'p. ')+pg;f.appendChild(c)});
O.hidden=false;document.documentElement.classList.add('ywkon');T0=a;O.querySelector('.ywkx').focus({preventScroll:true});if(first)setTimeout(function(){first.scrollIntoView({block:'center',inline:'center'})},60)})})()

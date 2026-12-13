(function(){
var F=document.querySelector("figure.yuanwen .dztools"),PN=document.querySelector("nav.pn");if(!F||!PN)return;
var mq=matchMedia("(max-width:760px)"),lg=document.documentElement.lang||"",hz=/hant/i.test(lg),en=/^en/.test(lg),ja=/^ja/.test(lg);
var T=en?["Contents","Prev","Next","Slow","Done today","Hide","Play","Pause"]:ja?["目次","前へ","次へ","ゆっくり","今日は完了","しまう","再生","一時停止"]:hz?["目錄","上一章","下一章","慢","今日完成","收起","播放","暫停"]:["目录","上一章","下一章","慢","今日完成","收起","播放","暂停"];
var cr=document.querySelectorAll(".crumb a"),toc=cr.length>1?cr[1]:cr[cr.length-1];
var pv=document.querySelector("a.pncard.prev"),nx=document.querySelector("a.pncard.next");
var bar=document.createElement("div");bar.id="ykdb";bar.className="ykdb";bar.setAttribute("role","toolbar");
function cell(tag,cls,txt,href){var e=document.createElement(tag);e.className="dbc "+cls;if(tag==="a"){if(href)e.href=href;else e.setAttribute("aria-disabled","true")}else e.type="button";e.innerHTML=txt;return e}
var IP='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>',IS='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h4v14H7zM13 5h4v14h-4z"/></svg>';
var cT=cell("a","dbtoc",'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" fill="none" stroke="currentColor" stroke-width="2"/></svg><span>'+T[0]+'</span>',toc&&toc.getAttribute("href"));
var cP=cell("a","dbprev",'<span>‹ '+T[1]+'</span>',pv&&pv.getAttribute("href"));
var cA=cell("button","dbplay",IP+'<span class="dbl">'+T[6]+'</span>');
var cS=cell("button","dbslow",'<span>'+T[3]+'</span>');
var cN=cell("a","dbnext",'<span>'+T[2]+' ›</span>',nx&&nx.getAttribute("href"));
var cX=document.createElement("button");cX.type="button";cX.className="dbx";cX.setAttribute("aria-label",T[5]);cX.innerHTML="⌄";
var fab=document.createElement("button");fab.type="button";fab.id="ykdbf";fab.className="ykdbf";fab.setAttribute("aria-label",T[6]);fab.innerHTML=IP;
[cT,cP,cA,cS,cN,cX].forEach(function(e){bar.appendChild(e)});document.body.appendChild(bar);document.body.appendChild(fab);
function ld(){return F.querySelector(".ldbtn:not(.kjslow)")}function sl(){return F.querySelector(".kjslow")}
if(!ld()){cA.disabled=true;fab.hidden=true;fab.setAttribute("data-no","1")}
function sync(){var b=ld(),s=sl(),on=b&&b.getAttribute("aria-pressed")==="true";cA.innerHTML=(on?IS:IP)+'<span class="dbl">'+(on?T[7]:T[6])+'</span>';cA.setAttribute("aria-pressed",on?"true":"false");fab.innerHTML=on?IS:IP;fab.setAttribute("aria-label",on?T[7]:T[6]);
cS.disabled=!s;cS.setAttribute("aria-pressed",s&&s.getAttribute("aria-pressed")==="true"?"true":"false");
var rd=document.querySelector(".rtlinks");if(rd){cN.innerHTML='<span>'+T[4]+'</span>';cN.removeAttribute("aria-disabled");cN.href="#";cN.ykdone=rd}upd()}
new MutationObserver(sync).observe(F,{subtree:true,childList:true,attributes:true,attributeFilter:["aria-pressed"]});
var mo=new MutationObserver(function(){if(document.querySelector(".rtlinks")){sync();mo.disconnect()}});mo.observe(document.body,{childList:true,subtree:true});
cA.addEventListener("click",function(){var b=ld();if(b)b.click()});fab.addEventListener("click",function(){var b=ld();if(b)b.click()});
cS.addEventListener("click",function(){var s=sl();if(s)s.click()});
cN.addEventListener("click",function(e){if(cN.ykdone){e.preventDefault();cN.ykdone.scrollIntoView({block:"center",behavior:"smooth"})}else if(nx){e.preventDefault();nx.click()}});
cP.addEventListener("click",function(e){if(pv){e.preventDefault();pv.click()}});
var col=false;try{col=localStorage.getItem("yk_bar")==="0"}catch(_){}
cX.addEventListener("click",function(){col=true;try{localStorage.setItem("yk_bar","0")}catch(_){}upd()});
var fabOpen=document.createElement("button");fabOpen.type="button";fabOpen.className="ykdbo";fabOpen.setAttribute("aria-label","⌃");fabOpen.innerHTML="⌃";document.body.appendChild(fabOpen);
fabOpen.addEventListener("click",function(){col=false;try{localStorage.setItem("yk_bar","1")}catch(_){}upd()});
var kb=false;if(window.visualViewport)visualViewport.addEventListener("resize",function(){kb=visualViewport.height<innerHeight*.72;upd()});
function upd(){var b=ld(),on=b&&b.getAttribute("aria-pressed")==="true",past=F.getBoundingClientRect().bottom<0,m=mq.matches&&!kb;
var show=m&&!col&&(past||on),showF=m&&col&&(past||on)&&!fab.getAttribute("data-no");
bar.classList.toggle("on",show);fab.classList.toggle("on",showF);fabOpen.classList.toggle("on",showF);document.body.classList.toggle("ykdbpad",show)}
addEventListener("scroll",upd,{passive:true});addEventListener("resize",upd);if(mq.addEventListener)mq.addEventListener("change",upd);sync()})();

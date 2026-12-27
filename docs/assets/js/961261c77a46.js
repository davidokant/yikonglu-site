(function(){document.querySelectorAll("aside li[data-c]").forEach(function(li){try{if(localStorage.getItem("ykl_done_"+li.getAttribute("data-c")))li.classList.add("rd")}catch(e){}});
var s=[];try{s=((JSON.parse(localStorage.getItem("yk_xd")||"{}").b||{}).lunyu||{}).seen||[]}catch(e){return}if(!s.length)return;
var S={},P={};s.forEach(function(c){S[c]=1;var p=String(c).split(".")[0];P[p]=(P[p]||0)+1});
var H=/Hant/.test(document.documentElement.lang),Z=/^zh/.test(document.documentElement.lang);
document.querySelectorAll(".pcard[data-p]").forEach(function(a){var n=P[a.getAttribute("data-p")];if(!n)return;a.classList.add("rd");if(!Z)return;var e=document.createElement("em");e.className="mine";e.textContent=(H?"你讀過 ":"你讀過 ")+n+" 章";a.appendChild(e)})})();

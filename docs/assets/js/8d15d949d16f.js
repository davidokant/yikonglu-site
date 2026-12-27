(function(){var F=document.querySelector('figure.yuanwen');document.querySelectorAll('.fju').forEach(function(s){s.addEventListener('click',function(){if(!F)return;var n=s.getAttribute('data-s');
document.querySelectorAll('.fju').forEach(function(x){x.classList.toggle('on',x===s)});F.querySelectorAll('.yyp .hl').forEach(function(r){r.classList.toggle('on',r.dataset.s==n)});
var r=F.querySelector('.yyp .hl[data-s="'+n+'"]');if(r){var a=r.closest('.yyp');if(a)a.scrollIntoView({block:'nearest',inline:'center',behavior:'smooth'});F.scrollIntoView({block:'start',behavior:'smooth'})}})})})();

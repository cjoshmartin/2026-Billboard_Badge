(function(){
var d=document,t=d.getElementById('tz'),p=d.getElementById('pw'),s=d.getElementById('sp'),f=d.getElementById('cf');
if(t&&!t.value){try{t.value=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}}
if(s&&p){s.hidden=false;s.onclick=function(){var h=p.type=='password';p.type=h?'text':'password';s.textContent=h?'Hide password':'Show password'}}
if(f)f.onsubmit=function(){var b=d.getElementById('go');if(b){setTimeout(function(){b.disabled=true},0);b.textContent='Connecting…'}};
if(d.body.getAttribute('data-state')=='connecting'){(function poll(){var x=new XMLHttpRequest();x.open('GET','/status?t='+Date.now());x.timeout=5000;x.onload=function(){var j;try{j=JSON.parse(x.responseText)}catch(e){}if(j&&j.state!='connecting'){location.replace('/')}else setTimeout(poll,1500)};x.onerror=x.ontimeout=function(){setTimeout(poll,2000)};x.send()})()}
})();

const fs=require('node:fs'),assert=require('node:assert/strict')
const nodes={}
class Element {
 constructor(){this.children=[];this.currentTime=0;this.classList={toggle(){}};this.style={}}
 append(...a){this.children.push(...a);for(let x of a)if(x.id)nodes[x.id]=x}
 prepend(){}
 replaceChildren(){this.children=[]}
 set textContent(value){this.children=[];this.valueText=value}
 get textContent(){return this.valueText}
 querySelectorAll(){return this.children}
 getContext(){return {fillRect(){}}}
 setAttribute(){}
 pause(){}
}
const document={createElement:()=>new Element(),getElementById:id=>nodes[id]??=new Element()}
const folder=process.argv[2]+'/'
const script=fs.readFileSync(folder+'index.html','utf8').split('<script>')[1].split('</script>')[0]
eval(script+`
$('source').children.at(-1).onclick()
seek(40);$('split').onclick();assert.equal(p.shots.length,4)
$('undo').onclick();$('join').onclick();assert.equal(p.shots.length,2)
$('undo').onclick();assert.equal(p.shots.length,3)
for(let i of [1,2]){$('list').children[i].onclick();$('source').children.at(-1).onclick()}
assert.ok(p.shots.every(s=>s.use))
for(let [ext,body] of Object.entries({mlt:mlt(),xml:xml(),srt:srt(),json:JSON.stringify(p)}))fs.writeFileSync(folder+'edit.'+ext,body)
`)

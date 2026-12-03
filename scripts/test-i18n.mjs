import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import ts from 'typescript';
const require=createRequire(import.meta.url),React=require('react');
const {renderToStaticMarkup}=require('react-dom/server');
const root=process.cwd(),cache=new Map();
function load(file){
 file=path.resolve(file);
 if(cache.has(file))return cache.get(file).exports;
 if(file.endsWith('.json'))return JSON.parse(fs.readFileSync(file,'utf8'));
 const mod={exports:{}};cache.set(file,mod);
 const source=ts.transpileModule(fs.readFileSync(file,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020,jsx:ts.JsxEmit.ReactJSX,esModuleInterop:true,resolveJsonModule:true}}).outputText;
 function resolve(name){
  if(name==='next/navigation')return {usePathname:()=>'/dashboard/tong-quan'};
  if(name==='next/link')return function Link({children,href}){return React.createElement('a',{href},children);};
  if(name.startsWith('@/')||name.startsWith('.')){const base=name.startsWith('@/')?path.join(root,name.slice(2)):path.resolve(path.dirname(file),name);const found=[base,base+'.ts',base+'.tsx',base+'.json'].find(p=>fs.existsSync(p)&&fs.statSync(p).isFile());if(found)return load(found);}
  return require(name);
 }
 vm.runInThisContext('(function(require,module,exports,__filename,__dirname){'+source+'\n})',{filename:file})(resolve,mod,mod.exports,file,path.dirname(file));return mod.exports;
}
const {translateUi}=load('lib/i18n.ts');
const dict=load('lib/ui-translations.json');
let checks=0;
for(const [vi,en]of Object.entries(dict)){assert(en.trim());assert.equal(translateUi(vi,'vi'),vi);assert.equal(translateUi(vi,'en'),en);checks++;}
for(const p of load('lib/ui-template-translations.json').filter(p=>/[À-ỹđĐ]/.test(p.vi))){const fill=s=>s.replace(/\{(\d+)\}/g,(_,n)=>'VALUE'+n);assert.equal(translateUi(fill(p.vi),'en'),fill(p.en),'Template overlap: '+p.vi);checks++;}
assert.equal(translateUi('Đã tạo lô LOT-123.','en'),'Lot LOT-123 created.');checks++;
assert.equal(translateUi('Có 3 công việc đã quá giờ theo lịch bạn thiết lập.','en'),'3 tasks are overdue according to your schedule.');checks++;
assert.equal(translateUi('HTX Xoài Cao Lãnh','en'),'HTX Xoài Cao Lãnh');checks++;
const {LanguageProvider}=load('components/language-provider.tsx');
const {Field,PagedTable,Badge}=load('components/dashboard/farmer-ui.tsx');
function view(locale){return renderToStaticMarkup(React.createElement(LanguageProvider,{initialLocale:locale},React.createElement(React.Fragment,null,
 React.createElement(Field,{label:'Tên mùa vụ *'},React.createElement('input',{defaultValue:'Vụ Đông Xuân 2027'})),
 React.createElement(Badge,{status:'ACTIVE'}),
 React.createElement(PagedTable,{headers:['Mã lô','Trạng thái'],rows:[React.createElement('tr',{key:'lot'},React.createElement('td',null,'LOT-123'))],empty:'Chưa có'}))));}
const en=view('en'),vi=view('vi');assert(en.includes('Season name *')&&en.includes('Active')&&en.includes('Lot code'));assert(!en.includes('Tên mùa vụ')&&!en.includes('Đang hoạt động'));assert(vi.includes('Tên mùa vụ')&&vi.includes('Đang hoạt động'));assert(en.includes('Vụ Đông Xuân 2027'));checks+=4;
let files=0;
function audit(dir) {
 for(const e of fs.readdirSync(dir,{withFileTypes:true})) {
  const f=path.join(dir,e.name);
  if(e.isDirectory()){audit(f);continue;}
  if(!f.endsWith('.tsx'))continue;
  files++;
  const source=fs.readFileSync(f,'utf8');
  const tree=ts.createSourceFile(f,source,99,true,ts.ScriptKind.TSX);
  function visit(n) {
   if(ts.isJsxText(n)) {
    const text=n.text.replace(/\s+/g,' ').trim();
    assert(!/[À-ỹđĐ]/.test(text)&&!(dict[text]&&dict[text]!==text),'Unlocalized JSX: '+f+' '+text);
   }
   if(ts.isJsxAttribute(n)) {
    const name=n.name.getText(tree),element=n.parent?.parent;
    if(['label','title','placeholder','aria-label','alt','empty','description'].includes(name)&&n.initializer&&ts.isStringLiteral(n.initializer)) {
     // UiText/UiNav translate their own text; native attributes must use the locale.
     const translatedComponent=['UiText','UiNav'].includes(element?.tagName?.getText(tree));
     if(!translatedComponent)assert(!/[À-ỹđĐ]/.test(n.initializer.text),'Unlocalized attribute: '+f+' '+n.getText(tree));
    }
    if(['value','defaultValue'].includes(name)&&element&&(ts.isJsxOpeningElement(element)||ts.isJsxSelfClosingElement(element))&&['input','select','textarea'].includes(element.tagName.getText(tree))) {
     assert(!/uiText\(/.test(n.getText(tree)),'Stored form value was translated: '+f);
    }
   }
   if(ts.isCallExpression(n)&&n.expression.getText(tree)==='uiText'&&n.arguments[0]&&ts.isStringLiteral(n.arguments[0])) {
    const text=n.arguments[0].text.replace(/\s+/g,' ').trim();
    if(/[À-ỹđĐ]/.test(text))assert(dict[text],'Missing English translation: '+f+' '+text);
   }
   ts.forEachChild(n,visit);
  }
  visit(tree);
 }
}
audit('components');audit('app');
console.log(JSON.stringify({translations:Object.keys(dict).length,checks,tsxFilesAudited:files,status:'passed',storedNames:'preserved'}));

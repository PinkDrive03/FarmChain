import catalog from "./ui-translations.json";
import patterns from "./ui-template-translations.json";
export type UiLocale="vi"|"en";
const translations:Record<string,string>=catalog;
const templates=patterns.filter(p=>/[À-ỹđĐ]/.test(p.vi))
 .sort((a,b)=>b.vi.replace(/\{\d+\}/g,"").length-a.vi.replace(/\{\d+\}/g,"").length).map(p=>{
 const slots:number[]=[];
 const expression=p.vi.split(/(\{\d+\})/).map(s=>{
  if(/^\{\d+\}$/.test(s)){slots.push(Number(s.slice(1,-1)));return "([\\s\\S]*?)";}
  return s.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");
 }).join("");
 return {...p,slots,regex:new RegExp("^"+expression+"$")};
});
export function translateUi<T>(value:T,locale:UiLocale,depth=0):T{
 if(locale!=="en"||typeof value!=="string")return value;
 const normalized=value.replace(/\s+/g," ").trim();
 const result=translations[normalized];
 if(result!==undefined)return (value.match(/^\s*/)?.[0]+result+value.match(/\s*$/)?.[0]) as T;
 if(depth<4)for(const p of templates){const match=normalized.match(p.regex);if(match){const args:Record<number,string>={};p.slots.forEach((slot,i)=>args[slot]=translateUi(match[i+1],locale,depth+1));return p.en.replace(/\{(\d+)\}/g,(_,id)=>args[Number(id)]||"") as T;}}
 return value;
}

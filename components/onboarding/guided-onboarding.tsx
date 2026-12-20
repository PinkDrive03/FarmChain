"use client";

import {useCallback,useEffect,useMemo,useRef,useState} from "react";
import {createPortal} from "react-dom";
import {usePathname,useRouter,useSearchParams} from "next/navigation";
import {ChevronLeft,ChevronRight,RotateCcw,X} from "lucide-react";
import {useLanguage} from "@/components/language-provider";
import {FarmChainMascot,type MascotVariant} from "@/components/mascot/farmchain-mascot";
import {useFarmMotion} from "@/components/motion-preference";
import type {Role} from "@/lib/api";
import {freshTour,tourKey,tourSteps,tourVersion,type TourSession,type TourStep} from "@/lib/onboarding";

const memory=new Map<string,TourSession>();
export function resetFacilityOnboarding(accountId:string){
  const key=tourKey(accountId,"PACKER");memory.delete(key);
  try{sessionStorage.removeItem(key);}catch{}
}
let replayRequestedAt=0;
function requestReplay(){replayRequestedAt=Date.now();try{sessionStorage.setItem("farmchain:onboarding:replay-request",String(replayRequestedAt));}catch{}}
function consumeReplay(){
  let requested=replayRequestedAt;try{requested=Math.max(requested,Number(sessionStorage.getItem("farmchain:onboarding:replay-request")||0));sessionStorage.removeItem("farmchain:onboarding:replay-request");}catch{}
  replayRequestedAt=0;return requested>0&&Date.now()-requested<120000;
}
type Box={x:number;y:number;width:number;height:number};
type Anchor={box:Box;fallback:boolean;stepKey:string};
const versionKeys={FARMER:"farmerVersion",PACKER:"packerVersion",QA:"qaVersion",ADMIN:"adminVersion",CUSTOMER:"customerVersion"} as const;
const variants:Record<Role,MascotVariant>={FARMER:"farmer",PACKER:"packer",QA:"qa",ADMIN:"admin",CUSTOMER:"buyer"};
function visible(element:HTMLElement) {
  const box=element.getBoundingClientRect(),style=getComputedStyle(element);
  return box.width>0&&box.height>0&&style.visibility!=="hidden"&&style.display!=="none"&&!element.closest("[inert]");
}
function find(selector:string) {return Array.from(document.querySelectorAll<HTMLElement>(selector)).find(visible);}
function samePage(href:string) {
  const url=new URL(href,location.origin);
  const actual=new URLSearchParams(location.search);actual.sort();url.searchParams.sort();
  return url.pathname===location.pathname&&url.searchParams.toString()===actual.toString();
}
function compatiblePage(href:string){
  const url=new URL(href,location.origin),actual=new URLSearchParams(location.search);
  if(url.pathname!==location.pathname||(!url.searchParams.has("action")&&actual.has("action")))return false;
  return [...url.searchParams].every(([key,value])=>{
    const found=actual.get(key)??(key==="tab"?"0":key==="view"&&value==="results"?"results":null);
    return found===value||(key==="tab"&&value==="1"&&["1","2","3","4"].includes(found??""));
  });
}
function showParents(element:HTMLElement,openSelf=false) {
  if(openSelf&&element instanceof HTMLDetailsElement)element.open=true;
  let parent=element.parentElement;
  while(parent){if(parent instanceof HTMLDetailsElement)parent.open=true;parent=parent.parentElement;}
}
function save(key:string,value:TourSession){memory.set(key,value);try{sessionStorage.setItem(key,JSON.stringify(value));}catch{}}
function read(key:string,limit:number,role:Role):TourSession {
  try {
    const value=JSON.parse(sessionStorage.getItem(key)||"null")??memory.get(key);
    const version=versionKeys[role];
    if(value&&value[version]!==tourVersion(role)){
      return {...freshTour(),status:value.status==="closed"?"closed":"active",manual:value.manual===true,[version]:tourVersion(role)};
    }
    const validIndex=(index:unknown)=>Number.isInteger(index)&&Number(index)>=0&&Number(index)<limit;
    if(value&&["active","closed"].includes(value.status)&&validIndex(value.current)&&Array.isArray(value.pending)&&value.pending.every(validIndex)&&value.focus&&typeof value.focus==="object"&&!Array.isArray(value.focus)&&Object.values(value.focus).every(v=>typeof v==="string")&&(!value.queue||Array.isArray(value.queue)&&value.queue.length>0&&value.queue.every(validIndex)))return {...freshTour(),...value};
  }catch{}
  return memory.get(key)??freshTour();
}

export function ReplayOnboardingButton() {
  const {locale}=useLanguage();
  return <button type="button" data-tour="replay" onClick={event=>{
    const details=event.currentTarget.closest("details");if(details)details.open=false;
    requestReplay();
    window.dispatchEvent(new Event("farmchain:replay-onboarding"));
  }}><RotateCcw size={16}/>{locale==="en"?"Replay guide":"Xem lại hướng dẫn"}</button>;
}

export function GuidedOnboarding({role,accountId}:{role:Role;accountId:string}) {
  const {locale}=useLanguage(),router=useRouter(),pathname=usePathname(),params=useSearchParams();
  const reduceMotion=useFarmMotion();
  const key=tourKey(accountId,role),search=params.toString();
  const [session,setSession]=useState<TourSession|null>(null),current=useRef<TourSession|null>(null);
  const searchStart=useRef({step:"",at:0});
  const [anchor,setAnchor]=useState<Anchor|null>(null),[resumable,setResumable]=useState<number|null>(null);
  const [viewport,setViewport]=useState({width:390,height:844}),[panelHeight,setPanelHeight]=useState(240);
  const [settledStep,setSettledStep]=useState(""),[opening,setOpening]=useState(false),[direction,setDirection]=useState("next");
  const panel=useRef<HTMLElement>(null),spotlight=useRef<HTMLDivElement>(null),target=useRef<HTMLElement|null>(null),previousFocus=useRef<Element|null>(null);
  const focusedStep=useRef("");
  const scrolledTarget=useRef<{step:string;element:HTMLElement}|null>(null);
  const interaction=useRef<{step:string;href:string;element:HTMLElement}|null>(null);
  const manuallyMoved=()=>interaction.current?.step===step.id&&(interaction.current.href!==location.pathname+location.search||!interaction.current.element.isConnected);
  const commit=useCallback((value:TourSession)=>{const next={...value,[versionKeys[role]]:tourVersion(role)};current.current=next;setSession(next);save(key,next);},[key,role]);
  const steps=useMemo(()=>tourSteps(role),[role]);
  const step=steps[Math.min(steps.length-1,Math.max(0,session?.current??0))];
  const active=session?.status==="active";
  const stepKey=`${key}:${step.id}`,ready=anchor?.stepKey===stepKey;
  const moving=!ready||settledStep!==stepKey;
  const en=locale==="en";

  useEffect(()=>{
    if(!active||!ready){setSettledStep("");return;}
    if(reduceMotion){setSettledStep(stepKey);return;}
    let frame=0,paints=0,quiet=0;
    function settle(){
      // Let the browser paint new geometry before checking its actual transitions.
      const animating=[panel.current,spotlight.current].some(element=>element?.getAnimations().some(animation=>animation.playState==="running"));
      quiet=++paints>2&&!animating?quiet+1:0;
      if(quiet>=2)setSettledStep(stepKey);
      else frame=requestAnimationFrame(settle);
    }
    frame=requestAnimationFrame(settle);
    return()=>cancelAnimationFrame(frame);
  },[active,ready,stepKey,reduceMotion]);

  useEffect(()=>{
    setOpening(false);
    if(!active||ready)return;
    const timer=setTimeout(()=>setOpening(true),450);
    return()=>clearTimeout(timer);
  },[active,ready,stepKey]);

  useEffect(()=>{interaction.current=null;},[session?.current]);

  useEffect(()=>{
    let skipped=false;try{
      if(role==="PACKER"&&localStorage.getItem(`${tourKey(accountId,"QA")}:skip`)==="1")localStorage.setItem(`${key}:skip`,"1");
      skipped=localStorage.getItem(`${key}:skip`)==="1";
    }catch{}
    const saved=read(key,tourSteps(role).length,role);
    const value=consumeReplay()?{...freshTour(),manual:true}:skipped&&!saved.manual?{...freshTour(),status:"closed" as const}:saved;
    if(role==="CUSTOMER"&&pathname.startsWith("/trace/")&&value.status==="active"&&!value.manual){
      value.status="closed";
      value.pending=[];
    }
    commit(value);
    const replay=()=>{consumeReplay();previousFocus.current=document.activeElement;commit({...freshTour(),manual:true});};
    const product=()=>{
      const value=current.current;
      if(role==="CUSTOMER"&&value?.status==="active")commit({...value,status:"closed",pending:[]});
    };
    window.addEventListener("farmchain:replay-onboarding",replay);
    window.addEventListener("farmchain:onboarding-product",product);
    return()=>{window.removeEventListener("farmchain:replay-onboarding",replay);window.removeEventListener("farmchain:onboarding-product",product);};
  },[key,commit]);

  useEffect(()=>{
    if(!active)return;
    if(current.current!==session)return;
    if(manuallyMoved())return;
    if(panel.current)panel.current.scrollTop=0;
    // Keep the last geometry mounted while the next page resolves.
    target.current=null;
    const wantsMenu=role!=="FARMER"&&role!=="CUSTOMER"&&(step.target.includes("nav-")||step.id==="public-trace")&&innerWidth<1024;
    window.dispatchEvent(new CustomEvent("farmchain:tour-menu",{detail:{open:wantsMenu}}));
    if(!samePage(step.href))router.push(step.href,{scroll:false});
  },[active,session,step.href,step.target,role,router,pathname,search]);

  useEffect(()=>{
    if(!active){setAnchor(null);target.current=null;return;}
    focusedStep.current="";
    previousFocus.current??=document.activeElement;
    document.body.dataset.tourActive=role;
    return()=>{delete document.body.dataset.tourActive;};
  },[active,role]);

  useEffect(()=>{
    if(!active)return;
    let last=0,frame=0;
    const searchKey=`${step.id}:${step.href}`;
    if(searchStart.current.step!==searchKey)searchStart.current={step:searchKey,at:performance.now()};
    const started=searchStart.current.at;
    function measure(now:number){
      frame=requestAnimationFrame(measure);if(now-last<32)return;last=now;
      setViewport(v=>v.width===innerWidth&&v.height===innerHeight?v:{width:innerWidth,height:innerHeight});
      if(!samePage(step.href)&&!manuallyMoved())return;
      const raw=Array.from(document.querySelectorAll<HTMLElement>(step.target)).find(e=>getComputedStyle(e).visibility!=="hidden");
      if(raw)showParents(raw,step.open);
      let element=find(step.target),fallback=false;
      if(!element&&(manuallyMoved()||!step.available||now-started>12000)){element=find(step.fallback)||document.querySelector<HTMLElement>(role==="CUSTOMER"?"#customer-main":"main")||undefined;fallback=true;}
      if(!element)return;
      target.current=element;
      if(scrolledTarget.current?.step!==step.id||scrolledTarget.current.element!==element){
        const box=element.getBoundingClientRect();
        if(!(step.id==="draw"&&element.dataset.tour==="area-editor")&&(box.top<78||box.bottom>innerHeight-85))element.scrollIntoView({block:step.scroll??"center",inline:"nearest",behavior:reduceMotion?"instant":"smooth"});
        scrolledTarget.current={step:step.id,element};
      }
      if(focusedStep.current!==step.id){panel.current?.focus({preventScroll:true});focusedStep.current=step.id;}
      const r=element.getBoundingClientRect(),padding=6;
      const maxHeight=Math.max(44,innerHeight-panelHeight-60);
      const x=Math.max(4,r.left-padding),y=Math.max(4,Math.min(r.top-padding,innerHeight-60));
      const box={x,y,width:Math.max(1,Math.min(innerWidth-4,r.right+padding)-x),height:Math.max(1,Math.min(r.bottom+padding,innerHeight-4,y+maxHeight)-y)};
      const captionWidth=Math.min(360,innerWidth-24),spaceBelow=innerHeight-y-panelHeight-26;
      const sideRoom=x>=captionWidth+26||innerWidth-x-box.width>=captionWidth+26;
      if(!sideRoom&&y<panelHeight+26&&box.height>spaceBelow)box.height=Math.max(24,spaceBelow);
      setAnchor(old=>old&&old.stepKey===stepKey&&old.fallback===fallback&&Math.abs(old.box.x-box.x)<1&&Math.abs(old.box.y-box.y)<1&&Math.abs(old.box.width-box.width)<1&&Math.abs(old.box.height-box.height)<1?old:{box,fallback,stepKey});
    }
    frame=requestAnimationFrame(measure);
    return()=>cancelAnimationFrame(frame);
  },[active,step,stepKey,panelHeight,role,reduceMotion]);

  useEffect(()=>{
    if(active||!session?.pending.length){setResumable(null);return;}
    const check=()=>setResumable(session.pending.find(index=>steps[index]?.available&&compatiblePage(steps[index].href)&&Boolean(find(steps[index].target)))??null);
    check();const timer=setInterval(check,800);return()=>clearInterval(timer);
  },[active,session,steps,pathname,search]);

  function close(permanent=false){
    if(!current.current)return;
    if(permanent)try{localStorage.setItem(`${key}:skip`,"1");}catch{}
    commit({...current.current,status:"closed",...(permanent?{pending:[],manual:false}: {})});
    window.dispatchEvent(new CustomEvent("farmchain:tour-menu",{detail:{open:false}}));
    if(previousFocus.current instanceof HTMLElement&&previousFocus.current.isConnected)previousFocus.current.focus({preventScroll:true});
  }
  const queue=session?.queue??steps.map((_,i)=>i),position=queue.indexOf(session?.current??0);
  const lastStep=position===queue.length-1;
  const advance=useCallback(()=>{
    const value=current.current;if(!value)return;
    const index=value.current,sequence=value.queue??steps.map((_,i)=>i),where=sequence.indexOf(index);
    const pending=value.pending.filter(i=>i!==index);
    if(!manuallyMoved()&&(!step.available||ready&&anchor?.fallback)){if(!pending.includes(index))pending.push(index);}
    if(where===sequence.length-1){commit({...value,status:"closed",pending});window.dispatchEvent(new CustomEvent("farmchain:tour-menu",{detail:{open:false}}));}
    else {setDirection("next");commit({...value,current:sequence[where+1],pending});}
  },[steps,step.available,anchor?.fallback,ready,commit]);

  useEffect(()=>{
    if(!active)return;
    const click=(event:MouseEvent)=>{
      if(moving)return;
      if(role==="CUSTOMER"&&target.current?.contains(event.target as Node)&&event.target instanceof Element&&event.target.closest('a[href^="/trace/"]'))close();
      else if(step.advance&&target.current?.contains(event.target as Node)){event.preventDefault();advance();}
      else if(["mascot","public-trace"].includes(step.id)&&lastStep&&target.current?.contains(event.target as Node))advance();
      else if(target.current?.contains(event.target as Node))interaction.current={step:step.id,href:location.pathname+location.search,element:target.current};
    };
    const submit=(event:SubmitEvent)=>{if(target.current&&event.target instanceof HTMLFormElement&&(event.target.contains(target.current)||target.current.contains(event.target)))interaction.current={step:step.id,href:location.pathname+location.search,element:target.current};};
    const keyboard=(event:KeyboardEvent)=>{
      if(event.key==="Escape"){event.preventDefault();event.stopImmediatePropagation();close();return;}
      if(event.key!=="Tab")return;
      const selector='button:not(:disabled),a[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),summary,[tabindex="0"]';
      const focusTarget=moving?null:target.current;
      const candidates=[...(focusTarget?.matches(selector)?[focusTarget]:[]),...Array.from(focusTarget?.querySelectorAll<HTMLElement>(selector)||[]),...Array.from(panel.current?.querySelectorAll<HTMLElement>(selector)||[])].filter((element,index,array)=>visible(element)&&array.indexOf(element)===index);
      if(!candidates.length)return;
      event.preventDefault();event.stopImmediatePropagation();
      const index=candidates.indexOf(document.activeElement as HTMLElement);
      candidates[(index+(event.shiftKey?-1:1)+candidates.length)%candidates.length]?.focus();
    };
    document.addEventListener("click",click,true);document.addEventListener("keydown",keyboard,true);document.addEventListener("submit",submit,true);
    return()=>{document.removeEventListener("click",click,true);document.removeEventListener("keydown",keyboard,true);document.removeEventListener("submit",submit,true);};
  },[active,step.advance,step.id,lastStep,advance,role,moving]);

  useEffect(()=>{
    if(!active||!panel.current)return;
    const observer=new ResizeObserver(entries=>setPanelHeight(entries[0].target.getBoundingClientRect().height));
    observer.observe(panel.current);return()=>observer.disconnect();
  },[active,session?.current,locale]);

  if(!session)return null;
  if(!active){
    return resumable!==null?createPortal(<button className="tour-resume" onClick={()=>commit({...session,status:"active",current:resumable,queue:[...session.pending].sort((a,b)=>a-b)})}><RotateCcw size={16}/>{en?"Continue guide":"Tiếp tục hướng dẫn"}</button>,document.body):null;
  }
  const width=Math.min(360,viewport.width-24),gap=14;
  const box=anchor?.box;
  let captionMaxHeight=Math.max(80,viewport.height-100);
  if(box&&box.x<width+gap+12&&viewport.width-box.x-box.width<width+gap+12){
    captionMaxHeight=Math.min(captionMaxHeight,Math.max(80,box.y-gap-12,viewport.height-box.y-box.height-gap-12));
  }
  let x=(viewport.width-width)/2,y=(viewport.height-panelHeight)/2;
  if(box){
    x=Math.max(12,Math.min(box.x,viewport.width-width-12));
    if(box.y+box.height+gap+panelHeight<=viewport.height-12)y=box.y+box.height+gap;
    else if(box.y-gap-panelHeight>=12)y=box.y-gap-panelHeight;
    else if(box.x+box.width+gap+width<=viewport.width-12){x=box.x+box.width+gap;y=Math.max(12,Math.min(box.y,viewport.height-panelHeight-12));}
    else if(box.x-gap-width>=12){x=box.x-gap-width;y=Math.max(12,Math.min(box.y,viewport.height-panelHeight-12));}
    else y=Math.min(viewport.height-panelHeight-12,box.y+box.height+gap);
  }
  y=Math.max(12,y);
  const manual=manuallyMoved();
  const missingTarget=(!step.available||ready&&anchor?.fallback)&&!manual;
  return createPortal(<div className="guided-tour" data-role={role} data-step={step.id} data-step-index={session.current} data-fallback={missingTarget||undefined} data-target={step.target} data-destination={step.href} data-moving={moving} data-positioned={Boolean(box)} data-opening={opening} data-direction={direction}>
    {box?<>
      <div className="tour-shade" style={{inset:`0 0 auto 0`,height:box.y}}/>
      <div className="tour-shade" style={{left:0,top:box.y,width:box.x,height:box.height}}/>
      <div className="tour-shade" style={{right:0,top:box.y,left:box.x+box.width,height:box.height}}/>
      <div className="tour-shade" style={{inset:`${box.y+box.height}px 0 0 0`}}/>
      <div ref={spotlight} className="tour-spotlight" style={{left:box.x,top:box.y,width:box.width,height:box.height}}/>
    </>:<div className="tour-shade" style={{inset:0}}/>}
    {moving&&<div className="tour-moving-shield"/>}
    <section ref={panel} tabIndex={-1} className="tour-caption" role="dialog" aria-modal="false" aria-busy={moving} aria-labelledby="tour-title" aria-describedby="tour-description" style={{transform:`translate3d(${x}px,${y}px,0)`,width,maxHeight:captionMaxHeight}}>
      <button className="tour-close" aria-label={en?"Close guide":"Đóng hướng dẫn"} onClick={()=>close()}><X size={18}/></button>
      <div className="tour-content" key={`${step.id}:${locale}`}>
      <header><span className="tour-mascot"><FarmChainMascot size={48} variant={variants[role]} state="speak"/></span><div><small>{en?"MAM MO'S GUIDE":"MẦM MƠ HƯỚNG DẪN"} · {session.current+1}/{steps.length}</small><h2 id="tour-title">{step.title[locale]}</h2></div></header>
      <p id="tour-description" aria-live="polite">{step.caption[locale]}</p>
      {opening&&!ready&&<p className="tour-note" role="status">{en?"Opening this area…":"Đang mở phần hướng dẫn…"}</p>}
      {missingTarget&&ready&&<p className="tour-note">{(step.missing??{vi:"Thành phần chưa sẵn sàng. Bạn có thể tiếp tục và xem lại khi mở hồ sơ phù hợp.",en:"This area is not ready. Continue and revisit it in a suitable record."})[locale]}</p>}
      {manual&&role!=="CUSTOMER"&&<p className="tour-note">{en?"Continue your action, or choose Next to carry on with the guide.":"Bạn có thể tiếp tục thao tác hoặc chọn Tiếp theo để xem hướng dẫn."}</p>}
      </div>
      <footer><button disabled={position<=0||moving} onClick={()=>{setDirection("back");commit({...session,current:queue[position-1]});}}><ChevronLeft size={16}/>{en?"Back":"Quay lại"}</button><button className="tour-next" disabled={moving} onClick={advance}>{lastStep?(en?"Finish":"Hoàn thành"):(en?"Next":"Tiếp theo")}<ChevronRight size={16}/></button></footer>
      <button className="tour-skip" onClick={()=>close(true)}>{en?"Skip guide":"Bỏ qua hướng dẫn"}</button>
    </section>
  </div>,document.body);
}

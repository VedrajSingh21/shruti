import { useEffect, useState } from "react";
import gsap from "gsap";

const QUERY = "(prefers-reduced-motion: reduce)";

// Track runtime preference changes, including while an idle GSAP loop exists.
export function useWorkspaceReducedMotion() {
  const [reduced,setReduced]=useState(()=>typeof window!=="undefined"&&window.matchMedia(QUERY).matches);
  useEffect(()=>{
    const media=window.matchMedia(QUERY);
    const update=()=>setReduced(media.matches);
    update();
    media.addEventListener("change",update);
    return()=>media.removeEventListener("change",update);
  },[]);
  return reduced;
}

const INTERACTIVE = [
  ".workspace-action", ".workspace-secondary", ".workspace-tool-card",
  ".workspace-nav-link", ".workspace-help", ".workspace-menu", ".workspace-record-row",
  "[data-motion-interaction]",
].join(",");

/** Pointer feedback only; keyboard remains native and uses visible focus.
 *  Delegation covers the lazy-loaded screens without installing listeners on
 *  every control. No click is intercepted or delayed. */
export function useWorkspaceMotion(ref) {
  const reduced = useWorkspaceReducedMotion();
  useEffect(()=>{
    const host=ref.current;
    if(reduced || !host || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    const touched=new Set();
    const target=(e,allowDisabled=false)=>{
      const node=e.target instanceof Element?e.target.closest(INTERACTIVE):null;
      return node&&host.contains(node)&&(allowDisabled||!node.matches(":disabled,[aria-disabled=true]"))?node:null;
    };
    function animate(node,props){
      if(!node)return;
      for(const old of touched){if(!old.isConnected){gsap.killTweensOf(old);touched.delete(old);}}
      touched.add(node);
      gsap.to(node,{duration:.19,ease:"power2.out",overwrite:"auto",...props});
    }
    function enter(e){
      const node=target(e);
      if(!node || (e.relatedTarget instanceof Node&&node.contains(e.relatedTarget)))return;
      if(node.classList.contains("workspace-nav-link"))animate(node,{x:2});
      else if(node.classList.contains("workspace-tool-card"))animate(node,{y:-3,scale:1.008});
      else animate(node,{y:-1.5,scale:1.012});
    }
    function leave(e){
      const node=target(e,true);
      if(!node || (e.relatedTarget instanceof Node&&node.contains(e.relatedTarget)))return;
      animate(node,{x:0,y:0,scale:1,clearProps:"transform",onComplete:()=>touched.delete(node)});
    }
    function press(e){
      const node=target(e);
      if(node)animate(node,{y:1,scale:.975,duration:.095});
    }
    function release(e){
      const node=target(e);
      if(node){
        if(node.matches(":hover"))animate(node,{y:-1.5,scale:1.012,duration:.22});
        else animate(node,{y:0,scale:1,clearProps:"transform"});
      }
    }
    const handlers=[["pointerover",enter],["pointerout",leave],["pointerdown",press],["pointerup",release],["pointercancel",leave]];
    handlers.forEach(([type,handler])=>host.addEventListener(type,handler));
    return()=>{
      handlers.forEach(([type,handler])=>host.removeEventListener(type,handler));
      touched.forEach(node=>{gsap.killTweensOf(node);gsap.set(node,{clearProps:"transform"});});
    };
  },[ref,reduced]);
}

import { useEffect, useRef, useState } from "react";
import {
  LayoutDashboard, FolderOpen, AudioWaveform, FlaskConical, GitCompareArrows,
  ListChecks, FileCode2, AudioLines, Table2, FileText, Menu, X, ChevronRight,
  LockKeyhole, BookOpen, ArrowUpRight,
} from "lucide-react";
import { MynaMascot, MynaSvg } from "./MynaMascot";
import { useWorkspaceMotion } from "./useWorkspaceMotion";

const GROUPS = [
  { label: "Workspace", items: [
    { id: "overview", label: "Overview", icon: LayoutDashboard, description: "Start here" },
    { id: "projects", label: "Projects", icon: FolderOpen, description: "Your test libraries" },
  ]},
  { label: "Voice engineering", items: [
    { id: "hub", label: "Shruti Hub", icon: FolderOpen, description: "Datasets & profiles" },
    { id: "anatomy", label: "Voice Anatomy", icon: AudioWaveform, description: "Inspect audio" },
    { id: "comparison", label: "Comparison Lab", icon: GitCompareArrows, description: "Compare recordings" },
    { id: "stress", label: "Voice Stress Lab", icon: FlaskConical, description: "Repeat-series analysis" },
  ]},
  { label: "Reliability research", items: [
    { id: "studio", label: "Reliability Benchmark", icon: ListChecks, description: "Check critical values" },
    { id: "corpus", label: "Test Cases", icon: FileCode2, description: "Browse the pilot" },
    { id: "runs", label: "Runs & Audio", icon: AudioLines, description: "Actual saved evidence" },
    { id: "matrix", label: "Reliability Matrix", icon: Table2, description: "Human-resolved pairs" },
    { id: "report", label: "Report", icon: FileText, description: "Export findings" },
  ]},
];

export const ROUTES = GROUPS.flatMap(g=>g.items.map(item=>({...item,group:g.label})));
export function currentRoute() {
  const id=window.location.hash.slice(1);
  return ROUTES.some(r=>r.id===id)?id:"overview";
}

export default function WorkspaceShell({tab,navigate,session,backendConnected,refreshing,showHelp,setShowHelp,mascotState,mascotDetail,children}) {
  const [menu,setMenu]=useState(false);
  const shellRef=useRef(null);
  useWorkspaceMotion(shellRef);
  const active=ROUTES.find(r=>r.id===tab)||ROUTES[0];
  const selected=(id)=>{navigate(id);setMenu(false);};
  useEffect(()=>{
    function dismiss(e){if(e.key==="Escape")setMenu(false);}
    document.addEventListener("keydown",dismiss);
    return()=>document.removeEventListener("keydown",dismiss);
  },[]);
  const status=backendConnected?(session?.workspace_lock?"Protected workspace":"Private local workspace"):(refreshing?"Connecting to backend":"Design preview");
  return <div className="workspace-shell" ref={shellRef}>
    <button type="button" className="workspace-skip" onClick={()=>document.getElementById("workspace-content")?.focus()}>Skip to content</button>
    <header className="workspace-mobile-header">
      <button onClick={()=>selected("overview")} className="workspace-brand-light" type="button" aria-label="Shruti overview"><MynaSvg className="h-9 w-9 shrink-0"/><span>Shruti <small>श्रुति</small></span></button>
      <button type="button" className="workspace-menu" aria-label={menu?"Close workspace navigation":"Open workspace navigation"} aria-expanded={menu} aria-controls="workspace-nav" onClick={()=>setMenu(!menu)}>
        {menu?<X size={21}/>:<Menu size={21}/>}
      </button>
    </header>
    <aside id="workspace-nav" className={`workspace-sidebar ${menu?"is-open":""}`}>
      <button type="button" className="workspace-brand" onClick={()=>selected("overview")} aria-label="Shruti home">
        <span className="workspace-brand-mark"><MynaSvg className="h-10 w-10"/></span><span><b>Shruti <small>श्रुति</small></b><em>Voice AI Studio</em></span>
      </button>
      <div className="workspace-side-label"><span className="workspace-dot"/>LOCAL DEVELOPMENT</div>
      <nav aria-label="Primary" className="workspace-nav">
        {GROUPS.map(group=><div key={group.label} className="workspace-nav-group"><p>{group.label}</p>
          {group.items.map(item=>{const Icon=item.icon;return <button key={item.id} type="button" aria-current={tab===item.id?"page":undefined} onClick={()=>selected(item.id)} className={`workspace-nav-link ${tab===item.id?"is-active":""}`}><Icon size={17} strokeWidth={1.7} aria-hidden="true"/><span>{item.label}</span>{tab===item.id&&<ChevronRight size={13} className="ml-auto" aria-hidden="true"/>}</button>})}
        </div>)}
      </nav>
      <div className="workspace-sidebar-bottom"><div className="workspace-private"><LockKeyhole size={15}/><span>Private by default<small>Audio stays on this computer.</small></span></div><a href="https://vedrajsingh21.github.io/shruti/" target="_blank" rel="noreferrer">Public project website <ArrowUpRight size={13}/></a></div>
    </aside>
    <div className="workspace-body">
      <div className="workspace-topbar">
        <div className="workspace-crumb"><small>{active.group}</small><ChevronRight size={14} aria-hidden="true"/><strong>{active.label}</strong><span className="hidden xl:inline">· {active.description}</span></div>
        <div className="workspace-topbar-actions">
          <span className={`workspace-status ${backendConnected?"connected":""}`}><i/> {status}</span>
          <button type="button" className="workspace-help" aria-expanded={showHelp} onClick={()=>setShowHelp(!showHelp)}><BookOpen size={16} aria-hidden="true"/>{showHelp?"Close guide":"Guide"}</button>
        </div>
      </div>
      <div id="workspace-content" tabIndex={-1} className="workspace-content">
        <div className="workspace-assistant"><MynaMascot state={mascotState} detail={mascotDetail}/></div>
        {children}
        <footer className="workspace-footer"><span>Shruti · Listen deeper. Build better.</span><span>Local analysis • No provider calls in this workspace</span></footer>
      </div>
    </div>
  </div>;
}

"use strict";
const $ = id => document.getElementById(id);
let token, sample, proposalSample, state, previewPayload, selected = new Set(), activeItem, view = "all", revision = 0;
let importing = false, previewing = false, resetting = false, stateRequest = 0;
const node = (tag, text, className) => {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
};
const button = (text, fn, cls = "secondary") => {
  const el = node("button", text, cls); el.type = "button"; el.addEventListener("click", fn); return el;
};
function message(text, error = false) {
  const el = $("global-message"); el.hidden = false; el.classList.toggle("error", error); el.textContent = text;
}
async function api(path, payload) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12000);
  const opts = payload === undefined ? {} : {method:"POST",headers:{"Content-Type":"application/json","X-Demo-Token":token},body:JSON.stringify(payload)};
  try {
    let response;
    try { response = await fetch(path, {...opts, signal: controller.signal}); }
    catch { throw Error("Local demo is not responding. Check the terminal, restart if needed, then reload this page."); }
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw Error(result.error || "Local request failed. Refresh and try again.");
    if (!response.headers.get("content-type")?.includes("application/json")) throw Error("Unexpected local response. Reload the demo.");
    return result;
  } finally { clearTimeout(timeout); }
}
async function refresh() {
  const request = ++stateRequest;
  const result = await api("/api/state");
  if(request!==stateRequest) return;
  state = result;
  const {metrics,report} = state;
  $("metric-open").textContent = metrics.status_counts.open;
  $("metric-review").textContent = metrics.status_counts.review;
  $("metric-completed").textContent = metrics.status_counts.completed;
  $("metric-overdue").textContent = report.overdue.length;
  $("nav-count").textContent = metrics.status_counts.review;
  const meetingFilter=$("meeting-filter"), previous=meetingFilter.value;
  meetingFilter.replaceChildren(new Option("All meetings",""),...Array.from(new Set(state.items.map(x=>x.meeting_id))).sort().map(x=>new Option(x,x)));
  if(Array.from(meetingFilter.options).some(x=>x.value===previous))meetingFilter.value=previous;
  const ownerFilter=$("owner-filter"), oldOwner=ownerFilter.value;
  ownerFilter.replaceChildren(new Option("All owners",""),...Array.from(new Set(state.items.map(x=>x.owner).filter(Boolean))).sort().map(x=>new Option(x,x)));
  if(Array.from(ownerFilter.options).some(x=>x.value===oldOwner))ownerFilter.value=oldOwner;
  renderQueue();
}
function setView(next) {
  view = next;
  for(const key of ["all","review","followups"]) {
    const nav=$("nav-"+key);nav.classList.toggle("active",key===next);nav.setAttribute("aria-current",key===next?"page":"false");
  }
  $("status-filter").value = next==="review"?"review":next==="followups"?"open":"all";
  $("queue-title").textContent = next==="review"?"Review queue":next==="followups"?"Follow-ups":"Work items";
  $("queue-subtitle").textContent = next==="review"?"Check evidence and complete missing details before approval.":next==="followups"?"Open items, ordered by deadline.":"Track decisions and action items.";
  renderQueue();
}
function renderQueue() {
  if (!state) return;
  const list = $("items"); list.replaceChildren();
  const terms = $("search").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const status = $("status-filter").value, meeting=$("meeting-filter").value, kind=$("kind-filter").value, owner=$("owner-filter").value;
  const params = new URLSearchParams();
  if($("search").value.trim()) params.set("search", $("search").value.trim());
  if(status!=="all") params.set("status", status);
  if(meeting)params.set("meeting",meeting);if(kind)params.set("kind",kind);if(owner)params.set("owner",owner);
  $("export-link").href = "/api/export" + (params.size ? "?" + params : "");
  $("handoff-link").href = "/api/handoff" + (params.size ? "?" + params : "");
  const readyParams=new URLSearchParams(params);readyParams.set("scope","ready");
  $("ready-handoff-link").href="/api/handoff?"+readyParams;
  $("ready-handoff-link").title="Download open, assigned and dated items only";
  $("handoff-link").title = "Download filtered summary (without raw evidence)";
  $("export-link").title = "Export records matching the current queue filters";
  const overdue = new Set(state.report.overdue.map(x=>x.item_id));
  const rows = state.items.filter(x=>{
    const haystack = [x.title,x.owner,x.meeting_id,x.evidence].join(" ").toLowerCase();
    const matches = terms.every(term=>haystack.includes(term));
    return matches && (!meeting||x.meeting_id===meeting) && (!kind||x.kind===kind) && (!owner||(x.owner||"").toLowerCase()===owner.toLowerCase()) && (status==="all" || (status==="overdue"?overdue.has(x.item_id):x.status===status));
  }).sort((a,b)=>(a.due||"9999").localeCompare(b.due||"9999")||a.title.localeCompare(b.title));
  $("queue-count").textContent = rows.length + " of " + state.items.length + " records";
  if(!rows.length) list.append(node("p","No matching work items.","empty"));
  for (const row of rows) {
    const card=node("div",undefined,"item"), text=node("div",undefined,"item-text");
    text.append(node("span",row.kind,"tag kind"),node("span",row.status==="review"?"Needs review":row.status,"tag "+row.status));
    if(overdue.has(row.item_id)) text.append(node("span","Overdue","tag overdue"));
    text.append(node("div",row.title,"item-title"),node("div",(row.owner||"Unassigned")+" · "+(row.due||"No deadline")+" · "+row.meeting_id,"item-meta"));
    const inspect=button("Inspect",()=>openDetail(row.item_id),"quiet");inspect.setAttribute("aria-label","Inspect "+row.title);
    card.append(text,inspect);list.append(card);
  }
}
function invalidate() {revision++;previewPayload=null;selected.clear();$("preview-region").hidden=true;$("import-button").disabled=true;}
function loadSample() {
  const next = $("mode").value==="proposals" ? proposalSample : sample;
  if(!next)return;
  $("meeting").value=next.meeting_id;$("notes").value=next.notes;
  $("candidates").value=next.candidates ? JSON.stringify(next.candidates,null,2) : "";
  toggleMode();invalidate();
}
function toggleMode(){
  const isProposal=$("mode").value==="proposals";$("candidate-field").hidden=!isProposal;
  $("mode-hint").textContent=isProposal?"Paste source notes and external JSON candidates. Load sample inserts handwritten proposals; the local demo makes no model call.":"Use TASK: or DECISION: followed by a title, owner and optional ISO date. Untagged lines are flagged for review.";invalidate();
}
function renderPreview(result) {
  const list=$("preview-items");list.replaceChildren();selected=new Set(result.items.map(x=>x.item_id));
  for(const row of result.items) {
    const wrap=node("label",undefined,"preview-item");
    const cb=document.createElement("input");cb.type="checkbox";cb.checked=true;cb.value=row.item_id;
    cb.addEventListener("change",()=>{if(cb.checked)selected.add(row.item_id);else selected.delete(row.item_id);updateSelection();});
    const info=node("div");info.append(node("b",row.title),node("small",row.kind+" · "+(row.owner||"Unassigned")+" · "+(row.due||"No deadline")));
    info.append(node("small", "Source: " + row.evidence, "preview-evidence"));
    if(row.review_reasons.length)info.append(node("div",row.review_reasons.join(" · "),"warning"));
    wrap.append(cb,info);list.append(wrap);
  }
  $("warnings").replaceChildren(...result.warnings.map(text=>node("p",text,"warning")));
  $("preview-region").hidden=false;updateSelection();
}
function updateSelection(){
  $("preview-count").textContent=selected.size+" selected · "+$("preview-items").querySelectorAll("input").length+" extracted";
  $("import-button").disabled=selected.size===0||!previewPayload||importing||resetting;
}
$("capture").addEventListener("submit",async event=>{
  event.preventDefault();
  if(previewing||importing||resetting||!token)return;
  const payload={meeting_id:$("meeting").value,notes:$("notes").value,mode:$("mode").value};
  if(payload.mode==="proposals"){
    try{payload.candidates=JSON.parse($("candidates").value);}catch{message("Candidate JSON must be a valid array.",true);return;}
  }
  invalidate();const requestRevision=revision;previewing=true;$("preview-button").disabled=true;
  try {const result=await api("/api/preview",payload);if(revision!==requestRevision)return;previewPayload={...payload,preview_digest:result.preview_digest};renderPreview(result);message("Preview ready. Select the records you want to import.");}
  catch(error){if(revision===requestRevision)message(error.message,true);}finally{previewing=false;$("preview-button").disabled=false;}
});
$("import-button").addEventListener("click",async()=>{
  if(!previewPayload||importing||resetting||!selected.size)return;
  importing=true;updateSelection();
  try{const result=await api("/api/import",{...previewPayload,selected_ids:[...selected]});await refresh();message(result.created+" created · "+result.duplicates+" already existed. Review flagged records in the queue.");}
  catch(error){message(error.message,true);}finally{importing=false;updateSelection();}
});
$("select-all").addEventListener("click",()=>{for(const cb of $("preview-items").querySelectorAll("input")){cb.checked=true;selected.add(cb.value);}updateSelection();});
$("select-none").addEventListener("click",()=>{for(const cb of $("preview-items").querySelectorAll("input"))cb.checked=false;selected.clear();updateSelection();});
for(const field of ["meeting","notes","candidates"]) $(field).addEventListener("input",invalidate);
$("mode").addEventListener("change",toggleMode);
$("load-sample").addEventListener("click",loadSample);
$("search").addEventListener("input",renderQueue);
$("status-filter").addEventListener("change",renderQueue);
$("clear-filters").addEventListener("click",()=>{
  for(const id of ["search","meeting-filter","kind-filter","owner-filter"])$(id).value="";
  setView("all");
  $("search").focus();
});
for(const id of ["meeting-filter","kind-filter","owner-filter"])$(id).addEventListener("change",renderQueue);
for(const key of ["all","review","followups"]) $("nav-"+key).addEventListener("click",()=>setView(key));
$("refresh").addEventListener("click",()=>refresh().then(()=>message("Records refreshed.")).catch(error=>message(error.message,true)));
async function openDetail(id){
  const row=state.items.find(x=>x.item_id===id); if(!row)return;
  activeItem=id;$("detail-kind").textContent=row.kind+" · "+row.status;$("detail-title").textContent=row.title;
  const body=$("detail-body"),actions=$("detail-actions");body.replaceChildren();actions.replaceChildren();
  const localMessage=node("p","","warning");localMessage.hidden=true;
  const reportError=error=>{localMessage.textContent=error.message;localMessage.hidden=false;};
  body.append(node("p","Meeting: "+row.meeting_id+" · Source: "+(row.source_kind||"legacy"),"hint"),node("h3","Source evidence"),node("blockquote",row.evidence,"evidence"),localMessage);
  const edit=["review","open"].includes(row.status);
  const labels=node("div",undefined,"dialog-grid");
  function field(label,value,type){
    const wrap=node("label",label);const input=document.createElement("input");input.type=type;input.value=value||"";input.disabled=!edit;wrap.append(input);labels.append(wrap);return input;
  }
  const owner=field("Owner",row.owner,"text"),due=field("Deadline",row.due,"date");owner.maxLength=200;
  body.append(labels);
  const actorLabel=node("label","Reviewer label");const actor=document.createElement("input");actor.value="Demo reviewer";actor.required=true;actor.maxLength=200;actorLabel.append(actor);
  if(edit)body.append(actorLabel,node("p","This label is recorded for the demo audit; it is not an authenticated identity.","hint"));
  if(row.status==="review"&&(!row.owner||!row.due))body.append(node("p","Correct the missing owner and deadline, then approve.","warning"));
  let saving=false;
  async function mutate(path,payload,success){
    if(saving)return;
    saving=true;localMessage.hidden=true;
    const buttons=Array.from(actions.querySelectorAll("button"));
    const disabled=buttons.map(b=>b.disabled);buttons.forEach(b=>b.disabled=true);
    try{
      const result=await api(path,{...payload,expected_revision:row.revision});await refresh();
      if(activeItem===id&&$("detail-dialog").open)await openDetail(id);
      message(typeof success==="function"?success(result):success);
    }catch(error){reportError(error);if(error.message.includes("changed since inspection")){
      await refresh().catch(()=>{});localMessage.textContent+=" Close and reopen this item before retrying.";
    }}
    finally{saving=false;buttons.forEach((b,i)=>b.disabled=disabled[i]);}
  }
  if(edit)actions.append(button("Save metadata",()=>mutate("/api/amend",
      {item_id:id,actor:actor.value,owner:owner.value||null,due:due.value||null},
      result=>result.changed?"Metadata saved and audited.":"No metadata changes needed.")));
  async function transition(action){
    await mutate("/api/transition",{item_id:id,actor:actor.value,action},"Status updated and audited.");
  }
  if(row.status==="review"){
    const approve=button("Approve for tracking",()=>transition("approve"),"primary");approve.disabled=!row.owner||!row.due;actions.append(approve,button("Reject",()=>transition("reject"),"danger"));
  }else if(row.status==="open")actions.append(button("Mark completed",()=>transition("complete"),"primary"));
  const auditContainer=node("div"), auditLink=node("a","Download audit CSV","secondary");
  auditLink.href="/api/audit/export?item_id="+encodeURIComponent(id);auditLink.download="workflow-audit.csv";
  body.append(node("h3","Audit history"),auditLink,auditContainer);
  if(!$("detail-dialog").open)$("detail-dialog").showModal();
  try{const result=await api("/api/audit?item_id="+encodeURIComponent(id));if(activeItem!==id)return;for(const entry of result.audit){const div=node("div",undefined,"audit-row");const action=entry.action;
    if(action.startsWith("amend:")){
      div.append(node("strong","Metadata amended"));
      try {
        const changes=JSON.parse(action.slice(6));
        for(const key of ["owner","due"]){
          const pair=changes[key];
          if(Array.isArray(pair)&&pair[0]!==pair[1])div.append(node("small",key+": "+(pair[0]||"Unassigned")+" → "+(pair[1]||"Unassigned")));
        }
      } catch { div.append(node("small","Metadata change recorded")); }
    }else div.append(node("strong",action));
    div.append(node("small",entry.actor+" · "+new Date(entry.timestamp).toLocaleString()));auditContainer.append(div);}}
  catch(error){reportError(error);}
}
$("close-detail").addEventListener("click",()=>$("detail-dialog").close());
$("detail-dialog").addEventListener("close",()=>{activeItem=null;});
$("close-digest").addEventListener("click",()=>$("digest-dialog").close());
$("digest-button").addEventListener("click",()=>{
  if(!state)return;const box=$("digest-body");box.replaceChildren();
  for(const [owner,groups] of Object.entries(state.digest.owners)){
    const card=node("div",undefined,"digest-owner");card.append(node("h3",owner));
    for(const item of groups.overdue) card.append(node("p","Overdue · "+item.title+" · "+item.due));
    for(const item of groups.due_soon) card.append(node("p","Due soon · "+item.title+" · "+item.due));
    box.append(card);
  }
  box.append(node("h3","Decisions and items needing review"));
  for(const item of state.digest.review_queue)box.append(node("p",item.title,"hint"));
  if(!state.digest.review_queue.length)box.append(node("p","No pending review items.","hint"));
  if(!$("digest-dialog").open)$("digest-dialog").showModal();
});
$("reset-demo").addEventListener("click",async()=>{
  if(resetting||importing||previewing)return;
  if(!window.confirm("Restore the synthetic starting state? All changes in this disposable demo session will be removed."))return;
  resetting=true;$("reset-demo").disabled=true;updateSelection();
  try{
    await api("/api/reset",{confirm:true});
    $("mode").value="tagged";$("search").value="";$("meeting-filter").value="";$("kind-filter").value="";$("owner-filter").value="";loadSample();setView("all");
    await refresh();message("Demo reset. Ready for another walkthrough.");
  }catch(error){message(error.message,true);}
  finally{resetting=false;$("reset-demo").disabled=false;updateSelection();}
});
async function initialize(){
  $("retry-session").hidden=true; $("preview-button").disabled=true;
  try{
  const session=await api("/api/session");token=session.token;sample=session.sample;proposalSample=session.proposal_sample;
  $("reset-demo").hidden=!session.can_reset;loadSample();await refresh();$("preview-button").disabled=false;
}catch(error){token=null;$("retry-session").hidden=false;message(error.message,true);}}
$("retry-session").addEventListener("click",initialize);
initialize();

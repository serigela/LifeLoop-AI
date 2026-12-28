"use strict";
const $ = id => document.getElementById(id);
let token, sample, state, previewPayload, selected = new Set(), activeItem, view = "all", revision = 0;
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
  const opts = payload === undefined ? {} : {method:"POST",headers:{"Content-Type":"application/json","X-Demo-Token":token},body:JSON.stringify(payload)};
  const response = await fetch(path, opts);
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "Request failed");
  return result;
}
async function refresh() {
  state = await api("/api/state");
  const {metrics,report} = state;
  $("metric-open").textContent = metrics.status_counts.open;
  $("metric-review").textContent = metrics.status_counts.review;
  $("metric-completed").textContent = metrics.status_counts.completed;
  $("metric-overdue").textContent = report.overdue.length;
  $("nav-count").textContent = metrics.status_counts.review;
  renderQueue();
}
function setView(next) {
  view = next;
  for(const key of ["all","review","followups"]) $("nav-"+key).classList.toggle("active",key===next);
  $("status-filter").value = next==="review"?"review":next==="followups"?"open":"all";
  $("queue-title").textContent = next==="review"?"Review queue":next==="followups"?"Follow-ups":"Work items";
  $("queue-subtitle").textContent = next==="review"?"Check evidence and complete missing details before approval.":next==="followups"?"Open items, ordered by deadline.":"Track decisions and action items.";
  renderQueue();
}
function renderQueue() {
  if (!state) return;
  const list = $("items"); list.replaceChildren();
  const query = $("search").value.trim().toLowerCase();
  const status = $("status-filter").value;
  const overdue = new Set(state.report.overdue.map(x=>x.item_id));
  const rows = state.items.filter(x=>{
    const matches = [x.title,x.owner,x.meeting_id,x.evidence].join(" ").toLowerCase().includes(query);
    return matches && (status==="all" || (status==="overdue"?overdue.has(x.item_id):x.status===status));
  }).sort((a,b)=>(a.due||"9999").localeCompare(b.due||"9999")||a.title.localeCompare(b.title));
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
  if(!sample)return;
  $("meeting").value=sample.meeting_id;$("notes").value=sample.notes;$("mode").value="tagged";toggleMode();invalidate();
}
function toggleMode(){
  const isProposal=$("mode").value==="proposals";$("candidate-field").hidden=!isProposal;
  $("mode-hint").textContent=isProposal?"Paste the source notes and external JSON candidates below. This local demo does not call a model.":"Use TASK: or DECISION: followed by a title, owner and optional ISO date. Untagged lines are flagged for review.";invalidate();
}
function renderPreview(result) {
  const list=$("preview-items");list.replaceChildren();selected=new Set(result.items.map(x=>x.item_id));
  for(const row of result.items) {
    const wrap=node("label",undefined,"preview-item");
    const cb=document.createElement("input");cb.type="checkbox";cb.checked=true;cb.value=row.item_id;
    cb.addEventListener("change",()=>{if(cb.checked)selected.add(row.item_id);else selected.delete(row.item_id);updateSelection();});
    const info=node("div");info.append(node("b",row.title),node("small",row.kind+" · "+(row.owner||"Unassigned")+" · "+(row.due||"No deadline")));
    if(row.review_reasons.length)info.append(node("div",row.review_reasons.join(" · "),"warning"));
    wrap.append(cb,info);list.append(wrap);
  }
  $("warnings").replaceChildren(...result.warnings.map(text=>node("p",text,"warning")));
  $("preview-region").hidden=false;updateSelection();
}
function updateSelection(){
  $("preview-count").textContent=selected.size+" selected · "+$("preview-items").querySelectorAll("input").length+" extracted";
  $("import-button").disabled=selected.size===0||!previewPayload;
}
$("capture").addEventListener("submit",async event=>{
  event.preventDefault();
  const payload={meeting_id:$("meeting").value,notes:$("notes").value,mode:$("mode").value};
  if(payload.mode==="proposals"){
    try{payload.candidates=JSON.parse($("candidates").value);}catch{message("Candidate JSON must be a valid array.",true);return;}
  }
  invalidate();const requestRevision=revision;$("preview-button").disabled=true;
  try {const result=await api("/api/preview",payload);if(revision!==requestRevision)return;previewPayload=payload;renderPreview(result);message("Preview ready. Select the records you want to import.");}
  catch(error){message(error.message,true);}finally{$("preview-button").disabled=false;}
});
$("import-button").addEventListener("click",async()=>{
  if(!previewPayload)return;
  $("import-button").disabled=true;
  try{const result=await api("/api/import",{...previewPayload,selected_ids:[...selected]});await refresh();message(result.created+" created · "+result.duplicates+" already existed. Review flagged records in the queue.");}
  catch(error){message(error.message,true);}finally{updateSelection();}
});
$("select-all").addEventListener("click",()=>{for(const cb of $("preview-items").querySelectorAll("input")){cb.checked=true;selected.add(cb.value);}updateSelection();});
for(const field of ["meeting","notes","candidates"]) $(field).addEventListener("input",invalidate);
$("mode").addEventListener("change",toggleMode);
$("load-sample").addEventListener("click",loadSample);
$("search").addEventListener("input",renderQueue);
$("status-filter").addEventListener("change",renderQueue);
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
  const actorLabel=node("label","Reviewer label");const actor=document.createElement("input");actor.value="Demo reviewer";actor.required=true;actorLabel.append(actor);
  if(edit)body.append(actorLabel,node("p","This label is recorded for the demo audit; it is not an authenticated identity.","hint"));
  if(row.status==="review"&&(!row.owner||!row.due))body.append(node("p","Correct the missing owner and deadline, then approve.","warning"));
  if(edit)actions.append(button("Save metadata",async()=>{
    try{await api("/api/amend",{item_id:id,actor:actor.value,owner:owner.value||null,due:due.value||null});await refresh();await openDetail(id);message("Metadata saved and audited.");}catch(error){reportError(error);}
  }));
  async function transition(action){
    try{await api("/api/transition",{item_id:id,actor:actor.value,action});await refresh();await openDetail(id);message("Status updated and audited.");}catch(error){reportError(error);}
  }
  if(row.status==="review"){
    const approve=button("Approve for tracking",()=>transition("approve"),"primary");approve.disabled=!row.owner||!row.due;actions.append(approve,button("Reject",()=>transition("reject"),"danger"));
  }else if(row.status==="open")actions.append(button("Mark completed",()=>transition("complete"),"primary"));
  const auditContainer=node("div");body.append(node("h3","Audit history"),auditContainer);
  if(!$("detail-dialog").open)$("detail-dialog").showModal();
  try{const result=await api("/api/audit?item_id="+encodeURIComponent(id));if(activeItem!==id)return;for(const entry of result.audit){const div=node("div",undefined,"audit-row");div.append(node("strong",entry.action),node("small",entry.actor+" · "+new Date(entry.timestamp).toLocaleString()));auditContainer.append(div);}}
  catch(error){reportError(error);}
}
$("close-detail").addEventListener("click",()=>{activeItem=null;$("detail-dialog").close();});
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
  $("digest-dialog").showModal();
});
(async()=>{try{const session=await api("/api/session");token=session.token;sample=session.sample;loadSample();await refresh();}catch(error){message(error.message,true);}})();

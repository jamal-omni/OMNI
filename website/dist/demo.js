"use strict";

// Keep fragment targets clear when navigation wraps or the text size changes.
const header = document.querySelector("header.top");
if (header && "ResizeObserver" in window) {
  const syncHeader = () => {
    document.documentElement.style.setProperty("--header-height", header.offsetHeight + "px");
  };
  syncHeader();
  new ResizeObserver(syncHeader).observe(header);
}

const output=document.getElementById("demo-result");
const preview={
  time:()=> "Current time: "+new Intl.DateTimeFormat(undefined,{hour:"numeric",minute:"2-digit",second:"2-digit",timeZoneName:"short"}).format(new Date())+". This browser demonstration does not call an AI.",
  calc:()=> "Desktop action preview: OMNI would open Windows Calculator. This website does not launch apps or control your device.",
  notes:()=> "Local notes preview: your notes stay on your device in OMNI. This website does not save or read notes.",
  voice:()=> "Voice workflow preview: press Record in the desktop app, speak a short command, review the transcript, then choose Send. This website does not activate the microphone."
};
document.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>output.textContent=preview[b.dataset.action]()));
const providerOutput=document.querySelector("#provider-result");
document.querySelectorAll("[data-provider]").forEach(button=>button.addEventListener("click",()=>{
 document.querySelectorAll("[data-provider]").forEach(b=>b.setAttribute("aria-pressed",String(b===button)));
 providerOutput.textContent=button.dataset.provider==="Local"?"Local selected: built-in actions, no provider key needed; not a local language model.":button.dataset.provider+" selected in this illustration. The desktop integration uses your own provider credentials and explicit consent; this demo sends nothing.";
}));

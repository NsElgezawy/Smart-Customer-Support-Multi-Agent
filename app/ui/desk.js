const icons = {
  panels: "M3 4h18v16H3z M10 4v16",
  history: "M3 4v6h6 M3 10a9 9 0 1 1 2 8 M12 7v5l3 2",
  book: "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4.5 2.6Q12 12.5 12 14 M12 17v.2",
  chat: "M21 11.5a9 9 0 0 1-13 8L3 21l1.4-5A9 9 0 1 1 21 11.5Z M8 10h8 M8 14h5",
  down: "M6 9l6 6 6-6",
  file: "M14 2H6a2 2 0 0 0-2 2v16q0 2 2 2h12q2 0 2-2V8l-6-6v6h6 M8 12h8 M8 16h6",
  spark: "M10 5Q11 13 19 13Q11 14 10 22Q9 14 1 13Q9 12 10 5Z M18 2v6 M15 5h6 M20 17v4 M18 19h4",
  shield: "M12 2Q8 5 4 5v7q0 6 8 10 8-4 8-10V5Q16 5 12 2Z M8.5 12l2.5 2.5 5-5",
  close: "M6 6l12 12M6 18 18 6",
};

function node(tag, text, className) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (className) el.className = className;
  return el;
}

function button(title, callback, style = "outline") {
  const el = node("button", title, style);
  el.type = "button";
  el.onclick = callback;
  return el;
}

function passage(title, item) {
  const details = node("details", "");
  details.append(node("summary", title), node("p", item.text, "passage"));
  if (item.file) details.append(node("small", item.file), document.createElement("br"));
  if (/^https:\/\/(www\.)?zara\.com\//i.test(item.url)) {
    const link = node("a", item.url);
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    details.append(link);
  }
  return details;
}

// Build the letter from plain text. Never interpret an agent or reviewer edit as HTML.
function renderMessage(reply, text, headings) {
  let list;
  for (const line of text.split("\n")) {
    if (line.startsWith("• ")) {
      if (!list) {
        list = node("ul", "");
        reply.append(list);
      }
      const entry = node("li", "");
      const value = line.slice(2);
      const label = value.match(/^([^:]{1,28}:) /);
      if (label) entry.append(node("strong", label[1]), value.slice(label[1].length));
      else entry.textContent = value;
      list.append(entry);
      continue;
    }
    list = null;
    if (!line.trim()) continue;
    if (headings.includes(line)) reply.append(node("h3", line));
    else if (line === "VELORA Customer Support" || line === "خدمة عملاء فيلورا") {
      reply.append(node("strong", line, "signature"));
    } else reply.append(node("p", line));
  }
}

function caseNotes(notes, item) {
  const list = node("dl", "");
  for (const [label, value] of item.facts) {
    list.append(node("dt", label), node("dd", value));
  }
  const trace = node("details", "");
  trace.append(node("summary", "Agent trace"));
  for (const [name, facts] of Object.entries(item.trace)) {
    trace.append(node("strong", name[0].toUpperCase() + name.slice(1).replaceAll("_", " ")),
      node("pre", JSON.stringify(facts, null, 2)));
  }
  if (!Object.keys(item.trace).length) trace.append(node("p", "No agent completed."));
  notes.replaceChildren(node("h2", "Case notes"), list, trace);
  notes.hidden = false;
}

function historyEntry(item) {
  const entry = node("details", "");
  entry.append(node("summary", `${item.decision} / ${item.timestamp.slice(0,19)} UTC`),
    node("small", `Order: ${item.order_id || "Not supplied"} · Customer: ${item.customer_id || "Not supplied"} · Follow-up needed: ${item.needs_human ? "Yes" : "No"}`));
  function section(label, text) {
    const p = node("p", text, "passage");
    p.dir = "auto";
    entry.append(node("h3", label), p);
  }
  section("Complaint", item.complaint);
  if (item.reason) section("Reason for rejection", item.reason);
  if (item.draft !== item.final_text) section("Original draft", item.draft);
  section("Reviewed text", item.final_text);
  return entry;
}

export default function ({parentElement, data, setTriggerValue}) {
  const $ = selector => parentElement.querySelector(selector);
  const form = $("form"), message = $("#complaint"), order = $("#order"), customer = $("#customer");
  const result = $("#result"), empty = $("#empty"), status = $("#status"), sources = $("#sources");
  const dialog = $("dialog"), content = $("#content"), choices = $("#choices");
  const current = data.current;
  const labels = {success:"Needs review", handoff:"Follow-up required", blocked:"Blocked", error:"System error"};
  const title = item => item.decision || labels[item.status];
  const fields = [message, order, customer];
  const emptyHTML = empty.dataset.original || empty.innerHTML;
  empty.dataset.original = emptyHTML;
  parentElement.querySelectorAll("[data-icon]").forEach(el => {
    el.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor"
      stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[el.dataset.icon]}"/></svg>`;
  });

  function send(type, values = {}) {
    form.inert = true;
    result.inert = true;
    $("header").inert = true;
    setTriggerValue("action", {type, id:current?.id, ...values});
  }

  function fill(complaint = "", orderId = "", customerId = "") {
    message.value = complaint;
    order.value = orderId;
    customer.value = customerId;
    count();
  }

  function count() {
    $("#count").textContent = `${message.value.length.toLocaleString("en-US")} / 1,500`;
    $("#reset").hidden = !fields.some(field => field.value);
  }

  function resetDraft() {
    $("#notes").hidden = true;
    $("#notes").replaceChildren();
    status.textContent = "Awaiting input";
    status.className = "";
    empty.innerHTML = emptyHTML;
    empty.hidden = false;
    result.replaceChildren();
    result.hidden = true;
    $("#inputError").textContent = "";
    sources.open = false;
    $("#total").textContent = "0";
    $("#citations").textContent = "Generate a draft to see the policies it cites.";
  }

  function edit(value, error = "", rejecting = false) {
    const editor = node("textarea", "");
    editor.id = "editText";
    editor.dir = "auto";
    editor.setAttribute("aria-label", rejecting ? "Reason for rejection" : "Edit reply");
    editor.maxLength = rejecting ? 1500 : 12000;
    if (rejecting) editor.className = "reason";
    editor.value = value;
    const feedback = node("p", error, "error");
    feedback.setAttribute("role", "alert");
    const actions = node("div", "", "actions");
    actions.append(button(rejecting ? "Confirm rejection" : "Save changes",
      () => send(rejecting ? "reject" : "edit", {text:editor.value}), "primary"),
      button("Cancel", () => renderDraft(current)));
    result.replaceChildren(node("small", rejecting ? "Reason for rejection" :
      "Keep policy statements on separate lines. References stay in Policy sources."), editor, feedback, actions);
    editor.focus();
  }

  function renderDraft(item) {
    caseNotes($("#notes"), item);
    result.hidden = false;
    empty.hidden = true;
    result.replaceChildren();
    status.textContent = title(item);
    const safeOnly = ["blocked","error"].includes(item.status);
    status.className = safeOnly || item.decision === "Rejected" ? "bad" :
      item.status === "handoff" ? "warn" : "good";
    if (item.reason) {
      const reasons = {
        "Human follow-up requested":"A support representative needs to follow up on this case.",
        "Policy override or guarantee requested":"The customer requested a guarantee or policy exception. Refer the case to a representative.",
        "Evidence is partial or insufficient":"The policy doesn’t fully answer this question. Ask a representative to follow up.",
        "Customer or order details need verification":"Verify the customer and order details before responding.",
      };
      const note = safeOnly ? `Safe fallback only. Human follow-up required. ${item.reason}`
        : reasons[item.reason] || `${item.reason}.`;
      result.append(node("p", note, "notice"));
    }
    if (!safeOnly && !item.decision) result.append(node("small", "DRAFT — requires human approval", "approval"));
    const reply = node("div", "", "reply");
    reply.dir = "auto";
    reply.tabIndex = 0;
    result.append(reply);
    $("#total").textContent = item.sources.length;
    const citations = $("#citations");
    citations.replaceChildren();
    if (!item.sources.length) citations.textContent = "No policy sources to review for this reply.";
    if (item.evidence) citations.append(node("small", `Evidence: ${item.evidence}`));
    for (const source of item.sources) {
      const range = source.end && source.end !== source.page ? `pp. ${source.page}–${source.end}` : `p. ${source.page}`;
      citations.append(passage(`[${source.number}] ${source.section} (${range})`, source));
    }
    if (safeOnly) {
      reply.textContent = item.reply;
      return;
    }
    renderMessage(reply, item.reply, data.headings);
    const actions = node("div", "", "actions");
    if (item.decision) {
      result.append(node("small", item.decision === "Approved" ?
        "Approved — ready to send manually" : "Rejected — no message sent", "approval"));
      if (item.rejection) result.append(node("p", item.rejection, "passage"));
      if (item.decision === "Approved") {
        actions.append(button("Copy reply", async event => {
          const copy = event.currentTarget;
          try {
            await navigator.clipboard.writeText(item.reply);
            copy.textContent = "Copied";
          } catch {
            reply.textContent = item.reply;
            const selection = window.getSelection();
            selection.selectAllChildren(reply);
            copy.textContent = "Use your device’s copy command";
          }
        }));
        actions.append(button("Download approved reply", () => {
          const link = document.createElement("a");
          link.href = "data:text/plain;charset=utf-8," + encodeURIComponent(item.reply);
          link.download = "approved-reply.txt";
          link.click();
        }));
      }
    } else {
      if (item.edited) result.append(node("small", "Edited by reviewer"));
      actions.append(button("Approve", () => send("approve"), "primary"),
        button("Edit", () => edit(item.reply)), button("Reject", () => edit("", "", true)));
    }
    result.append(actions);
  }

  form.inert = result.inert = $("header").inert = false;
  const previousEdit = $("#editText")?.value;
  const rejecting = $("#editText")?.classList.contains("reason");
  resetDraft();
  if (current) {
    fill(current.complaint, current.order, current.customer);
    renderDraft(current);
    if (data.notice && previousEdit !== undefined) edit(previousEdit, data.notice, rejecting);
    else if (data.notice) result.append(node("p", data.notice, "error"));
    else $("#draftTitle").focus({preventScroll:true});
  } else if (data.notice) {
    $("#inputError").textContent = data.notice;
    const invalid = data.notice.includes("order id") ? order : data.notice.includes("customer id") ? customer : message;
    invalid.focus();
  }

  form.oninput = () => {count(); resetDraft();};
  $("#reset").onclick = () => {fill(); resetDraft(); message.focus();};
  form.onsubmit = event => {
    event.preventDefault();
    resetDraft();
    status.textContent = "Drafting";
    empty.replaceChildren(node("div", "", "progress"), node("h3", "Checking policies…"),
      node("p", "The first draft may take longer while the model loads."));
    if (window.innerWidth <= 900) $(".review").scrollIntoView({block:"start"});
    send("generate", {complaint:message.value, order:order.value, customer:customer.value});
  };

  function toggle(open) {
    choices.hidden = !open;
    $("#examples").setAttribute("aria-expanded", String(open));
  }
  $("#options").replaceChildren();
  for (const [name,text,id] of data.examples) {
    $("#options").append(button(name, () => {
      toggle(false);
      fill(text, id);
      resetDraft();
      message.focus();
    }, ""));
  }
  $("#examples").onclick = () => toggle(choices.hidden);
  $("#desk").onclick = e => {if (!e.target.closest(".picker")) toggle(false);};
  $(".picker").onfocusout = e => {if (!e.currentTarget.contains(e.relatedTarget)) toggle(false);};
  $(".picker").onkeydown = e => {
    if (e.key === "Escape") {toggle(false); $("#examples").focus();}
  };

  function modal(name) {
    $("#modalTitle").textContent = name;
    content.replaceChildren();
    dialog.showModal();
  }
  $("#close").onclick = () => dialog.close();
  dialog.onclick = e => {if (e.target === dialog && !dialog.matches(":hover")) dialog.close();};
  $("#workspace").onclick = () => message.focus();
  $("#history").onclick = () => {
    modal("Decision history");
    if (data.logNotice) content.append(node("p", data.logNotice, "error"));
    if (!data.history.length && !data.logNotice) content.append(node("p", "Approve or reject a draft to record the first decision."));
    for (const item of data.history) content.append(historyEntry(item));
  };
  $("#library").onclick = () => {
    modal("Policy library");
    if (!data.policies.length) {
      content.append(node("p", "The policy index is unavailable. Build the index and reload the workspace."));
      return;
    }
    const filter = node("input", "");
    filter.type = "search";
    filter.placeholder = "Search policies and FAQs";
    filter.setAttribute("aria-label", filter.placeholder);
    const list = node("div", "");
    content.append(filter, list);
    filter.oninput = () => {
      list.replaceChildren();
      for (const item of data.policies) {
        if (!`${item.title} ${item.section} ${item.text}`.toLowerCase().includes(filter.value.trim().toLowerCase())) continue;
        const end = item.end && item.end !== item.page ? `–${item.end}` : "";
        const section = item.title === item.section ? "" : `: ${item.section}`;
        list.append(passage(`${item.title}${section} (p. ${item.page}${end})`, item));
      }
      if (!list.childElementCount) list.append(node("p", "No matches. Try a shorter search term."));
    };
    filter.oninput();
    filter.focus();
  };
  $("#help").onclick = () => {
    modal("About VELORA Support Desk");
    content.append(node("p", "VELORA is a fictional retail brand for this academic demo. All customer and order records are synthetic."),
      node("p", "Enter an English or Arabic message, or load an example. The demo uses ZARA Egypt Help Center policies as reference material."),
      node("p", "Open Policy sources to check the draft against the Help Center. References stay here, separate from the customer message. Check the wording again after editing."),
      node("p", "Approve or reject the draft to record a decision in the shared local history. Approved replies can be copied or downloaded. Any required follow-up must be handled by a person."),
      node("p", "This desk cannot contact customers, refund purchases or change orders."),
      node("small", `PolicyRetriever (FAISS) / ${data.model}`));
  };
}

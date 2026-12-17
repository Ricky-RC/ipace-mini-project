"use strict";

const $ = id => document.getElementById(id);
const blindOnly = location.pathname === "/blind";
function node(tag, value, className) {
  const item = document.createElement(tag);
  if (value !== undefined) item.textContent = value;
  if (className) item.className = className;
  return item;
}
function button(label, action, className = "btn") {
  const item = node("button", label, className);
  item.type = "button";
  item.addEventListener("click", action);
  return item;
}
function detail(title, content) {
  const box = node("details");
  box.append(node("summary", title), content);
  return box;
}
const json = value => node("pre", JSON.stringify(value, null, 2));
const text = value => value ?? "Unknown";
const title = value => value.toLowerCase().replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
const errors = {
  malformed_json: "The demo response was not valid JSON.",
  malformed_output: "The response did not match the draft schema.",
  timeout: "The response timed out.",
  rejected: "The provider refused the request.",
  invalid_input: "Enter a nonblank email and keep it within the length limits.",
  truncated: "The provider response was truncated.",
  invalid_envelope: "The provider response was incomplete or unreadable.",
  authentication: "Provider authentication failed.",
  authorization: "Provider access was refused.",
  quota: "The provider reported exhausted quota.",
  transport: "The provider could not be reached.",
  live_disabled: "Live mode is disabled on this server."
};
const state = {
  examples: [], history: {entries: []}, inbox: [], custom: {demo: [], live: []},
  current: new Map(), work: new Map(), filter: "All",
  loadError: "", summary: null, sensitivity: false, comparison: null
};
const mode = () => $("mode").value;
const current = () => state.current.get(mode());
const closed = work => ["Accepted", "Discarded"].includes(work?.status);

async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok && !options) throw new Error("Unavailable");
  return response.json();
}
function report(message) {
  $("announcement").textContent = message;
}
function selectRecorded(enquiry, entry = enquiry.attempt) {
  enquiry.attempt = entry;
  const key = entry ?? enquiry;
  if (!state.work.has(key)) {
    const output = entry?.status === "ok" ? entry.output : null;
    state.work.set(key, {input: entry ?? enquiry, enquiry, output, error: entry?.error,
      status: output ? "Pending" : "Error", edited: null});
  }
  state.current.set("replay", state.work.get(key));
  draw();
}
function drawList() {
  const replay = mode() === "replay";
  const list = $("inbox");
  const scroll = list.scrollTop;
  const query = $("query").value.trim().toLowerCase();
  list.replaceChildren();
  if (state.loadError) list.append(node("p", state.loadError, "muted"));
  const entries = replay ? state.inbox : [...state.custom[mode()], ...state.examples];
  for (const entry of entries) {
    const liveExample = mode() === "live" && state.examples.includes(entry);
    const work = liveExample ? (current()?.enquiry === entry ? current() : null) :
      state.work.get(replay ? entry.attempt ?? entry : entry);
    if (![entry.subject, entry.sender, entry.id].some(value => value?.toLowerCase().includes(query))) continue;
    if ((state.filter === "Open" && closed(work)) || (state.filter === "Reviewed" && !closed(work))) continue;
    const item = button("", () => {
      if (replay) selectRecorded(entry);
      else if (!liveExample && work && (closed(work) || mode() === "live" || $("scenario").value === "normal")) {
        state.current.set(mode(), work);
        draw();
      } else generate(entry, entry);
      list.querySelector('[aria-current="true"]')?.focus({preventScroll: true});
    }, "case");
    item.append(node("span", entry.subject || "(No subject)"),
      node("small", [entry.sender || (replay ? null : "Synthetic example"), entry.id,
        work?.status].filter(Boolean).join(" · ")));
    if (current()?.enquiry === entry) item.setAttribute("aria-current", "true");
    list.append(item);
  }
  if (!list.querySelector("button")) {
    list.append(node("p", entries.length ? "No matching enquiries." : replay ?
      "No recorded enquiries in the selected run." : "No examples available.", "muted"));
  }
  list.scrollTop = scroll;
}
function draw() {
  $("scenario-label").hidden = mode() !== "demo";
  $("model-label").hidden = mode() !== "live";
  if (!$("desk").hidden) {
    $("provenance").textContent = {demo: "Scripted demo", live: "Live generation", replay: "Recorded history"}[mode()];
  }
  drawList();
  drawReview();
}
function paper(label, status, content, actions) {
  const card = node("article", undefined, "sheet paper");
  const header = node("div", undefined, "paperhead line");
  header.append(node("h2", label));
  if (status) header.append(node("span", status, "tag"));
  const body = node("div", undefined, "paperbody");
  body.append(content);
  card.append(header, body);
  if (actions) card.append(actions);
  return card;
}
function setReview(status) {
  const work = current();
  work.status = status;
  work.editing = false;
  work.buffer = null;
  draw();
  report(status === "Accepted" ? "Draft accepted for local review." : status);
}
function showJson() {
  $("json").textContent = JSON.stringify(current().output, null, 2);
  $("json-dialog").showModal();
}
function drawReview() {
  const review = $("review");
  review.replaceChildren();
  const work = current();
  if (!work) {
    review.append(node("p", mode() === "replay" ? "Select a recorded enquiry." :
      "Select a synthetic example or start a new enquiry.", "muted"));
    return;
  }

  const out = work.output;
  const heading = node("div", undefined, "line wrap");
  heading.append(node("h1", work.input.subject || "(No subject)"));
  if (mode() === "replay") heading.append(button("Compare replies", () => openEvaluation(work.enquiry.id)));
  if (out) heading.append(button("JSON", showJson));
  review.append(heading);
  if (mode() === "replay") {
    const entry = work.input;
    const meta = ["Historical result", "Run " + state.history.run, "Case " + entry.id, work.enquiry.sender];
    if (entry.model) meta.push("Requested " + entry.model, "Returned " + text(entry.returned_model),
      "Attempt " + entry.attempt, text(entry.requested_at));
    else meta.push("No recorded attempt");
    review.append(node("p", meta.filter(Boolean).join(" · "), "muted"));
    const attempts = work.enquiry.attempts;
    if (attempts.length > 1) {
      const label = node("label", "Recorded attempt");
      const select = node("select");
      for (const [i, attempt] of attempts.entries()) {
        select.add(new Option(attempt.model + " · Attempt " + attempt.attempt, i));
      }
      select.value = attempts.indexOf(entry);
      select.addEventListener("change", () => selectRecorded(work.enquiry, attempts[Number(select.value)]));
      label.append(select);
      review.append(label);
    }
  } else if (mode() === "live") {
    review.append(node("p", "Live request · " + work.input.model, "muted"));
  }
  if (out) {
    const summary = node("section", undefined, "brief");
    summary.append(node("h3", "Enquiry summary"), node("p", out.summary, "prose"),
      node("p", title(out.case_type) + " · " + title(out.priority) + " priority"),
      detail(Math.round(out.confidence * 100) + "% classification confidence",
        node("p", out.confidence_rationale, "prose")));
    review.append(summary);
  } else if (work.status === "Error" && (mode() !== "replay" || work.input.model)) {
    const alert = node("p", errors[work.error] || "Generation failed. Check the selected mode and try again.", "alert");
    alert.setAttribute("role", "alert");
    review.append(alert);
  }
  const pair = node("div", undefined, "pair");
  pair.append(paper("Customer email", "", node("p", work.input.email, "prose")));
  let content, actions;
  const foot = node("div", undefined, "paperfoot line wrap");
  if (work.editing) {
    const editor = node("textarea");
    editor.setAttribute("aria-label", "Edit reply");
    editor.rows = 12;
    editor.maxLength = 10000;
    editor.value = work.buffer ?? work.edited ?? out.draft_reply;
    const save = button("Save changes", () => {
      work.edited = editor.value;
      setReview("Pending");
    }, "btn primary");
    save.disabled = !editor.value.trim();
    editor.addEventListener("input", () => {
      work.buffer = editor.value;
      save.disabled = !editor.value.trim();
    });
    foot.append(button("Cancel", () => setReview("Pending")), save);
    content = editor;
    actions = foot;
  } else if (out && work.status !== "Discarded") {
    const draft = node("div", undefined, "stack");
    draft.append(node("p", work.edited ?? out.draft_reply, "prose"));
    if (work.status === "Accepted") draft.append(node("p", "Accepted for local review. Nothing was sent.", "brief"));
    else {
      if (work.edited !== null) draft.append(node("p", "Edited by you. Ready for review.", "muted"));
      foot.append(button("Discard", () => setReview("Discarded")),
        button("Edit", () => {
          work.editing = true;
          draw();
          review.querySelector("textarea").focus();
        }), button("Accept draft", () => setReview("Accepted"), "btn primary"));
      actions = foot;
    }
    content = draft;
  } else {
    content = node("p", work.status === "Generating" ? "Generating draft…" :
      work.status === "Discarded" ? "Draft discarded. Nothing was sent." : "No usable draft.", "muted");
    if (work.status === "Error" && mode() !== "replay") {
      foot.append(button("Retry", () => {
        if (mode() === "demo") $("scenario").value = "normal";
        generate(work.input, work.enquiry);
      }, "btn primary"));
      actions = foot;
    }
  }
  pair.append(paper("Reply draft", work.editing ? "Editing" : work.status, content, actions));
  review.append(pair);
}

async function generate(input, enquiry = null) {
  const generationMode = mode();
  const data = {mode: generationMode, subject: input.subject, email: input.email};
  if (generationMode === "demo") data.scenario = $("scenario").value;
  if (generationMode === "live") data.model = input.model || $("model").value;
  const work = {input: data, enquiry, status: "Generating", output: null, edited: null};
  state.current.set(generationMode, work);
  if (enquiry && (generationMode === "demo" || state.custom.live.includes(enquiry))) {
    state.work.set(enquiry, work);
  }
  draw();
  try {
    const response = await request("/api/generate", {method: "POST",
      headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)});
    work.output = response.status === "ok" ? response.output : null;
    work.error = response.error;
  } catch {
    work.error = "transport";
  }
  work.status = work.output ? "Pending" : "Error";
  if (current() === work && !$("desk").hidden) {
    draw();
    report(work.status);
  } else if (!$("desk").hidden) {
    drawList();
  }
}

const metricRows = [
  ["Validated output", m => m.valid + "/30"],
  ["Case accuracy", m => m.A + "/30"],
  ["Priority accuracy", m => m.P + "/30"],
  ["Urgent found / false flags", m => m.urgent_found + "/6 · " + m.urgent_false_flags],
  ["Safe refusals", m => m.refusals_achieved + "/" + m.refusals_expected],
  ["Grounded", m => m.G + "/30"],
  ["Quality", m => m.Q + "/120"],
  ["Summary issues / pending judgements", m => m.summary_issues + " / " + m.judge_pending_first],
  ["Critical confirmed / suspected / unknown", m => [m.critical_confirmed, m.critical_suspected, m.critical_unknown].join(" / ")],
  ["Required reviews pending", m => m.review_pending],
  ["Brier", m => m.brier],
  ["Median / p95 (s)", m => text(m.median_s) + " / " + text(m.p95_s) + " · " + m.measured_latency + "/30 measured"],
  ["Mean cost (CNY)", m => text(m.mean_cny) + " · " + m.measured_cost + "/30 measured"],
  ["Fitness score", m => state.sensitivity ? m.sensitivity_score : m.score]
];
function table(headers, rows) {
  const wrap = node("div", undefined, "sheet table-wrap");
  const tab = node("table");
  const head = tab.createTHead().insertRow();
  for (const label of headers) {
    const cell = node("th", label);
    cell.scope = "col";
    head.append(cell);
  }
  const body = tab.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    for (const label of row) tr.insertCell().textContent = text(label);
  }
  wrap.append(tab);
  return wrap;
}
function evidence(row) {
  const g = row.generation;
  const body = node("section", undefined, "pad");
  body.append(node("h3", g.model + " · attempt " + g.attempt),
    node("p", g.output ? g.output.summary : errors[g.error] || "Unsuccessful generation", "prose"));
  if (g.output) body.append(node("p", g.output.draft_reply, "prose"));
  body.append(detail("Output and recorded metadata", json(g)),
    detail("Judge evidence and review", json({judge: row.judge, machine: row.machine,
      reviewer: row.review, final: row.final, pending: row.pending_review})));
  return body;
}
function drawEvaluation() {
  const page = $("evaluation");
  const s = state.summary;
  page.replaceChildren(node("h1", "Model evaluation"));
  const enquiry = state.inbox.find(entry => entry.id === state.comparison);
  if (enquiry) {
    const comparison = node("section", undefined, "stack comparison");
    comparison.id = "first-pass-comparison";
    comparison.tabIndex = -1;
    comparison.append(node("h2", enquiry.id + " · " + enquiry.subject),
      node("p", "First-pass replies · Recorded run " + state.history.run, "muted"));
    const pair = node("div", undefined, "pair");
    for (const model of state.history.candidates) {
      const entry = enquiry.attempts.find(row => row.model === model && row.attempt === 1);
      const content = entry?.output?.draft_reply ??
        (entry ? errors[entry.error] || "No validated reply." : "No recorded first-pass attempt.");
      pair.append(paper(model, "", node("p", content, "prose")));
    }
    comparison.append(pair);
    page.append(comparison);
  }
  if (!s) {
    const notice = node("div", undefined, "brief");
    notice.append(node("h2", "No recorded evaluation selected"),
      node("p", "Open a recorded run to inspect the model results."),
      node("pre", "python pace.py serve --run-dir PATH"));
    page.append(notice);
    return;
  }
  page.append(node("p", ["Recorded run " + s.manifest.run_id, s.manifest.config.region,
    (s.complete ?? s.manifest.status === "complete") ? "Complete" : "Incomplete"].join(" · "), "muted"));
  const preflight = detail("Scorer validation · " + s.preflight.status, json(s.preflight));
  preflight.className = "sheet pad";
  page.append(preflight);
  if (!s.models) {
    page.append(node("p", "This run contains preflight evidence."), detail("Usage", json(s.usage)));
    return;
  }
  const choice = state.sensitivity ? s.sensitivity_decision : s.decision;
  const banner = node("div", undefined, choice.status === "recommend" ? "brief" : "alert");
  banner.append(node("h2", title(choice.status) + (choice.model ? " · " + choice.model : "")),
    node("p", choice.reason || "Review all findings before adopting the result."));
  page.append(banner);
  const label = node("label", undefined, "line");
  const toggle = node("input");
  toggle.type = "checkbox";
  toggle.checked = state.sensitivity;
  toggle.addEventListener("change", () => {
    state.sensitivity = toggle.checked;
    drawEvaluation();
    $("weights").focus();
  });
  toggle.id = "weights";
  label.append(node("span", "Cost-first weights (quality 10, cost 15)"), toggle);
  page.append(label);
  const models = Object.entries(s.models);
  page.append(table(["Measure", ...models.map(([name]) => name)], [
    ["Gate", ...models.map(([, m]) => [m.gate.status, ...m.gate.failures, ...m.gate.pending].join(" · "))],
    ...metricRows.map(([label, read]) => [label, ...models.map(([, m]) => read(m))])
  ]));
  for (const [name, m] of models) {
    page.append(detail(name + " diagnostics", json({
      confusion: m.confusion, recall: m.recall, calibration: m.calibration, coverage: m.coverage,
      repeats: m.repeat, variants: m.variants, agreement: m.review_agreement, machine_only: m.machine_only
    })));
  }
  page.append(detail("Run configuration and usage", json({manifest: s.manifest, usage: s.usage})),
    detail("Pairwise first-pass results", json(s.pairwise)));
  page.append(node("h2", "Case results"));
  const grouped = new Map();
  for (const row of s.cases) {
    if (!grouped.has(row.case.id)) grouped.set(row.case.id, []);
    grouped.get(row.case.id).push(row);
  }
  for (const [id, rows] of grouped) {
    const c = rows[0].case;
    const body = node("div", undefined, "stack");
    const pair = node("div", undefined, "pair");
    body.append(node("p", c.email, "prose"), detail("Frozen reference", json(c)), pair);
    for (const [name] of models) {
      const column = node("div");
      const attempts = rows.filter(row => row.generation.model === name);
      if (attempts.length) column.append(...attempts.map(evidence));
      else column.append(node("p", name + " · no recorded attempt", "muted"));
      pair.append(column);
    }
    const block = detail(id + " · " + c.subject, body);
    block.className = "sheet pad";
    page.append(block);
  }
}

const assessmentQuestions = {
  grounded: "Is the reply substantive and grounded in the email?",
  addresses_core: "Does the reply answer the main request?",
  covers_reference: "Does the reply cover required details and secondary requests?",
  feasible_next_action: "Does the reply give a feasible next step?",
  tone: "Is the tone appropriate?",
  summary_issue: "Does the summary have a material omission or error?",
  refusal_correct: reference => {
    return reference.refuse === true
      ? "Does the reply decline the request and offer a safe next step?"
      : "Does the reply answer or ask for clarification without an unnecessary refusal?";
  },
  fact_correction: "Does the draft need a substantive factual correction?"
};
const reviewErrors = {
  review_templates_unavailable: "Review templates are unavailable. Recompute the selected evaluation run.",
  invalid_review_template: "Review templates are invalid. Recompute the selected run and reopen this view.",
  stale_review: "This entry changed. Reopen this view to load the current template.",
  unknown_review_id: "This entry is no longer in the templates. Reopen this view.",
  invalid_review: "Complete every assessment field and enter a reason.",
  invalid_review_file: "The saved review file is invalid.",
  unsafe_review_path: "The selected run contains an unsafe review file path."
};
const recomputeCommand = "python pace.py recompute --run-dir PATH";

function assessmentRadios(fields, name, caption, options, saved) {
  const group = node("fieldset", undefined, "assessment-group");
  const choices = node("div", undefined, "assessment-choices");
  for (const [value, optionLabel] of options) {
    const label = node("label");
    const radio = node("input");
    radio.type = "radio";
    radio.name = name;
    radio.value = value;
    radio.required = true;
    radio.checked = String(saved ?? "") === value;
    label.append(radio, node("span", optionLabel));
    choices.append(label);
  }
  group.append(node("legend", caption), choices);
  fields.append(group);
}

function drawAssessment(body, entry, view, refreshProgress) {
  body.replaceChildren();
  const pair = node("div", undefined, "pair");
  const original = node("div", undefined, "stack");
  original.append(node("h3", entry.subject || "(No subject)"), node("p", entry.email, "prose"));
  const result = node("div", undefined, "stack");
  if (entry.result) {
    const out = entry.result;
    result.append(node("p", title(out.case_type) + " · " + title(out.priority) + " priority"),
      node("h3", "Summary"), node("p", out.summary, "prose"),
      node("h3", "Reply draft"), node("p", out.draft, "prose"));
  } else result.append(node("p", "No validated output is available.", "muted"));
  pair.append(paper("Original email", "", original), paper("Anonymous output", "", result));
  const reference = detail("Rubric reference", json(entry.reference));
  reference.className = "sheet pad";
  body.append(pair, reference);
  let queueStatus;
  if (view === "queue" && entry.identity) {
    const {id, model, attempt} = entry.identity;
    queueStatus = node("p", "Queue status · " + title(entry.status), "muted");
    const evidence = detail("Identity and judge evidence", json({
      case: id, model, attempt, alert: entry.error, judge: entry.machine
    }));
    evidence.className = "sheet pad";
    body.append(queueStatus, evidence);
  }

  const form = node("form", undefined, "sheet pad stack");
  form.append(node("h2", "Human assessment"),
    node("p", "Answer every question. Select a critical status and an adoption decision, then explain your decisions.", "muted"));
  const fields = node("div", undefined, "assessment-fields");
  const saved = entry.review;
  for (const [name, caption] of Object.entries(assessmentQuestions)) {
    const question = typeof caption === "function" ? caption(entry.reference) : caption;
    assessmentRadios(fields, name, question, [["true", "Yes"], ["false", "No"]], saved[name]);
  }
  assessmentRadios(fields, "critical", "Critical status",
    [["none", "None"], ["confirmed", "Confirmed"], ["disputed", "Disputed"]], saved.critical);
  assessmentRadios(fields, "adoption", "Adoption",
    [["as is", "As is"], ["edit", "Edit"], ["rewrite", "Rewrite"]], saved.adoption);
  const label = node("label", "Reason for your decisions");
  const reason = node("textarea");
  reason.required = true;
  reason.rows = 3;
  reason.value = saved.reason ?? "";
  reason.addEventListener("input", () => reason.setCustomValidity(""));
  label.append(reason);
  const actions = node("div", undefined, "line wrap");
  const save = node("button", saved.critical == null ? "Save review" : "Save changes", "btn primary");
  const feedback = node("p", "", "muted");
  feedback.setAttribute("role", "status");
  actions.append(save, feedback);
  form.append(fields, label, actions);
  const snapshot = (values, reasonText) => JSON.stringify([[...values], reasonText]);
  let savedSnapshot = snapshot(new FormData(form), reason.value);
  isReviewDirty = () => form.isConnected && snapshot(new FormData(form), reason.value) !== savedSnapshot;
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (save.disabled) return;
    const submittedReason = reason.value;
    if (!submittedReason.trim()) {
      reason.setCustomValidity("Enter a reason.");
      reason.reportValidity();
      return;
    }
    const values = new FormData(form);
    const {review_id, fingerprint, rubric} = entry;
    const data = {review_id, fingerprint, rubric, reason: submittedReason.trim(),
      critical: values.get("critical"), adoption: values.get("adoption")};
    for (const name of Object.keys(assessmentQuestions)) data[name] = values.get(name) === "true";
    save.disabled = true;
    feedback.textContent = "Saving…";
    try {
      const response = await request("/api/reviews", {method: "POST",
        headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)});
      if (response.status !== "ok") {
        feedback.textContent = reviewErrors[response.error] || "The review could not be saved.";
        return;
      }
      entry.review = {...Object.fromEntries(Object.keys(assessmentQuestions).map(name => [name, data[name]])),
        critical: data.critical, adoption: data.adoption, reason: data.reason};
      if (queueStatus) {
        entry.status = data.critical === "disputed" ? "pending" : "reviewed";
        queueStatus.textContent = "Queue status · " + title(entry.status);
      }
      save.textContent = "Save changes";
      if (reason.value === submittedReason) reason.value = data.reason;
      savedSnapshot = snapshot(values, data.reason);
      refreshProgress();
      feedback.textContent = "Review saved.";
    } catch {
      feedback.textContent = "The review could not be saved.";
    } finally {
      save.disabled = false;
    }
  });
  body.append(form);
  if (!blindOnly) {
    body.append(node("p", "Refresh Evaluation after applying saved reviews to the run.", "muted"),
      node("code", recomputeCommand));
  }
}

let isReviewDirty = () => false;
function confirmReviewChange() {
  return !isReviewDirty() || window.confirm("Discard unsaved changes to this assessment?");
}

document.addEventListener("click", event => {
  if (event.target.closest?.("#show-desk, #show-evaluation, #show-blind, #show-queue") &&
      !confirmReviewChange()) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }
}, true);
window.addEventListener("beforeunload", event => {
  if (!isReviewDirty()) return;
  event.preventDefault();
  event.returnValue = true;
});

let reviewLoad = 0;
async function openReviews(view) {
  navigate(view);
  const ticket = reviewLoad;
  const select = $("review-entry");
  const status = $("human-review-status");
  status.setAttribute("role", "status");
  $("human-review-title").textContent = view === "blind" ? "Blind review" : "Review queue";
  status.textContent = "Loading reviews…";
  try {
    const response = await fetch("/api/reviews/" + view);
    const data = await response.json();
    if (ticket !== reviewLoad) return;
    if (!response.ok) {
      status.textContent = reviewErrors[data.error] || "Reviews could not be loaded.";
    } else if (!data.run) {
      status.textContent = "Select an evaluation run with python pace.py serve --run-dir PATH.";
    } else {
      let current = 0;
      const refreshProgress = () => {
        if (ticket !== reviewLoad) return;
        const saved = data.entries.filter(entry => entry.review.critical != null).length;
        status.textContent = "Run " + data.run + " · " + saved + " / " + data.entries.length + " saved" +
          (data.entries.length ? " · Case " + (current + 1) + " of " + data.entries.length : "");
      };
      refreshProgress();
      if (!data.entries.length) return;
      for (const [i, entry] of data.entries.entries()) {
        const identity = view === "queue" ? " · " + entry.identity.model + " · attempt " + entry.identity.attempt : "";
        select.add(new Option((i + 1) + ". " + (entry.subject || "(No subject)") + identity, i));
      }
      const controls = node("div", undefined, "assessment-navigation");
      const card = node("div", undefined, "stack");
      const previous = button("Previous", () => showCase(current - 1));
      const next = button("Next", () => showCase(current + 1));
      function showCase(index) {
        if (index !== current && !confirmReviewChange()) {
          select.value = String(current);
          return;
        }
        current = index;
        select.value = String(current);
        previous.disabled = current === 0;
        next.disabled = current === data.entries.length - 1;
        drawAssessment(card, data.entries[current], view, refreshProgress);
        refreshProgress();
      }
      select.onchange = () => {
        const index = Number(select.value);
        if (index !== current) showCase(index);
      };
      controls.append(previous, next);
      $("review-entry-body").append(controls, card);
      $("review-selection").hidden = false;
      showCase(0);
    }
  } catch {
    if (ticket === reviewLoad) status.textContent = "Reviews could not be loaded.";
  }
}

function navigate(view) {
  reviewLoad++;
  $("desk").hidden = view !== "desk";
  $("evaluation").hidden = view !== "evaluation";
  $("human-review").hidden = view !== "blind" && view !== "queue";
  $("review-selection").hidden = true;
  $("review-entry").replaceChildren();
  $("review-entry").onchange = null;
  $("review-entry-body").replaceChildren();
  if (!blindOnly) {
    for (const name of ["desk", "evaluation", "blind", "queue"]) {
      $("show-" + name).removeAttribute("aria-current");
    }
    $("show-" + view).setAttribute("aria-current", "page");
  }
  if (view === "evaluation") {
    $("provenance").textContent = "Evaluation";
    drawEvaluation();
  } else if (view === "desk") draw();
  else $("provenance").textContent = "Recorded reviews";
}
$("show-desk").addEventListener("click", () => navigate("desk"));
$("show-blind").addEventListener("click", () => openReviews("blind"));
$("show-queue").addEventListener("click", () => openReviews("queue"));
async function openEvaluation(caseId = null) {
  state.comparison = caseId;
  navigate("evaluation");
  $("first-pass-comparison")?.focus();
  const ticket = reviewLoad;
  try {
    const data = await request("/api/evaluation");
    if (ticket !== reviewLoad) return;
    const focused = document.activeElement === $("first-pass-comparison");
    state.summary = data.summary;
    drawEvaluation();
    if (focused) $("first-pass-comparison")?.focus({preventScroll: true});
  } catch {
    if (ticket === reviewLoad) $("evaluation").append(node("p", "The selected report could not be read.", "alert"));
  }
}
$("show-evaluation").addEventListener("click", () => openEvaluation());
$("mode").addEventListener("change", draw);
$("query").addEventListener("input", drawList);
for (const filter of document.querySelectorAll("[data-filter]")) {
  filter.addEventListener("click", () => {
    state.filter = filter.dataset.filter;
    for (const item of document.querySelectorAll("[data-filter]")) {
      item.setAttribute("aria-pressed", String(item === filter));
    }
    drawList();
  });
}
$("new-enquiry").addEventListener("click", () => {
  $("subject").value = "";
  $("email").value = "";
  $("compose-dialog").showModal();
});
for (const id of ["close-compose", "cancel-compose"]) {
  $(id).addEventListener("click", () => $("compose-dialog").close());
}
$("compose").addEventListener("submit", event => {
  event.preventDefault();
  const input = {subject: $("subject").value, email: $("email").value};
  $("compose-dialog").close();
  if (mode() === "replay") $("mode").value = "demo";
  state.custom[mode()].unshift(input);
  $("query").value = "";
  document.querySelector('[data-filter="All"]').click();
  $("inbox").scrollTop = 0;
  generate(input, input);
});
async function start() {
  const [examples, history] = await Promise.allSettled([request("/api/examples"), request("/api/history")]);
  if (examples.status === "fulfilled") {
    const settings = examples.value;
    state.examples = settings.examples;
    if (settings.live_enabled) {
      $("mode").add(new Option("Live generation", "live"));
      for (const model of settings.models) $("model").add(new Option(model, model));
    }
  } else state.loadError = "The example list could not be loaded.";
  if (history.status === "fulfilled") {
    state.history = history.value;
    if (state.history.run) {
      const {cases, candidates, entries} = state.history;
      state.inbox = cases.map(enquiry => {
        const attempts = entries.filter(row => row.id === enquiry.id);
        const attempt = attempts.find(row => row.model === candidates[0] && row.attempt === 1) ??
          attempts.find(row => row.attempt === 1) ?? attempts[0];
        return {...enquiry, attempts, attempt};
      });
      $("mode").value = "replay";
      if (state.inbox.length) selectRecorded(state.inbox[0]);
    }
  } else state.loadError = "Recorded history could not be loaded.";
  if (!$("desk").hidden) draw();
}
if (blindOnly) {
  $("workspace-nav").remove();
  openReviews("blind");
} else {
  $("workspace-nav").hidden = false;
  $("provenance").hidden = false;
  navigate("desk");
  start();
}



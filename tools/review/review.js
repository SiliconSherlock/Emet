/*
 * The review page (tools/review.py). Not part of the published website.
 *
 * It lists the claims, shows one at a time with its passages in Hebrew and
 * English, and sends what the reviewer changes to the review server on this
 * computer, which checks it and saves it into data/claims.json. It talks to
 * no other address. Text is only ever placed with textContent, never as HTML.
 */
"use strict";

(function () {
  const $ = (id) => document.getElementById(id);
  const list = $("list"), editor = $("editor"), message = $("message");

  let meta = null;      // topics, roles, pattern names, books
  let claims = [];      // one row per claim, for the list
  let view = null;      // the claim being edited, with its texts
  let dirty = false;    // changed but not saved
  let lines = [];       // the lines, each a list of claim numbers
  let holders = [];     // where each passage's words are shown, to refresh them as references are typed

  // el("label", {class: "inline"}, "text", otherElement) builds an element.
  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    for (const [name, value] of Object.entries(attrs || {})) {
      if (name === "on") {
        for (const [event, handler] of Object.entries(value)) {
          node.addEventListener(event, handler);
        }
      } else if (value === true) {
        node.setAttribute(name, "");
      } else if (value !== false && value !== null && value !== undefined) {
        node.setAttribute(name, value);
      }
    }
    node.append(...parts(kids));
    return node;
  }

  // The children to add: lists inside lists are opened out, and nothing is left out as "null".
  function parts(kids) {
    return kids.flat(Infinity).filter((kid) => kid !== null && kid !== undefined && kid !== false);
  }

  function say(text, good) {
    message.textContent = text;
    message.className = text ? (good ? "ok" : "bad") : "";
  }

  // Ask the review server. A body makes it a save; the header marks it as ours.
  async function ask(path, body) {
    const options = body === undefined ? {} : {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Emet-Review": "1" },
      body: JSON.stringify(body),
    };
    try {
      const response = await fetch(path, options);
      return await response.json();
    } catch (problem) {
      return { errors: ["The review server did not answer. Is tools/review.py still running?"] };
    }
  }

  // ------------------------------------------------------------ the list

  function shown(row) {
    const which = $("show").value;
    const done = row.passages > 0 && row.verified === row.passages;
    if (which === "retired" ? !row.retired : row.retired && which !== "all") {
      return false;
    }
    if ((which === "todo" && done) || (which === "done" && !done)) {
      return false;
    }
    const words = $("find").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const text = (row.id + " " + Number(row.id.slice(2)) + " " + row.claim).toLowerCase();
    return words.every((word) => text.includes(word));
  }

  function drawList() {
    const live = claims.filter((row) => !row.retired);
    const passages = live.reduce((sum, row) => sum + row.passages, 0);
    const verified = live.reduce((sum, row) => sum + row.verified, 0);
    const whole = live.filter((row) => row.passages && row.verified === row.passages).length;
    $("progress").textContent = `${verified} of ${passages} passages verified · ` +
      `${whole} of ${live.length} claims complete`;
    list.replaceChildren(...claims.filter(shown).map((row) => el("li", null,
      el("button", {
        type: "button",
        "aria-current": view && view.claim.id === row.id ? "true" : null,
        on: { click: () => open(row.id) },
      },
      el("span", { class: "id" }, row.id),
      el("span", null, row.retired ? "(retired) " + row.claim : row.claim),
      el("span", { class: "count" + (row.verified === row.passages ? " done" : "") },
        `${row.verified}/${row.passages}`)))));
  }

  async function loadList() {
    const answer = await ask("/api/claims");
    if (answer.errors) {
      return say(answer.errors.join("\n"), false);
    }
    claims = answer.claims;
    meta = answer.meta;
    lines = answer.lines;
    drawList();
  }

  // ------------------------------------------------------------ one claim

  async function open(id) {
    if (dirty && !window.confirm("Leave this claim without saving your changes?")) {
      return;
    }
    const answer = await ask("/api/claim/" + id);
    if (answer.errors) {
      return say(answer.errors.join("\n"), false);
    }
    view = answer;
    dirty = false;
    say("", true);
    window.location.hash = id;
    drawList();
    drawClaim();
    editor.scrollTop = 0;
  }

  function changed() {
    dirty = true;
  }

  // A claim that has no number yet. It gets the next number when it is first saved.
  function openNew() {
    if (dirty && !window.confirm("Leave this claim without saving your changes?")) {
      return;
    }
    view = {
      claim: { id: "new", claim: "", topic: Object.keys(meta.topics)[0], cited: [], flags: [], patterns: [],
        passages: [{ book: "Isaiah", ref: "", role: "reply", verified: false, source: null }] },
      texts: {}, cited: {}, lines: [], note: "",
    };
    dirty = false;
    say("", true);
    window.location.hash = "";
    drawList();
    drawClaim();
    editor.scrollTop = 0;
  }

  // Ask for the words of the references as they now stand (the server downloads a chapter it lacks).
  async function refreshTexts() {
    const mine = view;
    const answer = await ask("/api/texts", { claim: view.claim });
    if (answer.errors || view !== mine) {
      return;
    }
    view.texts = answer.texts;
    view.cited = answer.cited;
    if (answer.problem) {
      say(answer.problem, false);
    }
    for (const holder of holders) {
      holder.node.replaceChildren(holder.draw());
    }
  }

  // An input tied to one field of an object: typing updates the object.
  function field(object, name, attrs) {
    const input = el(attrs && attrs.rows ? "textarea" : "input", { ...attrs, on: {
      ...(attrs && attrs.on),
      input: () => { object[name] = input.value; changed(); },
    } });
    input.value = object[name] === null || object[name] === undefined ? "" : object[name];
    return input;
  }

  function choice(object, name, options, redraw) {
    const select = el("select", { on: { change: () => {
      object[name] = select.value;
      changed();
      if (redraw) { drawClaim(); }
    } } }, Object.entries(options).map(([value, label]) => el("option", { value }, label)));
    select.value = object[name];
    return select;
  }

  function tick(object, name, label, redraw) {
    const box = el("input", { type: "checkbox", on: { change: () => {
      object[name] = box.checked;
      changed();
      if (redraw) { drawClaim(); }
    } } });
    box.checked = Boolean(object[name]);
    return el("label", { class: "inline" }, box, label);
  }

  function remove(array, item, label) {
    return el("button", { type: "button", class: "quiet", on: { click: () => {
      array.splice(array.indexOf(item), 1);
      changed();
      drawClaim();
    } } }, label || "Remove");
  }

  function verseText(rows, withHebrew) {
    if (!rows) {
      return el("p", { class: "hint" }, "The text shows here after saving. If it does not, the verse " +
        "may not exist or its chapter may need downloading.");
    }
    const column = (lang) => el("div", { class: lang, lang: lang === "he" ? "he" : null },
      rows.flatMap((row) => [el("sup", null, row.n), row[lang] + " "]));
    return withHebrew ? el("div", { class: "text" }, column("en"), column("he")) : el("div", null, column("en"));
  }

  function passageCard(claim, passage) {
    const books = Object.fromEntries(meta.books.map((book) => [book, book]));
    const words = el("div", null);
    const holder = { node: words, draw: () => (passage.ref.trim()
      ? verseText(view.texts[passage.book + " " + passage.ref.trim()], true)
      : el("p", { class: "hint" }, "Type a chapter and verse, such as 53:5 or 52:13-53:12.")) };
    holders.push(holder);
    words.append(holder.draw());
    const book = choice(passage, "book", books);
    book.addEventListener("change", refreshTexts);
    return el("div", { class: "card " + passage.role + (passage.verified ? " verified" : "") },
      el("div", { class: "row" },
        el("label", null, "Book", book),
        el("label", null, "Chapter:verse (Hebrew numbering)",
          field(passage, "ref", { size: 12, on: { change: refreshTexts } })),
        el("label", null, "King James number, if different", field(passage, "kjv", { size: 10 })),
        el("label", null, "Shown as", choice(passage, "role", meta.roles, true)),
        remove(claim.passages, passage)),
      words,
      el("div", { class: "row" },
        tick(passage, "verified", "Verified", true),
        el("label", null, "Source it was checked against", field(passage, "source", { size: 44 }))));
  }

  function drawClaim() {
    const claim = view.claim;
    const isNew = claim.id === "new";
    claim.patterns = claim.patterns || [];
    claim.flags = claim.flags || [];
    const all = { source: "" };
    holders = [];

    const citedText = el("div", null);
    const citedHolder = { node: citedText, draw: () => el("div", null, claim.cited.map((cite) =>
      el("div", { class: "kjv" }, el("strong", null, cite + " (King James) "), verseText(view.cited[cite], false)))) };
    holders.push(citedHolder);
    citedText.append(citedHolder.draw());
    const cited = el("textarea", { rows: Math.max(2, claim.cited.length), on: { input: () => {
      claim.cited = cited.value.split("\n").map((line) => line.trim()).filter(Boolean);
      changed();
    }, change: refreshTexts } });
    cited.value = claim.cited.join("\n");

    editor.replaceChildren(...parts([
      el("h2", null, isNew ? "New claim" : claim.id + (claim.retired ? " (retired)" : "")),
      isNew ? el("p", { class: "hint" }, "It gets the next number when you save it. A number is never reused.")
        : el("p", { class: "hint" }, el("a", { class: "preview", href: "site/" + Number(claim.id.slice(2)) + "/",
          target: "_blank", rel: "noopener" }, "See " + claim.id + " as on the website"),
        " (as it was when the website was last rebuilt)"),
      view.lines.length ? el("p", { class: "hint" }, "In " + view.lines.join(", ") +
        ". Take it out of its lines in data/claims.json before retiring it.") : null,
      el("label", null, "The claim, in one sentence", field(claim, "claim", { rows: 2 })),
      el("div", { class: "row" },
        el("label", null, "Topic", choice(claim, "topic", meta.topics)),
        tick(claim, "retired", "Retired (left out of the site and book)")),
      el("label", null, "Verses the claim cites, one per line, King James names and numbering " +
        "(Matthew 1:22-23, Isaiah 7:14, Psalms 22:16, 1 Samuel 2:1)", cited),
      citedText,

      el("h3", null, "Source-check labels"),
      claim.flags.length ? claim.flags.map((flag) => flagRow(claim, flag)) : el("p", { class: "hint" }, "None."),
      el("button", { type: "button", on: { click: () => {
        claim.flags.push(newFlag("words-differ"));
        changed();
        drawClaim();
      } } }, "Add a source-check label"),

      el("h3", null, "Patterns (draft judgements)"),
      el("ul", { class: "fixed" }, claim.patterns.map((tag) => el("li", null,
        choice(tag, "kind", meta.patterns), field(tag, "see", { size: 22, placeholder: "Isaiah 7:16" }),
        remove(claim.patterns, tag)))),
      el("button", { type: "button", on: { click: () => {
        claim.patterns.push({ kind: Object.keys(meta.patterns)[0], see: "" });
        changed();
        drawClaim();
      } } }, "Add a pattern"),

      el("h3", null, "TaNaKh passages"),
      el("div", { class: "row" },
        el("label", null, "Source for all of them", field(all, "source", { size: 44 })),
        el("button", { type: "button", on: { click: () => {
          if (!all.source.trim()) {
            return say("Type the source first.", false);
          }
          for (const passage of claim.passages) {
            passage.verified = true;
            passage.source = passage.source || all.source.trim();
          }
          changed();
          drawClaim();
        } } }, "Mark every passage verified")),
      claim.passages.map((passage) => passageCard(claim, passage)),
      el("button", { type: "button", on: { click: () => {
        claim.passages.push({ book: "Isaiah", ref: "", role: "reply", verified: false, source: null });
        changed();
        drawClaim();
      } } }, "Add a passage"),

      el("h3", null, "Reviewer\u2019s note"),
      el("p", { class: "hint" }, "Not shown on the site or in the book. It is saved in data/review-notes.json, which anyone can read " +
        "if the repository is public."),
      field(view, "note", { rows: 3 }),

      el("div", { class: "save" },
        el("button", { type: "button", class: "main", on: { click: () => save(false) } }, "Save"),
        el("button", { type: "button", on: { click: () => save(true) } }, "Save and open the next unfinished claim"))]));
  }

  // ------------------------------------------------------------ source-check labels

  // A label holds exactly the fields its kind needs; the wording is fixed and is filled in by the build.
  function newFlag(kind) {
    const flag = { kind };
    for (const name of meta.flags[kind].fields) {
      flag[name] = name === "nt" ? [] : "";
    }
    return flag;
  }

  function flagRow(claim, flag) {
    const kinds = Object.fromEntries(Object.entries(meta.flags).map(([kind, info]) => [kind, info.label]));
    const kind = el("select", { on: { change: () => {
      const fresh = newFlag(kind.value);
      for (const name of Object.keys(fresh)) {
        if (name !== "kind" && flag[name] !== undefined) { fresh[name] = flag[name]; }
      }
      claim.flags[claim.flags.indexOf(flag)] = fresh;
      changed();
      drawClaim();
    } } }, Object.entries(kinds).map(([value, label]) => el("option", { value }, label)));
    kind.value = flag.kind;
    const has = (name) => meta.flags[flag.kind].fields.includes(name);
    const fromNt = claim.cited.filter((cite) => meta.ntBooks.some((book) => cite.startsWith(book + " ")));
    const passages = Object.fromEntries([["", "(choose)"]].concat(
      claim.passages.filter((p) => p.ref).map((p) => [p.book + " " + p.ref, p.book + " " + p.ref])));
    if (has("tanakh") && !(flag.tanakh in passages)) { passages[flag.tanakh] = flag.tanakh; }
    return el("div", { class: "flag" },
      el("label", null, "Label", kind),
      has("nt") ? el("label", null, "Which of the claim\u2019s New Testament citations",
        el("span", null, fromNt.length ? fromNt.map((cite) => {
          const box = el("input", { type: "checkbox", on: { change: () => {
            flag.nt = fromNt.filter((c) => (c === cite ? box.checked : flag.nt.includes(c)));
            changed();
          } } });
          box.checked = flag.nt.includes(cite);
          return el("label", { class: "inline" }, box, cite);
        }) : el("span", { class: "hint" }, "Add a New Testament citation above first."))) : null,
      has("named") ? el("label", null, "Book it names",
        choice(flag, "named", Object.fromEntries([["", "(choose)"]].concat(meta.books.map((b) => [b, b]))))) : null,
      has("tanakh") ? el("label", null, "TaNaKh passage (one of those below)", choice(flag, "tanakh", passages)) : null,
      remove(claim.flags, flag));
  }

  // ------------------------------------------------------------ lines

  function drawLines() {
    const name = (id) => (claims.find((row) => row.id === id) || { claim: "(not a claim)" }).claim;
    const redraw = () => { changed(); drawLines(); };
    const move = (array, from, to) => { array.splice(to, 0, array.splice(from, 1)[0]); redraw(); };
    editor.replaceChildren(...parts([
      el("h2", null, "Lines"),
      el("p", { class: "hint" }, "A line is a list of claims often raised one after another, in order. " +
        "Lines are numbered L-01, L-02 \u2026 in the order shown here; a line needs two claims or more."),
      lines.map((line, n) => {
        const add = el("input", { size: 8, placeholder: "42", "aria-label": "Claim number to add" });
        const addIt = () => {
          const number = add.value.trim().replace(/^c-?/i, "");
          if (!/^\d{1,3}$/.test(number)) { return say("Type a claim number, such as 42.", false); }
          line.claims.push("C-" + number.padStart(3, "0"));
          redraw();
        };
        add.addEventListener("keydown", (event) => { if (event.key === "Enter") { addIt(); } });
        return el("div", { class: "line" },
          el("h3", null, "L-" + String(n + 1).padStart(2, "0"),
            el("button", { type: "button", disabled: n === 0, on: { click: () => move(lines, n, n - 1) } }, "Move up"),
            el("button", { type: "button", disabled: n === lines.length - 1,
              on: { click: () => move(lines, n, n + 1) } }, "Move down"),
            el("button", { type: "button", class: "quiet", on: { click: () => {
              if (window.confirm("Remove this line?")) { lines.splice(n, 1); redraw(); }
            } } }, "Remove line")),
          el("ol", null, line.claims.map((id, i) => el("li", null,
            el("strong", null, id + " "), name(id),
            el("button", { type: "button", disabled: i === 0, "aria-label": "Earlier",
              on: { click: () => move(line.claims, i, i - 1) } }, "\u2191"),
            el("button", { type: "button", disabled: i === line.claims.length - 1, "aria-label": "Later",
              on: { click: () => move(line.claims, i, i + 1) } }, "\u2193"),
            el("button", { type: "button", class: "quiet", on: { click: () => { line.claims.splice(i, 1); redraw(); } } },
              "Remove")))),
          el("div", { class: "row" }, add, el("button", { type: "button", on: { click: addIt } }, "Add claim")));
      }),
      el("button", { type: "button", on: { click: () => { lines.push({ claims: [] }); redraw(); } } }, "Add a line"),
      el("div", { class: "save" },
        el("button", { type: "button", class: "main", on: { click: saveLines } }, "Save the lines"))]));
  }

  async function openLines() {
    if (dirty && !window.confirm("Leave without saving your changes?")) {
      return;
    }
    await loadList();
    view = null;
    dirty = false;
    say("", true);
    window.location.hash = "lines";
    drawList();
    drawLines();
    editor.scrollTop = 0;
  }

  async function saveLines() {
    const answer = await ask("/api/lines", { lines });
    if (answer.errors) {
      return say("Not saved:\n" + answer.errors.join("\n"), false);
    }
    lines = answer.lines;
    dirty = false;
    drawLines();
    say("Saved the lines.", true);
  }

  async function save(thenNext) {
    const answer = await ask("/api/claim/" + view.claim.id, { claim: view.claim, note: view.note });
    if (answer.errors) {
      return say("Not saved:\n" + answer.errors.join("\n"), false);
    }
    const id = answer.claim.id;
    view = answer;
    window.location.hash = id;
    dirty = false;
    await loadList();
    say("Saved " + id + ".", true);
    const next = thenNext && claims.find((row) => !row.retired && row.verified < row.passages && row.id > id);
    if (next) {
      await open(next.id);
      say("Saved " + id + ".", true);
    } else {
      drawClaim();
    }
  }

  // ------------------------------------------------------------ start-up

  async function job(button, path, working) {
    button.disabled = true;
    say(working, true);
    const answer = await ask(path, {});
    button.disabled = false;
    say(answer.errors ? answer.errors.join("\n") : answer.output || "Done.", !answer.errors && answer.ok);
    if (view && view.claim.id !== "new" && !answer.errors) {
      const fresh = await ask("/api/claim/" + view.claim.id);
      if (!fresh.errors && !dirty) {
        view = fresh;
        drawClaim();
      }
    }
  }

  $("fetch").addEventListener("click", () => job($("fetch"), "/api/fetch", "Downloading verse text…"));
  $("build").addEventListener("click", () => job($("build"), "/api/build", "Rebuilding the website…"));
  $("publish").addEventListener("click", () => job($("publish"), "/api/publish",
    "Rebuilding the book and the website and running the tests. This takes a minute or two…"));
  $("new").addEventListener("click", openNew);
  $("lines").addEventListener("click", openLines);
  $("find").addEventListener("input", drawList);
  $("show").addEventListener("change", drawList);
  window.addEventListener("beforeunload", (event) => {
    if (dirty) {
      event.preventDefault();
    }
  });

  loadList().then(() => {
    const id = window.location.hash.slice(1);
    if (/^C-\d{3}$/.test(id)) {
      open(id);
    } else if (id === "lines") {
      openLines();
    }
  });
})();

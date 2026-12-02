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

  // An input tied to one field of an object: typing updates the object.
  function field(object, name, attrs) {
    const input = el(attrs && attrs.rows ? "textarea" : "input", { ...attrs, on: {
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
    const key = passage.book + " " + passage.ref;
    const books = Object.fromEntries(meta.books.map((book) => [book, book]));
    return el("div", { class: "card " + passage.role + (passage.verified ? " verified" : "") },
      el("div", { class: "row" },
        el("label", null, "Book", choice(passage, "book", books)),
        el("label", null, "Chapter:verse (Hebrew numbering)", field(passage, "ref", { size: 12 })),
        el("label", null, "King James number, if different", field(passage, "kjv", { size: 10 })),
        el("label", null, "Shown as", choice(passage, "role", meta.roles, true)),
        remove(claim.passages, passage)),
      verseText(view.texts[key], true),
      el("div", { class: "row" },
        tick(passage, "verified", "Verified", true),
        el("label", null, "Source it was checked against", field(passage, "source", { size: 44 }))));
  }

  function drawClaim() {
    const claim = view.claim;
    claim.patterns = claim.patterns || [];
    claim.flags = claim.flags || [];
    const all = { source: "" };

    const citedText = claim.cited.map((cite) => el("div", { class: "kjv" },
      el("strong", null, cite + " (King James) "), verseText(view.cited[cite], false)));
    const cited = el("textarea", { rows: Math.max(2, claim.cited.length), on: { input: () => {
      claim.cited = cited.value.split("\n").map((line) => line.trim()).filter(Boolean);
      changed();
    } } });
    cited.value = claim.cited.join("\n");

    editor.replaceChildren(...parts([
      el("h2", null, claim.id + (claim.retired ? " (retired)" : "")),
      view.lines.length ? el("p", { class: "hint" }, "In " + view.lines.join(", ") +
        ". Take it out of its lines in data/claims.json before retiring it.") : null,
      el("label", null, "The claim, in one sentence", field(claim, "claim", { rows: 2 })),
      el("div", { class: "row" },
        el("label", null, "Topic", choice(claim, "topic", meta.topics)),
        tick(claim, "retired", "Retired (left out of the site and book)")),
      el("label", null, "Verses the claim cites, one per line, King James numbering", cited),
      citedText,

      el("h3", null, "Source-check labels"),
      claim.flags.length ? el("ul", { class: "fixed" }, claim.flags.map((flag, i) =>
        el("li", null, el("span", null, view.flagText[i] || flag.kind), remove(claim.flags, flag))))
        : el("p", { class: "hint" }, "None."),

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

  async function save(thenNext) {
    const id = view.claim.id;
    const answer = await ask("/api/claim/" + id, { claim: view.claim, note: view.note });
    if (answer.errors) {
      return say("Not saved:\n" + answer.errors.join("\n"), false);
    }
    view = answer;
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
    if (view && !answer.errors) {
      const fresh = await ask("/api/claim/" + view.claim.id);
      if (!fresh.errors && !dirty) {
        view = fresh;
        drawClaim();
      }
    }
  }

  $("fetch").addEventListener("click", () => job($("fetch"), "/api/fetch", "Downloading verse text…"));
  $("build").addEventListener("click", () => job($("build"), "/api/build", "Rebuilding the website…"));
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
    }
  });
})();

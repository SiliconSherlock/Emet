/*
 * Emet workbench. This is the site's only script, and the front page is the
 * only page that loads it. Everything on the site still works without it:
 * the list of claims is plain links, and each claim has its own page.
 *
 * What it does, all within the front page:
 *
 *  - Search and filter. As you type, or pick a topic or book, it shows or
 *    hides the claims already listed on the page. A verse ("Isaiah 53:5")
 *    finds the claims that cite it or are answered from it; anything else is
 *    looked up as words. build.py gives each claim in the list
 *    these attributes:
 *        data-n        the claim number
 *        data-search   the claim, its verse references and book names
 *        data-topic    the topic the claim is filed under
 *        data-refs     every verse on the claim's page, as "isaiah:7.10.7.16"
 *                      (book, then first and last chapter.verse)
 *        data-cites    the books the claim cites
 *        data-answers  the books its TaNaKh passages come from
 *    Words typed are highlighted in the results with <mark> elements.
 *  - Reader. On a wide screen, clicking a claim shows it in the reader pane
 *    beside the list, by pointing the pane's frame at that claim's own page
 *    on this site (for claim 42, "42/panel.html"). On a narrow screen the
 *    reader pane is hidden and links open the claim's page as usual.
 *  - Keys. "/" jumps to the search box; the up and down arrows step through
 *    the results. A claim number and Enter opens that claim.
 *  - Address bar. The search, filters and chosen claim are kept in the address
 *    (?q=...&topic=...&book=...&in=...&c=...) so a view can be bookmarked or
 *    shared.
 *    Opening a claim in the reader adds one step for the Back button.
 *    The search boxes on other pages send people here the same way.
 *
 * What it does not do: it loads nothing, sends nothing and stores nothing.
 * No network requests, no cookies, no local storage. The page's Content
 * Security Policy (default-src 'none') would block network requests anyway.
 * It never turns text into HTML: it only sets textContent, attributes, and
 * the hidden property, so whatever is typed stays plain text.
 */
"use strict";

(function () {
  const form = document.getElementById("search");
  const input = document.getElementById("q");
  const topicSelect = document.getElementById("topic");
  const bookSelect = document.getElementById("book");
  const where = document.getElementById("where");
  const list = document.getElementById("claims");
  const heading = document.getElementById("list-heading");
  const status = document.getElementById("search-status");
  const readerPane = document.getElementById("reader-pane");
  let reader = document.getElementById("reader");
  if (!form || !input || !topicSelect || !bookSelect || !where || !list || !heading || !status) {
    return;
  }

  const items = Array.from(list.children);
  const total = items.length;
  const byNumber = new Map(items.map((item) => [item.dataset.n, item]));
  const radios = Array.from(where.querySelectorAll("input[type=radio]"));

  // The original text of each result, so highlighting can be redone each time.
  const originals = new Map();
  for (const item of items) {
    for (const part of item.querySelectorAll(".text, .refs")) {
      originals.set(part, part.textContent);
    }
  }

  let selected = null;

  // ------------------------------------------------------------ reading input

  // "42", "042", "C-042", "c42" -> "42", if there is a claim 42. Otherwise null.
  function claimNumber(query) {
    const match = /^\s*c?\s*-?\s*0*(\d+)\s*$/i.exec(query);
    if (match && byNumber.has(match[1])) {
      return match[1];
    }
    return null;
  }

  // Book names a verse can be looked up by: the book list's own names, with
  // numbered books in both orders ("samuel i", "1 samuel").
  const bookNames = [];
  for (const option of bookSelect.options) {
    if (option.value) {
      const name = option.value.replace(/-/g, " ");
      const numbered = /^(.+) (i+)$/.exec(name);
      bookNames.push([name, option.value]);
      if (numbered) {
        bookNames.push([numbered[2].length + " " + numbered[1], option.value]);
      }
    }
  }
  // Short forms that are not simply the start of the name.
  const shortForms = {
    gn: "genesis", ex: "exodus", lv: "leviticus", nm: "numbers", dt: "deuteronomy", psalm: "psalms",
    pr: "proverbs", jb: "job", dn: "daniel", ezk: "ezekiel", hb: "habakkuk", zc: "zechariah",
    mt: "matthew", mk: "mark", lk: "luke", jn: "john", rm: "romans", phil: "philippians",
  };

  // "Isaiah 53", "ps 22:16", "1 Sam 7:12-16" -> the books it can mean, the
  // chapter, and the first and last verse (null for a whole chapter).
  // null if it is not a verse reference.
  function reference(query) {
    const match = /^\s*((?:[123]\s*)?[a-z][a-z ]*?)\.?\s*(\d+)(?:\s*[:.]\s*(\d+)(?:\s*[-–]\s*(\d+))?)?\s*$/i.exec(query);
    if (!match) {
      return null;
    }
    const typed = match[1].toLowerCase().replace(/^([123])\s*/, "$1 ");
    const name = shortForms[typed] || typed;
    let found = bookNames.filter(([known]) => known === name);
    if (found.length === 0) {
      found = bookNames.filter(([known]) => known.startsWith(name));
    }
    if (found.length === 0) {
      return null;
    }
    const first = match[3] ? Number(match[3]) : null;
    return {
      books: found.map(([, book]) => book),
      chapter: Number(match[2]),
      first: first,
      last: match[4] ? Math.max(first, Number(match[4])) : first,
    };
  }

  // Does the claim cite, or is it answered from, any of these verses?
  function hasReference(item, wanted) {
    return item.dataset.refs.split(" ").some((entry) => {
      const [book, span] = entry.split(":");
      const [c1, v1, c2, v2] = span.split(".").map(Number);
      if (!wanted.books.includes(book) || wanted.chapter < c1 || wanted.chapter > c2) {
        return false;
      }
      return wanted.first === null ||
        ((wanted.chapter > c1 || wanted.last >= v1) && (wanted.chapter < c2 || wanted.first <= v2));
    });
  }

  // "Isaiah 53, virgin" -> ["isaiah", "53", "virgin"]
  function searchWords(query) {
    return query
      .toLowerCase()
      .replace(/[“”‘’"',;()]/g, " ")
      .split(/\s+/)
      .filter((word) => word !== "");
  }

  function chosenPlace() {
    const radio = radios.find((r) => r.checked);
    return radio ? radio.value : "";
  }

  function setPlace(value) {
    for (const radio of radios) {
      radio.checked = radio.value === value;
    }
  }

  // The chosen option's name, without its "(12)".
  function chosenName(select) {
    const option = select.options[select.selectedIndex];
    return option && option.value ? option.textContent.replace(/\s*\(\d+\)$/, "") : "";
  }

  // ------------------------------------------------------------ filtering

  function hasBook(item, book, place) {
    const cites = item.dataset.cites.split(" ").includes(book);
    const answers = item.dataset.answers.split(" ").includes(book);
    if (place === "cites") {
      return cites;
    }
    if (place === "answers") {
      return answers;
    }
    return cites || answers;
  }

  // Rewrite an element's text with every typed word wrapped in <mark>.
  function highlight(element, words) {
    const text = originals.get(element);
    element.textContent = "";
    const lower = text.toLowerCase();
    const marked = new Array(text.length).fill(false);
    for (const word of words) {
      let at = lower.indexOf(word);
      while (at !== -1) {
        marked.fill(true, at, at + word.length);
        at = lower.indexOf(word, at + word.length);
      }
    }
    let start = 0;
    while (start < text.length) {
      let end = start;
      while (end < text.length && marked[end] === marked[start]) {
        end += 1;
      }
      const piece = text.slice(start, end);
      if (marked[start]) {
        const mark = document.createElement("mark");
        mark.textContent = piece;
        element.append(mark);
      } else {
        element.append(piece);
      }
      start = end;
    }
  }

  function describe(shown, words, book, place) {
    const parts = [];
    if (words.length > 0) {
      parts.push("matching “" + input.value.trim() + "”");
    }
    if (topicSelect.value) {
      parts.push("on “" + chosenName(topicSelect) + "”");
    }
    if (book) {
      const how = place === "cites" ? "citing " : place === "answers" ? "answered from " : "involving ";
      parts.push(how + chosenName(bookSelect));
    }
    return parts.join(", ");
  }

  function filter() {
    const words = searchWords(input.value);
    const number = claimNumber(input.value);
    const wanted = number ? null : reference(input.value);
    const topic = topicSelect.value;
    const book = bookSelect.value;
    const place = chosenPlace();
    where.disabled = book === "";

    let shown = 0;
    for (const item of items) {
      const matches =
        item.dataset.n === number ||
        ((topic === "" || item.dataset.topic === topic) &&
          (book === "" || hasBook(item, book, place)) &&
          (wanted ? hasReference(item, wanted)
            : words.every((word) => item.dataset.search.includes(word))));
      item.hidden = !matches;
      if (matches) {
        shown += 1;
        for (const part of item.querySelectorAll(".text, .refs")) {
          highlight(part, words);
        }
      }
    }

    const filtering = words.length > 0 || topic !== "" || book !== "";
    if (!filtering) {
      heading.textContent = "All " + total + " evangelical claims";
    } else {
      heading.textContent = shown === 1 ? "1 evangelical claim" : shown + " evangelical claims";
    }
    status.textContent = describe(shown, words, book, place);
    if (filtering && shown === 0) {
      status.textContent += ". Nothing matches: try fewer words, or another topic or book.";
    }
    if (number) {
      const link = document.createElement("a");
      link.className = "go";
      link.href = number + "/index.html";
      link.textContent = "Open claim " + number + " →";
      link.addEventListener("click", (event) => {
        if (readerShown()) {
          event.preventDefault();
          select(number, true, true);
        }
      });
      status.append(" ", link);
    }
    rememberInAddress();
  }

  // ------------------------------------------------------------ reader pane

  function readerShown() {
    return Boolean(readerPane && reader && readerPane.offsetParent !== null);
  }

  // Show a page of this site in the reader. The frame is replaced by a copy of
  // itself (same attributes, including the sandbox) that starts on the new
  // page. Pointing the old frame at it would add a Back step that changes the
  // reader but not the list.
  function showInReader(page) {
    const copy = reader.cloneNode(false);
    copy.src = page;
    reader.replaceWith(copy);
    reader = copy;
  }

  // Mark a claim as the chosen one and show it. null: no claim is chosen.
  function choose(number) {
    const item = byNumber.get(number) || null;
    if (selected) {
      selected.classList.remove("selected");
      selected.querySelector("a").removeAttribute("aria-current");
    }
    selected = item;
    if (item) {
      item.classList.add("selected");
      const link = item.querySelector("a");
      link.setAttribute("aria-current", "true");
      // Keyboard focus in the list moves along; in the search box it stays.
      if (list.contains(document.activeElement)) {
        link.focus({ preventScroll: true });
      }
    }
    if (readerShown()) {
      showInReader(item ? item.dataset.n + "/panel.html" : "welcome.html");
    }
  }

  // Choose a claim and keep it in the address. newStep: also add a step for
  // the Back button.
  function select(number, scrollList, newStep) {
    const item = byNumber.get(number);
    if (!item) {
      return;
    }
    const changed = item !== selected;
    choose(number);
    if (scrollList) {
      item.scrollIntoView({ block: "nearest" });
    }
    rememberInAddress(newStep && changed);
  }

  // Open a claim: in the reader on a wide screen, otherwise its own page.
  function open(number) {
    if (readerShown()) {
      select(number, true, true);
    } else {
      window.location.href = number + "/index.html";
    }
  }

  function step(direction) {
    const visible = items.filter((item) => !item.hidden);
    if (visible.length === 0) {
      return;
    }
    let index = visible.indexOf(selected);
    index = index === -1 ? 0 : Math.max(0, Math.min(visible.length - 1, index + direction));
    select(visible[index].dataset.n, true, false);
  }

  // ------------------------------------------------------------ address bar

  function rememberInAddress(newStep) {
    const url = new URL(window.location.href);
    const values = {
      // A claim number on its own is a way to open a claim, not a search to keep.
      q: claimNumber(input.value) ? "" : input.value.trim(),
      topic: topicSelect.value,
      book: bookSelect.value,
      in: bookSelect.value ? chosenPlace() : "",
      c: selected ? selected.dataset.n : "",
    };
    for (const [key, value] of Object.entries(values)) {
      if (value) {
        url.searchParams.set(key, value);
      } else {
        url.searchParams.delete(key);
      }
    }
    if (newStep) {
      window.history.pushState(null, "", url);
    } else {
      window.history.replaceState(null, "", url);
    }
  }

  // Set the search box and filters from the address, and redo the filtering.
  function readAddress(params) {
    const query = params.get("q") || "";
    const book = params.get("book") || "";
    const topic = params.get("topic") || "";
    const has = (select, value) => Array.from(select.options).some((option) => option.value === value);
    const known = has(bookSelect, book);
    const place = params.get("in");
    input.value = query;
    topicSelect.value = has(topicSelect, topic) ? topic : "";
    bookSelect.value = known ? book : "";
    setPlace(known && ["cites", "answers"].includes(place) ? place : "");
    filter();
  }

  // ------------------------------------------------------------ events

  input.addEventListener("input", filter);
  topicSelect.addEventListener("change", filter);
  bookSelect.addEventListener("change", filter);
  for (const radio of radios) {
    radio.addEventListener("change", filter);
  }

  // Enter: a claim number opens that claim. Otherwise the results are
  // already filtered; on a phone, close the keyboard so they can be seen.
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const number = claimNumber(input.value);
    if (number) {
      open(number);
    } else {
      input.blur();
    }
  });

  // A plain click on a result shows it in the reader, when there is one.
  // Ctrl/Cmd/Shift-click still opens the claim's page in a new tab or window.
  list.addEventListener("click", (event) => {
    const link = event.target.closest("a.row");
    if (!link || !readerShown() || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
      return;
    }
    event.preventDefault();
    select(link.parentElement.dataset.n, false, true);
  });

  document.addEventListener("keydown", (event) => {
    const typing = event.target === input;
    const inField = event.target.closest("input, select, textarea");
    if (event.key === "/" && !inField) {
      event.preventDefault();
      input.focus();
      input.select();
    } else if ((event.key === "ArrowDown" || event.key === "ArrowUp") && readerShown() &&
               (typing || event.target.closest("#claims"))) {
      event.preventDefault();
      step(event.key === "ArrowDown" ? 1 : -1);
    }
  });

  // Back and Forward: make the list, filters and reader match the address.
  window.addEventListener("popstate", () => {
    const params = new URL(window.location.href).searchParams;
    const number = params.get("c");
    choose(byNumber.has(number) ? number : null); // before readAddress, which keeps the choice
    readAddress(params);
    if (selected) {
      selected.scrollIntoView({ block: "nearest" });
    }
  });

  // ------------------------------------------------------------ start-up

  // Arriving with ?q=...&topic=...&book=...&in=...&c=... (from a link, a bookmark, or
  // a search box on another page).
  const params = new URL(window.location.href).searchParams;
  const arriving = params.get("q") || "";
  const arrivingNumber = claimNumber(arriving);
  if (arrivingNumber && !readerShown()) {
    window.location.replace(arrivingNumber + "/index.html");
    return;
  }
  if (arrivingNumber) {
    params.delete("q");
  }
  readAddress(params);
  const start = arrivingNumber || params.get("c");
  if (start && byNumber.has(start)) {
    select(start, true, false);
  }
})();

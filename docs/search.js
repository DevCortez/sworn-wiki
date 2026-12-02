(() => {
  const root = document.body.dataset.root || '';
  const input = document.querySelector('#search');
  const panel = document.querySelector('#results');
  let loading;
  let active = -1;
  let request = 0;

  function showLinkedTable() {
    const target = document.getElementById(location.hash.slice(1));
    if (target?.matches('details[id^="levels-"], details[id^="rva-"]')) {
      target.open = true;
      target.scrollIntoView({block: 'start'});
    }
  }
  showLinkedTable();
  window.addEventListener('hashchange', showLinkedTable);


  function normalize(value) {
    return value.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  }

  function loadIndex() {
    if (!loading) {
      loading = new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = root + 'records.js';
        script.onload = () => resolve(records.map(([name, path, kind, detail, aliases]) => ({
          name, path, kind, detail,
          title: normalize(name),
          content: normalize([name, detail, aliases, kind].join(' '))
        })));
        script.onerror = () => {
          loading = null;
          script.remove();
          reject(new Error('The search index could not be loaded. Try again.'));
        };
        document.head.append(script);
      });
    }
    return loading;
  }

  async function matches(query) {
    const phrase = normalize(query);
    if (!phrase) return [];
    const words = phrase.split(' ');
    const index = await loadIndex();
    const found = [];
    for (const row of index) {
      if (!words.every(word => row.content.includes(word))) continue;
      let score = row.title === phrase ? 100 : row.title.startsWith(phrase) ? 70 :
        row.title.includes(phrase) ? 55 : words.every(word => row.title.includes(word)) ? 40 : 0;
      if (row.kind === 'Blessing' || row.kind === 'Guide') score += 10;
      if (row.detail && normalize(row.detail).includes(phrase)) score += 3;
      found.push({ row, score });
    }
    found.sort((a,b) => b.score-a.score || a.row.name.length-b.row.name.length || a.row.name.localeCompare(b.row.name));
    return found.map(hit => hit.row);
  }

  function searchURL(query) {
    return root + 'search.html?' + new URLSearchParams({q:query});
  }

  function resultLink(row) {
    const link = document.createElement('a');
    link.href = root + row.path;
    const title = document.createElement('strong');
    title.textContent = row.name;
    const tag = document.createElement('small');
    tag.textContent = row.kind;
    link.append(title, tag);
    if (row.detail) {
      const detail = document.createElement('span');
      detail.className = 'result-detail';
      detail.textContent = row.detail;
      link.append(detail);
    }
    return link;
  }

  function closePanel() {
    request++;
    panel.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
    active = -1;
  }

  async function suggest() {
    const token = ++request;
    const current = input.value;
    if (!normalize(current)) return closePanel();
    try {
      const found = await matches(current);
      if (token !== request || current !== input.value || document.activeElement !== input) return;
      const fragment = document.createDocumentFragment();
      for (const row of found.slice(0,8)) fragment.append(resultLink(row));
      const more = document.createElement('a');
      more.href = searchURL(current);
      more.textContent = found.length ? 'See all results (' + found.length.toLocaleString() + ')' : 'No matches · Open search page';
      fragment.append(more);
      panel.replaceChildren(fragment);
      Array.from(panel.children).forEach((link,i) => {
        link.id = 'suggestion-' + i;
        link.setAttribute('role','option');
        link.setAttribute('aria-selected','false');
      });
    } catch (error) {
      if (token !== request) return;
      panel.textContent = error.message;
    }
    active = -1;
    input.removeAttribute('aria-activedescendant');
    panel.hidden = false;
    input.setAttribute('aria-expanded','true');
  }

  input.setAttribute('role','combobox');
  input.setAttribute('aria-controls','results');
  input.setAttribute('aria-autocomplete','list');
  input.setAttribute('aria-expanded','false');
  panel.setAttribute('role','listbox');
  panel.setAttribute('aria-label','Search suggestions');
  input.addEventListener('input', suggest);
  input.addEventListener('focus', suggest);
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter' && normalize(input.value)) {
      event.preventDefault();
      const selected = panel.children[active];
      location.href = !panel.hidden && selected ? selected.href : searchURL(input.value);
    }
    if (!panel.hidden && panel.children.length && ['ArrowDown','ArrowUp'].includes(event.key)) {
      event.preventDefault();
      panel.children[active]?.setAttribute('aria-selected','false');
      const size = panel.children.length;
      active = active < 0 ? (event.key === 'ArrowDown' ? 0 : size-1) :
        (active + (event.key === 'ArrowDown' ? 1 : -1) + size) % size;
      const selected = panel.children[active];
      selected.setAttribute('aria-selected','true');
      input.setAttribute('aria-activedescendant',selected.id);
      selected.scrollIntoView({block:'nearest'});
    }
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') { closePanel(); document.body.classList.remove('open'); }
    const editable = event.target.closest('input, textarea, select, [contenteditable]');
    if ((event.key === '/' && !editable && !event.ctrlKey && !event.metaKey) ||
        (event.key.toLowerCase() === 'k' && (event.ctrlKey || event.metaKey))) {
      event.preventDefault();
      input.focus();
      input.select();
    }
  });
  const bar = input.closest('.bar');
  document.addEventListener('focusin', event => { if (!bar.contains(event.target)) closePanel(); });
  document.addEventListener('click', event => {
    if (!bar.contains(event.target) || event.target.closest('#results a')) closePanel();
  });
  const menu = document.querySelector('#menu');
  if (menu) menu.onclick = () => document.body.classList.toggle('open');

  const finder = document.querySelector('#blessing-filter');
  if (finder) {
    const rows = Array.from(document.querySelectorAll('#blessing-table tbody tr'), row => ({
      row, text: normalize(row.cells[0].textContent + ' ' + row.cells[1].textContent + ' ' + row.cells[2].textContent)
    }));
    const filter = () => {
      const words = normalize(finder.value).split(' ');
      let visible = 0;
      for (const item of rows) {
        item.row.hidden = !words.every(word => item.text.includes(word));
        if (!item.row.hidden) visible++;
      }
      document.querySelector('#blessing-count').textContent = visible + ' of ' + rows.length + ' blessings';
      document.querySelector('#blessing-empty').hidden = visible !== 0;
    };
    finder.value = new URLSearchParams(location.search).get('q') || '';
    finder.addEventListener('input', filter);
    filter();
  }

  const form = document.querySelector('#full-search');
  if (form) {
    const query = form.elements.q;
    const count = document.querySelector('#match-count');
    const list = document.querySelector('#match-list');
    const more = document.querySelector('#more-matches');
    let hits = [];
    function nextPage() {
      const shown = list.children.length;
      for (const hit of hits.slice(shown, shown+50)) {
        const li = document.createElement('li');
        li.append(resultLink(hit));
        list.append(li);
      }
      more.hidden = list.children.length >= hits.length;
    }
    async function run() {
      list.replaceChildren();
      more.hidden = true;
      if (!normalize(query.value)) { count.textContent = 'Enter a name, effect, or code symbol.'; return; }
      const current = query.value;
      try {
        const result = await matches(current);
        if (query.value !== current) return;
        hits = result;
        count.textContent = hits.length.toLocaleString() + (hits.length === 1 ? ' result' : ' results');
        nextPage();
      } catch (error) { count.textContent = error.message; }
    }
    more.onclick = nextPage;
    query.value = new URLSearchParams(location.search).get('q') || '';
    form.onsubmit = event => {
      event.preventDefault();
      location.href = searchURL(query.value);
    };
    run();
  }
})();

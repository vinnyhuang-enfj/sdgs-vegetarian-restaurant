/* 蔬食餐廳情報站：綠．蔬食評鑑餐廳／全台蔬食餐廳 複合查詢（唯讀） */
(function () {
  "use strict";

  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
  const STAR = { 3: "三星", 2: "二星", 1: "一星" };
  const COLS = { guide: 9, taiwan: 7 };
  const state = { guide: { page: 1, options: null, loaded: false }, taiwan: { page: 1, options: null, loaded: false } };
  const form = (tab) => document.querySelector(`[data-form="${tab}"]`);

  function fillSelect(select, values, label = (v) => v) {
    const current = select.value;
    select.innerHTML = '<option value="">全部</option>' +
      values.map((v) => `<option value="${esc(v)}">${esc(label(v))}</option>`).join("");
    if (values.map(String).includes(current)) select.value = current;
  }

  function fillDistricts(tab) {
    const f = form(tab);
    const districts = state[tab].options?.districts || {};
    const city = f.elements.city.value;
    fillSelect(f.elements.district, city ? (districts[city] || []) : [...new Set(Object.values(districts).flat())].sort());
  }

  function renderOptions(tab, options) {
    const f = form(tab);
    state[tab].options = options;
    const counts = options.category_counts || {};
    fillSelect(f.elements.category, options.categories, (c) => (counts[c] ? `${c}（${counts[c]} 間）` : c));
    fillSelect(f.elements.city, options.cities);
    if (tab === "guide") {
      fillSelect(f.elements.star, options.stars, (s) => `${STAR[s] || s}餐廳`);
      fillSelect(f.elements.evaluation_year, options.years, (y) => `${y} 年`);
    }
    fillDistricts(tab);
  }

  const categoryCell = (value) => value
    ? `<button type="button" class="cat-btn" data-category="${esc(value)}" title="只看「${esc(value)}」">${esc(value)}</button>` : "—";

  function row(tab, r) {
    if (tab === "guide") {
      return `<tr>
        <td><span class="star s${r.star}">${"★".repeat(r.star)} ${STAR[r.star] || ""}</span></td>
        <td class="name">${/^https?:\/\//i.test(r.url || "") ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.name)}</a>` : esc(r.name)}</td>
        <td class="nowrap">${categoryCell(r.category)}</td>
        <td class="nowrap">${esc(r.city || "—")}</td>
        <td class="nowrap">${esc(r.district || "—")}</td>
        <td class="addr">${esc(r.address || "—")}</td>
        <td class="phone">${esc(r.phone || "—")}</td>
        <td class="desc">${esc(r.description || "—")}</td>
        <td class="center">${esc(r.evaluation_year)}</td></tr>`;
    }
    const name = r.website && /^https?:\/\//i.test(r.website)
      ? `<a href="${esc(r.website)}" target="_blank" rel="noopener">${esc(r.name)}</a>` : esc(r.name);
    return `<tr>
      <td class="name">${name}</td>
      <td>${categoryCell(r.category)}</td>
      <td class="nowrap">${esc(r.city || "—")}</td>
      <td class="nowrap">${esc(r.district || "—")}</td>
      <td class="addr">${esc(r.address || "—")}</td>
      <td class="phone">${esc(r.phone || "—").replace(/、/g, "<br>")}</td>
      <td class="desc">${esc(r.description || "—").replace(/｜/g, "<br>")}</td></tr>`;
  }

  async function search(tab, page = 1) {
    state[tab].page = page;
    const tbody = document.querySelector(`[data-rows="${tab}"]`);
    tbody.innerHTML = `<tr><td colspan="${COLS[tab]}" class="empty">載入中…</td></tr>`;
    const params = new URLSearchParams({ page, page_size: 50 });
    new FormData(form(tab)).forEach((value, key) => { if (String(value).trim()) params.set(key, String(value).trim()); });
    try {
      const response = await fetch(`/api/${tab}?${params}`, { cache: "no-store" });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `伺服器錯誤（HTTP ${response.status}）`);
      state[tab].loaded = true;
      renderOptions(tab, data.options);
      document.querySelector(`[data-count="${tab}"]`).textContent =
        data.total === data.all_total ? `${data.all_total}` : `${data.total}（全部 ${data.all_total}）`;
      if (!data.all_total) {
        tbody.innerHTML = `<tr><td colspan="${COLS[tab]}" class="empty">目前尚無資料，請稍後再查詢。</td></tr>`;
      } else if (!data.items.length) {
        tbody.innerHTML = `<tr><td colspan="${COLS[tab]}" class="empty">沒有符合查詢條件的餐廳</td></tr>`;
      } else {
        tbody.innerHTML = data.items.map((r) => row(tab, r)).join("");
      }
      const pages = Math.max(1, Math.ceil(data.total / data.page_size));
      document.querySelector(`[data-pager="${tab}"]`).innerHTML = `<span>第 ${data.page} / ${pages} 頁</span><span class="btns">
        <button type="button" data-page="${data.page - 1}" ${data.page <= 1 ? "disabled" : ""}>上一頁</button>
        <button type="button" data-page="${data.page + 1}" ${data.page >= pages ? "disabled" : ""}>下一頁</button></span>`;
    } catch (error) {
      tbody.innerHTML = `<tr><td colspan="${COLS[tab]}" class="error">${esc(error.message)}</td></tr>`;
    }
  }

  function selectTab(tab) {
    document.querySelectorAll("[role=tab]").forEach((button) => {
      const on = button.dataset.tab === tab;
      button.setAttribute("aria-selected", String(on));
      button.tabIndex = on ? 0 : -1;
      document.getElementById(button.getAttribute("aria-controls")).hidden = !on;
    });
    if (!state[tab].loaded) search(tab, 1);
  }

  document.querySelectorAll("[role=tab]").forEach((button) => {
    button.addEventListener("click", () => selectTab(button.dataset.tab));
    button.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      const next = button.dataset.tab === "guide" ? "taiwan" : "guide";
      selectTab(next);
      document.getElementById(`tab_${next}`).focus();
    });
  });

  ["guide", "taiwan"].forEach((tab) => {
    const f = form(tab);
    f.addEventListener("submit", (event) => { event.preventDefault(); search(tab, 1); });
    f.addEventListener("reset", () => setTimeout(() => { fillDistricts(tab); search(tab, 1); }));
    f.elements.city.addEventListener("change", () => fillDistricts(tab));
    const pane = f.closest(".pane");
    pane.addEventListener("click", (event) => {
      const pageBtn = event.target.closest("[data-page]");
      if (pageBtn && !pageBtn.disabled) search(tab, Number(pageBtn.dataset.page));
      const cat = event.target.closest("[data-category]");
      if (cat) { f.elements.category.value = cat.dataset.category; search(tab, 1); }
    });
  });

  // 在佛光永續學院平台內開啟時，顯示［返回智慧工具箱］
  if (window.parent !== window) {
    const back = document.getElementById("backBtn");
    back.hidden = false;
    back.addEventListener("click", () => window.parent.postMessage({ type: "sdgs-vegetarian-restaurant:back-toolbox" }, "*"));
  }

  selectTab("guide");
})();

/* JP Campus school finder: client-side filters over #finder-data. */
(function () {
    "use strict";
    const root = document.querySelector("[data-finder]");
    const dataEl = document.getElementById("finder-data");
    if (!root || !dataEl) return;

    const items = JSON.parse(dataEl.textContent);
    const kr = window.JPC_TOOL_LANG === "kr";
    const langQ = kr ? "?lang=kr" : "";
    const regionLabel = Object.fromEntries((window.JPC_REGIONS || []).map((r) => [r.key, r.label]));
    const form = root.querySelector("form");
    const listEl = root.querySelector("[data-list]");
    const countEl = root.querySelector("[data-count]");
    const moreBtn = root.querySelector("[data-more]");
    const budgetOut = root.querySelector("[data-budget-out]");
    const monthField = root.querySelector("[data-month-field]");
    const PAGE = 30;
    const NO_LIMIT = 150000;
    let shown = PAGE;

    const yen = (n) => "¥" + Math.round(n).toLocaleString("en-US");
    const T = kr ? {
        count: (n) => `${n}곳`,
        perMonth: "/월",
        firstYear: "첫해",
        dorm: "기숙사 안내",
        intake: "입학",
        uni: "대학",
        school: "어학교",
        any: "상한 없음",
        none: "조건에 맞는 학교가 없어요. 학비 상한이나 지역을 넓혀 보세요.",
    } : {
        count: (n) => `${n} match${n === 1 ? "" : "es"}`,
        perMonth: "/mo",
        firstYear: "First year",
        dorm: "Dorm info",
        intake: "Intake",
        uni: "University",
        school: "Language school",
        any: "no limit",
        none: "No schools match. Try a higher budget or another region.",
    };

    const params = new URLSearchParams(location.search);
    ["type", "month", "region", "budget", "sort"].forEach((k) => {
        const v = params.get(k);
        if (!v) return;
        const el = form.elements[k];
        if (el instanceof RadioNodeList) {
            const opt = Array.from(el).find((r) => r.value === v);
            if (opt) opt.checked = true;
        } else if (el) {
            el.value = v;
        }
    });
    if (params.get("dorm") === "1") form.elements.dorm.checked = true;

    function state() {
        return {
            type: form.elements.type.value,
            month: Number(form.elements.month.value) || 0,
            region: form.elements.region.value,
            budget: Number(form.elements.budget.value),
            dorm: form.elements.dorm.checked,
            sort: form.elements.sort.value,
        };
    }

    function filtered(s) {
        const maxBudget = s.budget >= NO_LIMIT ? Infinity : s.budget;
        const out = items.filter((i) => {
            if (s.type !== "all" && i.type !== s.type) return false;
            if (s.month && i.type === "school" && !i.months.includes(s.month)) return false;
            if (s.region && i.region !== s.region) return false;
            if (i.monthly_tuition > maxBudget) return false;
            if (s.dorm && !i.dorm) return false;
            return true;
        });
        out.sort(s.sort === "name"
            ? (a, b) => a.name.localeCompare(b.name)
            : (a, b) => a.monthly_tuition - b.monthly_tuition);
        return out;
    }

    function card(i) {
        const li = document.createElement("li");
        li.className = "finder-item";
        const a = document.createElement("a");
        a.href = i.link + langQ;
        a.setAttribute("data-track", "finder_result");
        a.setAttribute("data-track-label", i.id);
        const name = document.createElement("strong");
        name.textContent = i.name;
        a.appendChild(name);
        if (i.name_ja && i.name_ja !== i.name) {
            const ja = document.createElement("span");
            ja.className = "finder-ja";
            ja.textContent = i.name_ja;
            a.appendChild(ja);
        }
        const meta = document.createElement("span");
        meta.className = "finder-meta";
        const bits = [i.type === "university" ? T.uni : T.school, regionLabel[i.region] || "—"];
        if (i.type === "school" && i.months.length) bits.push(`${T.intake} ${i.months.join("·")}${kr ? "월" : ""}`);
        if (i.dorm) bits.push(T.dorm);
        meta.textContent = bits.join(" · ");
        a.appendChild(meta);
        const fee = document.createElement("span");
        fee.className = "finder-fee";
        const b = document.createElement("b");
        b.textContent = yen(i.monthly_tuition) + T.perMonth;
        const small = document.createElement("small");
        small.textContent = `${T.firstYear} ${yen(i.first_year)}`;
        fee.appendChild(b);
        fee.appendChild(small);
        li.appendChild(a);
        li.appendChild(fee);
        return li;
    }

    let tracked = false;
    function render(fromUser) {
        const s = state();
        budgetOut.textContent = s.budget >= NO_LIMIT ? `(${T.any})` : `(${yen(s.budget)})`;
        monthField.hidden = s.type === "university";
        const res = filtered(s);
        countEl.textContent = T.count(res.length);
        listEl.innerHTML = "";
        if (!res.length) {
            const p = document.createElement("li");
            p.className = "finder-empty";
            p.textContent = T.none;
            listEl.appendChild(p);
        }
        res.slice(0, shown).forEach((i) => listEl.appendChild(card(i)));
        moreBtn.hidden = res.length <= shown;

        if (fromUser) {
            const q = new URLSearchParams();
            if (kr) q.set("lang", "kr");
            if (s.type !== "school") q.set("type", s.type);
            if (s.month) q.set("month", s.month);
            if (s.region) q.set("region", s.region);
            if (s.budget < NO_LIMIT) q.set("budget", s.budget);
            if (s.dorm) q.set("dorm", "1");
            if (s.sort !== "cheap") q.set("sort", s.sort);
            history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : ""));
            if (!tracked && typeof window.gtag === "function") {
                tracked = true;
                window.gtag("event", "school_finder_filter", {
                    event_category: "tool", event_label: s.region || "all", school_type: s.type,
                });
            }
        }
    }

    form.addEventListener("input", () => { shown = PAGE; render(true); });
    form.addEventListener("change", () => { shown = PAGE; render(true); });
    moreBtn.addEventListener("click", () => { shown += PAGE; render(false); });
    render(false);
})();

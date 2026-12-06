/* JP Campus living-cost calculator. Data: #calc-data (JASSO 2023 + school fees). */
(function () {
    "use strict";
    const root = document.querySelector("[data-calc]");
    const dataEl = document.getElementById("calc-data");
    if (!root || !dataEl) return;

    const data = JSON.parse(dataEl.textContent);
    const kr = window.JPC_TOOL_LANG === "kr";
    const langQ = kr ? "?lang=kr" : "";
    const STORE_KEY = "jpc_living_cost_v1";
    const T = kr ? {
        avg: (r, y) => `${r} 평균 월세 ${y} (JASSO)`,
        tuition: (y) => `월 학비 약 ${y}`,
        admission: (y) => ` · 입학금 ${y} 별도`,
        noSchool: "목록에 없으면 비워 두세요.",
        rent: "월세", food: "식비",
        tipFood: "식비가 큰 편이에요. 마트 요일 할인과 業務スーパー로 줄여 보세요.",
        tipRent: "월세가 지역 평균보다 높아요. 쉐어하우스·기숙사 비교를 확인해 보세요.",
        tipCommute: "통학비는 학생 정기권으로 크게 줄일 수 있어요.",
        tipOther: "휴대폰 요금은 저가 SIM으로 바꾸면 월 몇천 엔이 줄어요.",
        more: "절약 가이드 전체 보기",
    } : {
        avg: (r, y) => `${r} average rent: ${y} (JASSO)`,
        tuition: (y) => `About ${y} per month in tuition`,
        admission: (y) => ` · entrance fee ${y} on top`,
        noSchool: "Leave empty if your school isn't listed.",
        rent: "Rent", food: "Food",
        tipFood: "Food is a big line. Supermarket sale days and Gyomu Super cut it fast.",
        tipRent: "Your rent is above the regional average. Compare share houses and dorms.",
        tipCommute: "A student commuter pass can cut your commute cost a lot.",
        tipOther: "A budget SIM usually saves a few thousand yen a month on your phone.",
        more: "See all money-saving guides",
    };
    const TIP_LINKS = {
        food: `/guide/gyomu-super-bulk-buy${langQ}`,
        rent: `/guide/housing${langQ}`,
        commute: `/guide/train-pass${langQ}`,
        other: `/guide/sim-card-guide${langQ}`,
    };

    const yen = (n) => "¥" + Math.round(n).toLocaleString("en-US");
    const $ = (sel) => root.querySelector(sel);
    const regionSel = $("[data-region]");
    const rentIn = $("[data-rent]");
    const foodBox = $("[data-food]");
    const schoolIn = $("[data-school]");
    const fixedBox = $("[data-fixed]");

    let saved = {};
    try { saved = JSON.parse(localStorage.getItem(STORE_KEY) || "{}") || {}; } catch (e) { saved = {}; }

    const params = new URLSearchParams(location.search);
    const regionByKey = Object.fromEntries(data.regions.map((r) => [r.key, r]));
    let rentTouched = Boolean(saved.rentTouched);

    data.regions.forEach((r) => {
        const opt = document.createElement("option");
        opt.value = r.key;
        opt.textContent = r.label;
        regionSel.appendChild(opt);
    });
    regionSel.value = regionByKey[params.get("region")] ? params.get("region") : (regionByKey[saved.region] ? saved.region : "tokyo");
    rentIn.value = rentTouched && saved.rent ? saved.rent : regionByKey[regionSel.value].rent;

    data.food_styles.forEach((f) => {
        const label = document.createElement("label");
        label.className = "calc-choice";
        label.innerHTML = `<input type="radio" name="food" value="${f.key}"><span></span>`;
        label.querySelector("span").textContent = f.label;
        foodBox.appendChild(label);
    });
    const foodKey = data.food_styles.some((f) => f.key === saved.food) ? saved.food : "mixed";
    foodBox.querySelector(`input[value="${foodKey}"]`).checked = true;

    const list = $("[data-school-list]");
    const schoolByName = {};
    data.schools.forEach((s) => {
        schoolByName[s.name] = s;
        const opt = document.createElement("option");
        opt.value = s.name;
        list.appendChild(opt);
    });
    if (saved.school && schoolByName[saved.school]) schoolIn.value = saved.school;

    data.fixed.forEach((f) => {
        const label = document.createElement("label");
        label.className = "calc-field calc-field--inline";
        label.innerHTML = `<span></span><input type="number" min="0" step="500" inputmode="numeric">`;
        label.querySelector("span").textContent = f.label;
        const input = label.querySelector("input");
        input.dataset.key = f.key;
        input.value = saved.fixed && saved.fixed[f.key] != null ? saved.fixed[f.key] : f.yen;
        fixedBox.appendChild(label);
    });

    function num(v) {
        const n = Number(v);
        return Number.isFinite(n) && n > 0 ? n : 0;
    }

    function compute() {
        const region = regionByKey[regionSel.value];
        const food = data.food_styles.find((f) => f.key === (foodBox.querySelector("input:checked") || {}).value) || data.food_styles[1];
        const rows = [
            { key: "rent", label: T.rent, yen: num(rentIn.value) },
            { key: "food", label: T.food, yen: region.food * food.factor },
        ];
        fixedBox.querySelectorAll("input").forEach((input) => {
            const f = data.fixed.find((x) => x.key === input.dataset.key);
            rows.push({ key: f.key, label: f.label, yen: num(input.value) });
        });
        const living = rows.reduce((sum, r) => sum + r.yen, 0);
        const school = schoolByName[schoolIn.value.trim()] || null;
        return { region, food, rows, living, school };
    }

    function render() {
        const r = compute();
        $("[data-rent-hint]").textContent = T.avg(r.region.label, yen(r.region.rent));
        $("[data-living]").textContent = yen(r.living);

        const tuition = r.school ? r.school.monthly_tuition : 0;
        $("[data-tuition-row]").hidden = !r.school;
        $("[data-school-hint]").textContent = r.school
            ? T.tuition(yen(tuition)) + (r.school.admission_fee ? T.admission(yen(r.school.admission_fee)) : "")
            : T.noSchool;
        $("[data-tuition]").textContent = yen(tuition);
        $("[data-grand]").textContent = yen(r.living + tuition);
        $("[data-year]").textContent = yen((r.living + tuition) * 12 + (r.school ? r.school.admission_fee : 0));

        const table = $("[data-breakdown]");
        table.innerHTML = "";
        r.rows.forEach((row) => {
            const tr = document.createElement("tr");
            const share = r.living ? Math.round((row.yen / r.living) * 100) : 0;
            tr.innerHTML = "<th></th><td></td><td class=\"calc-share\"></td>";
            tr.children[0].textContent = row.label;
            tr.children[1].textContent = yen(row.yen);
            tr.children[2].textContent = share + "%";
            table.appendChild(tr);
        });

        const tips = [];
        if (r.food.key === "out" || r.rows[1].yen > r.region.food) tips.push(["food", T.tipFood]);
        if (num(rentIn.value) > r.region.rent * 1.2) tips.push(["rent", T.tipRent]);
        const commute = r.rows.find((x) => x.key === "commute");
        if (commute && commute.yen >= 8000) tips.push(["commute", T.tipCommute]);
        tips.push(["other", T.tipOther]);
        const box = $("[data-tips]");
        box.innerHTML = "";
        tips.slice(0, 2).forEach(([key, text]) => {
            const a = document.createElement("a");
            a.href = TIP_LINKS[key];
            a.className = "calc-tip";
            a.textContent = text;
            a.setAttribute("data-track", "living_cost_tip");
            a.setAttribute("data-track-label", key);
            box.appendChild(a);
        });
        const more = document.createElement("a");
        more.href = `/savings${langQ}`;
        more.className = "calc-tip calc-tip--more";
        more.textContent = T.more + " →";
        more.setAttribute("data-track", "living_cost_tip");
        more.setAttribute("data-track-label", "savings_hub");
        box.appendChild(more);

        const fixed = {};
        fixedBox.querySelectorAll("input").forEach((i) => { fixed[i.dataset.key] = i.value; });
        try {
            localStorage.setItem(STORE_KEY, JSON.stringify({
                region: regionSel.value, rent: rentIn.value, rentTouched,
                food: r.food.key, school: r.school ? r.school.name : "", fixed,
            }));
        } catch (e) { /* storage unavailable */ }
    }

    let tracked = false;
    function track(field) {
        if (tracked || typeof window.gtag !== "function") return;
        tracked = true;
        window.gtag("event", "living_cost_calc", {
            event_category: "tool",
            event_label: regionSel.value,
            field: field,
            language: kr ? "kr" : "en",
        });
    }

    regionSel.addEventListener("change", () => {
        if (!rentTouched) rentIn.value = regionByKey[regionSel.value].rent;
        render(); track("region");
    });
    rentIn.addEventListener("input", () => { rentTouched = true; render(); track("rent"); });
    foodBox.addEventListener("change", () => { render(); track("food"); });
    schoolIn.addEventListener("change", () => {
        render(); track("school");
        if (schoolByName[schoolIn.value.trim()] && typeof window.gtag === "function") {
            window.gtag("event", "living_cost_school", { event_category: "tool", event_label: schoolByName[schoolIn.value.trim()].id });
        }
    });
    schoolIn.addEventListener("input", render);
    fixedBox.addEventListener("input", () => { render(); track("fixed"); });

    render();
})();

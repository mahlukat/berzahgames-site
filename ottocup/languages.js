(() => {
  const languages = {
    en: ["gb", "English"], tr: ["tr", "Türkçe"], fr: ["fr", "Français"],
    de: ["de", "Deutsch"], "es-ES": ["es", "Español"], nl: ["nl", "Nederlands"],
    ja: ["jp", "日本語"], ko: ["kr", "한국어"], nb: ["no", "Norsk"],
    pl: ["pl", "Polski"], "pt-BR": ["br", "Português (Brasil)"], ru: ["ru", "Русский"],
    "zh-Hans": ["cn", "简体中文"], "zh-Hant": ["tw", "繁體中文"], th: ["th", "ไทย"]
  };
  const selector = [
    ".bolum h2", ".bolum p", ".bolum-baslik", ".kisaca .kutu > b",
    ".kisaca .kutu > span", ".fragman span", ".fragman a", "th", "td:not(:has(a, img))",
    ".kart label", ".kart .adi", ".kart .acik", ".kart .ulke",
    ".kart .kilic .kucuk", ".kart .kale .kucuk", ".stat-label",
    ".weather-name", ".weather-intensity", "svg.besgen text[font-size='11']"
  ].join(",");
  const clean = text => text.replace(/\s+/g, " ").trim();
  const releaseDate = "23 December 2026";
  const supportedLanguages = document.querySelector("[data-supported-languages]");
  const nav = document.querySelector(".languages");
  const status = document.querySelector(".language-status");
  const logo = document.querySelector("[data-ottocup-logo]");
  const originalLogo = [logo.getAttribute("src"), logo.alt];
  const chineseLogo = ["assets/ottocup-logo-zh.webp", "奥托杯：手绘街头足球"];
  const localizedLogos = new Map([
    ["ja", ["assets/ottocup-logo-ja.webp", "オットカップ：手描きストリートサッカー"]],
    ["ko", ["assets/ottocup-logo-ko.webp", "오토컵: 손그림 스트리트 축구"]],
    ["zh-Hans", chineseLogo],
    ["zh-Hant", ["assets/ottocup-logo-zh-hant.webp", "奧托盃：手繪街頭足球"]],
    ["th", ["assets/ottocup-logo-th.webp", "ออตโตคัพ: ฟุตบอลข้างถนนภาพวาดมือ"]],
    ["ru", ["assets/ottocup-logo-ru.webp", "Оттокуп: рисованный уличный футбол"]]
  ]);
  const title = document.title;
  const messages = [...document.querySelectorAll(selector)]
    .map(node => ({ node, key: clean(node.textContent), children: [...node.childNodes] }))
    .filter(({ key }) => key);
  const buttons = new Map();
  const catalogs = new Map([["en", {}]]);
  let active = "en";
  let request = 0;

  async function select(code, remember = true) {
    const next = ++request;
    status.textContent = "";
    nav.setAttribute("aria-busy", "true");
    try {
      if (!catalogs.has(code)) {
        const response = await fetch(new URL(`locales/${code}.json`, document.baseURI));
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        catalogs.set(code, await response.json());
      }
      if (next !== request) return;
      const catalog = catalogs.get(code);
      for (const { node, key, children } of messages) {
        if (code !== "en" && node === supportedLanguages && code !== "tr") {
          const names = new Intl.DisplayNames([code], { type: "language", languageDisplay: "standard" });
          const sortedNames = Object.keys(languages).map(language => names.of(language));
          node.textContent = new Intl.ListFormat(code).format(sortedNames.sort(new Intl.Collator(code).compare));
        } else if (code !== "en" && key === releaseDate) {
          node.textContent = new Intl.DateTimeFormat(code, { dateStyle: "long", timeZone: "UTC" })
            .format(new Date(Date.UTC(2026, 11, 23)));
        } else if (Object.hasOwn(catalog, key)) node.textContent = catalog[key];
        else node.replaceChildren(...children);
      }
      document.title = catalog[title] || title;
      document.documentElement.lang = code;
      const [logoSrc, logoAlt] = localizedLogos.get(code) || originalLogo;
      if (logo.getAttribute("src") !== logoSrc) logo.src = logoSrc;
      logo.alt = logoAlt;
      buttons.get(active).setAttribute("aria-pressed", "false");
      buttons.get(code).setAttribute("aria-pressed", "true");
      active = code;
      if (remember) {
        try { localStorage.setItem("ottocup-press-language", code); } catch {}
      }
    } catch {
      if (next === request) status.textContent = "Could not load the selected language.";
    } finally {
      if (next === request) nav.removeAttribute("aria-busy");
    }
  }

  for (const [code, [country, name]] of Object.entries(languages)) {
    const button = document.createElement("button");
    button.type = "button";
    button.lang = code;
    button.setAttribute("aria-pressed", String(code === active));
    const svgNamespace = "http://www.w3.org/2000/svg";
    const image = document.createElementNS(svgNamespace, "svg");
    image.setAttribute("viewBox", "0 0 18 12");
    image.setAttribute("aria-hidden", "true");
    const flag = document.createElementNS(svgNamespace, "use");
    flag.setAttribute("href", `flags.svg#flag-${country}`);
    flag.setAttribute("width", "18");
    flag.setAttribute("height", "12");
    image.append(flag);
    button.append(image, name);
    button.addEventListener("click", () => select(code));
    buttons.set(code, button);
    nav.append(button);
  }
  nav.hidden = false;
  try {
    const saved = localStorage.getItem("ottocup-press-language");
    if (saved && saved !== "en" && buttons.has(saved)) select(saved, false);
  } catch {}
})();

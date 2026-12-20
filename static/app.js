(() => {
  "use strict";

  const I18N = window.JUMIA_I18N || {};

  function getSavedLang() {
    try {
      const saved = localStorage.getItem("jumia_promo_lang");
      if (saved === "ar" || saved === "fr") return saved;
    } catch {
      // ignore storage restrictions
    }
    return "fr";
  }

  const state = {
    lang: getSavedLang(),
    user: null,
    cities: [
      { id: "Casablanca", fr: "Casablanca", ar: "الدار البيضاء" },
      { id: "Rabat", fr: "Rabat", ar: "الرباط" },
      { id: "Marrakech", fr: "Marrakech", ar: "مراكش" },
      { id: "Tanger", fr: "Tanger", ar: "طنجة" },
      { id: "Fès", fr: "Fès", ar: "فاس" },
      { id: "Agadir", fr: "Agadir", ar: "أكادير" },
      { id: "Meknès", fr: "Meknès", ar: "مكناس" },
      { id: "Oujda", fr: "Oujda", ar: "وجدة" },
      { id: "Kénitra", fr: "Kénitra", ar: "القنيطرة" },
      { id: "Tétouan", fr: "Tétouan", ar: "تطوان" },
    ],
    authTab: "register",
    loginMode: "password",
    pendingOtp: null,
    products: [],
    categories: [],
    stats: null,
    lastSync: null,
    activeProduct: null,
    filters: {
      search: "",
      category: "all",
      min_discount: 0,
      min_price: "",
      max_price: "",
      flash_only: false,
      express_only: false,
      favorites_only: false,
      sort: "discount_desc",
    },
  };

  const $ = (id) => document.getElementById(id);

  function t(key) {
    const dict = I18N[state.lang] || I18N.fr || {};
    return dict[key] ?? (I18N.fr && I18N.fr[key]) ?? key;
  }

  function tCategory(catKey) {
    const dict = (I18N[state.lang] && I18N[state.lang].categories) || {};
    return dict[catKey] || catKey;
  }

  function formatMad(value) {
    const num = Number(value || 0);
    const locale = state.lang === "ar" ? "ar-MA" : "fr-MA";
    return `${num.toLocaleString(locale, { maximumFractionDigits: 0 })} ${t("currency")}`;
  }

  function initials(name) {
    const parts = (name || "MA").trim().split(/\s+/);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, type = "success") {
    const container = $("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(8px)";
      el.style.transition = "all 0.2s ease";
      setTimeout(() => el.remove(), 220);
    }, 3400);
  }

  async function api(url, options = {}) {
    const opts = {
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-Lang": state.lang,
        ...(options.headers || {}),
      },
      ...options,
    };
    const res = await fetch(url, opts);
    let data = {};
    try {
      data = await res.json();
    } catch {
      data = { ok: false, error: t("err_generic") };
    }
    return { status: res.status, data };
  }

  // --- i18n Application ---
  function applyLanguage(lang) {
    state.lang = lang === "ar" ? "ar" : "fr";
    try {
      localStorage.setItem("jumia_promo_lang", state.lang);
    } catch {
      // ignore
    }

    document.documentElement.lang = state.lang;
    document.documentElement.dir = state.lang === "ar" ? "rtl" : "ltr";
    document.title = t("page_title");

    document.querySelectorAll("[data-set-lang]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.setLang === state.lang);
    });

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.setAttribute("placeholder", t(el.dataset.i18nPlaceholder));
    });

    // Update category options in submit modal
    const dealCat = $("deal-category");
    if (dealCat) {
      Array.from(dealCat.options).forEach((opt) => {
        opt.textContent = tCategory(opt.value);
      });
    }

    // Update show/hide password labels
    document.querySelectorAll(".toggle-pwd-btn").forEach((btn) => {
      const input = $(btn.dataset.target);
      btn.textContent = input && input.type === "text" ? t("hide_pwd") : t("show_pwd");
    });

    // Update dynamic headings & cities
    populateCities(state.cities);
    updateAuthHeaderText();
    updateLoginModeText();

    if (state.user) {
      renderUserHeader();
      renderStats();
      renderCategories();
      renderProducts();
      if (state.activeProduct && !$("product-modal").classList.contains("hidden")) {
        openProductModal(state.activeProduct);
      }
    }
  }

  function setAlert(elId, message, type = "error") {
    const el = $(elId);
    if (!message) {
      el.classList.add("hidden");
      el.textContent = "";
      return;
    }
    el.className = `alert ${type}`;
    el.textContent = message;
  }

  function populateCities(cities) {
    if (Array.isArray(cities) && cities.length) {
      state.cities = cities.map((c) =>
        typeof c === "string" ? { id: c, fr: c, ar: c } : c
      );
    }
    const prevReg = $("reg-city")?.value;
    const prevProf = $("profile-city")?.value;

    const optsHtml = state.cities
      .map((c) => {
        const label = state.lang === "ar" ? c.ar || c.fr : c.fr;
        return `<option value="${escapeHtml(c.id)}">${escapeHtml(label)}</option>`;
      })
      .join("");

    if ($("reg-city")) {
      $("reg-city").innerHTML = optsHtml;
      if (prevReg) $("reg-city").value = prevReg;
    }
    if ($("profile-city")) {
      $("profile-city").innerHTML = optsHtml;
      if (prevProf) $("profile-city").value = prevProf;
      else if (state.user?.city) $("profile-city").value = state.user.city;
    }
  }

  // --- Auth UI ---
  function updateAuthHeaderText() {
    if (state.pendingOtp) {
      $("auth-heading").textContent = t("auth_otp_heading");
      $("auth-subtitle").textContent = t("auth_otp_subtitle");
    } else if (state.authTab === "register") {
      $("auth-heading").textContent = t("auth_register_heading");
      $("auth-subtitle").textContent = t("auth_register_subtitle");
    } else {
      $("auth-heading").textContent = t("auth_login_heading");
      $("auth-subtitle").textContent = t("auth_login_subtitle");
    }
  }

  function updateLoginModeText() {
    const pwdGroup = $("login-password-group");
    const submitBtn = $("login-submit");
    if (!pwdGroup || !submitBtn) return;
    if (state.loginMode === "otp") {
      pwdGroup.classList.add("hidden");
      submitBtn.textContent = t("btn_login_otp");
    } else {
      pwdGroup.classList.remove("hidden");
      submitBtn.textContent = t("btn_login_pwd");
    }
  }

  function switchAuthTab(tab) {
    state.authTab = tab;
    state.pendingOtp = null;
    setAlert("auth-alert", "");

    document.querySelectorAll(".auth-tab").forEach((btn) => {
      const isActive = btn.dataset.tab === tab;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", String(isActive));
    });

    $("auth-tabs").classList.remove("hidden");
    $("otp-form").classList.add("hidden");

    if (tab === "register") {
      $("register-form").classList.remove("hidden");
      $("login-form").classList.add("hidden");
    } else {
      $("register-form").classList.add("hidden");
      $("login-form").classList.remove("hidden");
    }
    updateAuthHeaderText();
  }

  function switchLoginMode(mode) {
    state.loginMode = mode;
    setAlert("auth-alert", "");
    document.querySelectorAll(".mode-pill").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.mode === mode);
    });
    updateLoginModeText();
  }

  function showOtpStep(payload) {
    state.pendingOtp = {
      phone: payload.phone,
      phone_display: payload.phone_display,
      purpose: payload.purpose || "register",
    };

    $("auth-tabs").classList.add("hidden");
    $("register-form").classList.add("hidden");
    $("login-form").classList.add("hidden");
    $("otp-form").classList.remove("hidden");

    updateAuthHeaderText();
    $("otp-phone-display").textContent = payload.phone_display || payload.phone;
    $("otp-code").value = "";
    $("otp-code").focus();
  }

  async function loadTeaser() {
    const { data } = await api("/api/teaser");
    if (data.ok) {
      populateCities(data.cities);
      const s = data.stats || {};
      $("teaser-deals").textContent = s.total_deals ?? 0;
      $("teaser-discount").textContent = `-${s.max_discount ?? 0}%`;
      $("teaser-flash").textContent = s.flash_count ?? 0;
      $("teaser-categories").textContent = s.categories_count ?? 0;
    }
  }

  function showAuthView() {
    state.user = null;
    $("app-loading").classList.add("hidden");
    $("app-view").classList.add("hidden");
    $("auth-view").classList.remove("hidden");
    switchAuthTab(state.authTab);
    loadTeaser();
  }

  async function showAppView(user) {
    state.user = user;
    $("app-loading").classList.add("hidden");
    $("auth-view").classList.add("hidden");
    $("app-view").classList.remove("hidden");

    renderUserHeader();
    await loadProducts();
  }

  function renderUserHeader() {
    if (!state.user) return;
    const init = initials(state.user.full_name);
    $("nav-user-avatar").textContent = init;
    $("nav-user-name").textContent = state.user.full_name;
    $("nav-user-phone").textContent = state.user.phone_display;
    $("footer-phone").textContent = `${state.user.full_name} (${state.user.phone_display})`;
    const adminLink = $("nav-admin-link");
    if (adminLink) {
      adminLink.classList.toggle("hidden", !state.user.is_admin);
    }
  }

  // --- Auth Handlers ---
  async function handleRegister(e) {
    e.preventDefault();
    setAlert("auth-alert", "");
    const btn = $("reg-submit");
    btn.disabled = true;

    const payload = {
      full_name: $("reg-name").value.trim(),
      country_code: $("reg-country").value,
      phone: $("reg-phone").value.trim(),
      city: $("reg-city").value,
      password: $("reg-password").value,
    };

    const { data } = await api("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    btn.disabled = false;
    if (!data.ok) {
      setAlert("auth-alert", data.error || t("err_register"));
      return;
    }

    setAlert("auth-alert", data.message, "success");
    showOtpStep(data);
  }

  async function handleLogin(e) {
    e.preventDefault();
    setAlert("auth-alert", "");
    const btn = $("login-submit");
    btn.disabled = true;

    const payload = {
      country_code: $("login-country").value,
      phone: $("login-phone").value.trim(),
      mode: state.loginMode,
      password: $("login-password").value,
    };

    const { data } = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    btn.disabled = false;
    if (!data.ok) {
      setAlert("auth-alert", data.error || t("err_login"));
      return;
    }

    if (data.otp_required) {
      setAlert("auth-alert", data.message, "success");
      showOtpStep(data);
      return;
    }

    showToast(data.message);
    await showAppView(data.user);
  }

  async function handleVerifyOtp(e) {
    e.preventDefault();
    if (!state.pendingOtp) return;
    setAlert("auth-alert", "");
    const btn = $("otp-submit");
    btn.disabled = true;

    const { data } = await api("/api/auth/verify-otp", {
      method: "POST",
      body: JSON.stringify({
        phone: state.pendingOtp.phone,
        purpose: state.pendingOtp.purpose,
        code: $("otp-code").value.trim(),
      }),
    });

    btn.disabled = false;
    if (!data.ok) {
      setAlert("auth-alert", data.error || t("err_otp"));
      return;
    }

    state.pendingOtp = null;
    showToast(data.message);
    await showAppView(data.user);
  }

  async function handleResendOtp() {
    if (!state.pendingOtp) return;
    setAlert("auth-alert", "");
    const { data } = await api("/api/auth/resend-otp", {
      method: "POST",
      body: JSON.stringify({
        phone: state.pendingOtp.phone,
        purpose: state.pendingOtp.purpose,
      }),
    });
    if (!data.ok) {
      setAlert("auth-alert", data.error || t("err_resend"));
      return;
    }
    setAlert("auth-alert", data.message, "success");
  }

  async function handleLogout() {
    await api("/api/auth/logout", { method: "POST" });
    closeModal("profile-modal");
    showToast(t("toast_logout"));
    state.authTab = "login";
    showAuthView();
  }

  // --- Catalog & Products ---
  function prodTitle(p) {
    return state.lang === "ar" && p.title_ar ? p.title_ar : p.title;
  }

  function prodDesc(p) {
    return state.lang === "ar" && p.description_ar ? p.description_ar : p.description;
  }

  function prodHighlights(p) {
    if (state.lang === "ar" && Array.isArray(p.highlights_ar) && p.highlights_ar.length) {
      return p.highlights_ar;
    }
    return Array.isArray(p.highlights) ? p.highlights : [];
  }

  async function loadProducts() {
    const f = state.filters;
    const params = new URLSearchParams();
    if (f.search.trim()) params.set("search", f.search.trim());
    if (f.category && f.category !== "all") params.set("category", f.category);
    if (Number(f.min_discount) > 0) params.set("min_discount", String(f.min_discount));
    if (String(f.min_price).trim() !== "") params.set("min_price", String(f.min_price).trim());
    if (String(f.max_price).trim() !== "") params.set("max_price", String(f.max_price).trim());
    if (f.flash_only) params.set("flash_only", "1");
    if (f.express_only) params.set("express_only", "1");
    if (f.favorites_only) params.set("favorites_only", "1");
    params.set("sort", f.sort);

    const { status, data } = await api(`/api/products?${params.toString()}`);
    if (status === 401) {
      showAuthView();
      return;
    }
    if (!data.ok) {
      showToast(data.error || t("err_load_products"), "error");
      return;
    }

    state.products = data.products || [];
    state.categories = data.categories || [];
    state.stats = data.stats || {};
    state.lastSync = data.last_sync || null;

    renderStats();
    renderCategories();
    renderProducts();
    updateResetVisibility();
  }

  function renderStats() {
    const s = state.stats || {};
    $("stat-total-deals").textContent = s.total_deals ?? 0;
    $("stat-avg-discount").textContent = `-${s.avg_discount ?? 0}%`;
    $("stat-max-discount").textContent = `-${s.max_discount ?? 0}%`;
    $("stat-fav-savings").textContent = formatMad(s.favorites_savings ?? 0);
    $("saved-count-badge").textContent = s.favorites_count ?? 0;

    if (state.lastSync) {
      const modeLabel =
        state.lastSync.source === "jumia.ma-live"
          ? t("sync_live_label")
          : t("sync_curated_label");
      $("sync-status-pill").textContent = `${modeLabel} · ${state.lastSync.items_synced} ${t("items_unit")}`;
    } else {
      $("sync-status-pill").textContent = t("sync_ready");
    }
  }

  function renderCategories() {
    const bar = $("category-bar");
    const total = state.stats?.total_deals ?? 0;
    const allBtn = `
      <button type="button" class="cat-pill ${state.filters.category === "all" ? "active" : ""}" data-category="all">
        ${escapeHtml(t("cat_all"))} <span class="cat-count">${total}</span>
      </button>
    `;
    const catBtns = state.categories
      .map(
        (c) => `
        <button type="button" class="cat-pill ${state.filters.category === c.name ? "active" : ""}" data-category="${escapeHtml(c.name)}">
          ${escapeHtml(tCategory(c.name))} <span class="cat-count">${c.count}</span>
        </button>
      `
      )
      .join("");
    bar.innerHTML = allBtn + catBtns;

    bar.querySelectorAll(".cat-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.filters.category = btn.dataset.category;
        loadProducts();
      });
    });
  }

  function renderProducts() {
    const grid = $("products-grid");
    const empty = $("empty-state");
    const count = state.products.length;

    if (state.filters.favorites_only) {
      $("results-count").textContent = `${count} ${count === 1 ? t("count_saved_one") : t("count_saved_many")}`;
    } else {
      $("results-count").textContent = `${count} ${count === 1 ? t("count_promo_one") : t("count_promo_many")}`;
    }

    if (count === 0) {
      grid.innerHTML = "";
      empty.classList.remove("hidden");
      if (state.filters.favorites_only) {
        $("empty-title").textContent = t("empty_saved_title");
        $("empty-desc").textContent = t("empty_saved_desc");
        $("empty-reset-btn").textContent = t("empty_saved_btn");
      } else {
        $("empty-title").textContent = t("empty_filtered_title");
        $("empty-desc").textContent = t("empty_filtered_desc");
        $("empty-reset-btn").textContent = t("empty_filtered_btn");
      }
      return;
    }

    empty.classList.add("hidden");
    grid.innerHTML = state.products
      .map((p) => {
        const title = prodTitle(p);
        const stockHtml =
          p.stock_left != null && p.stock_total
            ? (() => {
                const pct = Math.max(8, Math.min(100, Math.round((p.stock_left / p.stock_total) * 100)));
                return `
                  <div class="stock-meter">
                    <div class="stock-label">
                      <span>${escapeHtml(t("stock_left_prefix"))} ${p.stock_left} ${escapeHtml(t("stock_left_suffix"))}</span>
                      <span>${pct}${escapeHtml(t("stock_pct_suffix"))}</span>
                    </div>
                    <div class="stock-bar"><div class="stock-fill" style="width:${pct}%"></div></div>
                  </div>
                `;
              })()
            : "";

        return `
          <article class="product-card" data-product-id="${p.id}">
            <div class="card-media" data-open-detail="${p.id}">
              <img
                src="${escapeHtml(p.image_url)}"
                alt="${escapeHtml(title)}"
                loading="lazy"
                onerror="this.onerror=null;this.src='${escapeHtml(p.fallback_image)}';"
              />
              <span class="discount-badge" dir="ltr">-${p.discount_percent}%</span>
              ${p.is_flash_sale ? `<span class="flash-pill">${escapeHtml(t("badge_flash"))}</span>` : ""}
              <button
                type="button"
                class="fav-btn ${p.is_favorite ? "active" : ""}"
                data-fav-id="${p.id}"
                aria-label="${escapeHtml(p.is_favorite ? t("modal_saved_fav") : t("modal_save_fav"))}"
              >
                ${p.is_favorite ? "♥" : "♡"}
              </button>
            </div>

            <div class="card-body">
              <div class="card-tags">
                <span class="brand-chip">${escapeHtml(p.brand)}</span>
                ${p.is_official_store ? `<span class="mini-tag official">${escapeHtml(t("badge_official"))}</span>` : ""}
                ${p.is_express ? `<span class="mini-tag express">${escapeHtml(t("badge_express"))}</span>` : ""}
                ${p.source === "community" ? `<span class="mini-tag community">${escapeHtml(t("badge_community"))}</span>` : ""}
              </div>

              <h3 class="card-title" data-open-detail="${p.id}">${escapeHtml(title)}</h3>

              <div class="card-rating">
                <span class="stars">★</span>
                <strong>${Number(p.rating).toFixed(1)}</strong>
                <span>(${p.reviews_count} ${escapeHtml(t("reviews_word"))})</span>
              </div>

              <div class="card-pricing">
                <div class="price-row">
                  <span class="promo-price">${formatMad(p.promo_price)}</span>
                  <span class="old-price">${formatMad(p.original_price)}</span>
                </div>
                <span class="savings-text">${escapeHtml(t("save_prefix"))} ${formatMad(p.savings)}</span>
              </div>

              ${stockHtml}

              <div class="card-actions">
                <button type="button" class="btn btn-outline btn-sm" data-open-detail="${p.id}">
                  ${escapeHtml(t("btn_details"))}
                </button>
                <a
                  href="${escapeHtml(p.product_url)}"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="btn btn-primary btn-sm"
                >
                  ${escapeHtml(t("btn_jumia_short"))}
                </a>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    grid.querySelectorAll("[data-fav-id]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        toggleFavorite(Number(btn.dataset.favId));
      });
    });

    grid.querySelectorAll("[data-open-detail]").forEach((el) => {
      el.addEventListener("click", () => {
        const prod = state.products.find((x) => x.id === Number(el.dataset.openDetail));
        if (prod) openProductModal(prod);
      });
    });
  }

  async function toggleFavorite(productId) {
    const { status, data } = await api("/api/favorites/toggle", {
      method: "POST",
      body: JSON.stringify({ product_id: productId }),
    });
    if (status === 401) {
      showAuthView();
      return;
    }
    if (!data.ok) {
      showToast(data.error || t("err_fav"), "error");
      return;
    }
    showToast(data.is_favorite ? t("toast_fav_added") : t("toast_fav_removed"));
    await loadProducts();
    if (state.activeProduct && state.activeProduct.id === productId) {
      const updated = state.products.find((p) => p.id === productId);
      if (updated) {
        state.activeProduct = updated;
        updateModalFavButton(updated.is_favorite);
      } else {
        updateModalFavButton(data.is_favorite);
      }
    }
  }

  function updateModalFavButton(isFav) {
    const btn = $("modal-prod-fav");
    btn.textContent = isFav ? t("modal_saved_fav") : t("modal_save_fav");
  }

  function openProductModal(p) {
    state.activeProduct = p;
    const title = prodTitle(p);
    const img = $("modal-prod-img");
    img.src = p.image_url;
    img.alt = title;
    img.onerror = () => {
      img.onerror = null;
      img.src = p.fallback_image;
    };

    const badges = [];
    badges.push(`<span class="mini-tag express">-${p.discount_percent}% ${escapeHtml(t("modal_off_suffix"))}</span>`);
    if (p.is_flash_sale) {
      badges.push(`<span class="mini-tag" style="background:#fdecec;color:#c62828;">${escapeHtml(t("badge_flash"))}</span>`);
    }
    if (p.is_official_store) {
      badges.push(`<span class="mini-tag official">${escapeHtml(t("badge_official"))}</span>`);
    }
    if (p.is_express) {
      badges.push(`<span class="mini-tag express">${escapeHtml(t("badge_express"))}</span>`);
    }
    $("modal-prod-badges").innerHTML = badges.join("");

    $("modal-prod-brand").textContent = p.brand;
    $("modal-prod-category").textContent = tCategory(p.category);
    $("modal-prod-title").textContent = title;
    $("modal-prod-rating").innerHTML = `<span class="stars">★★★★★</span> <strong>${Number(p.rating).toFixed(1)}</strong> · ${p.reviews_count} ${escapeHtml(t("modal_verified_ratings"))}`;
    $("modal-prod-price").textContent = formatMad(p.promo_price);
    $("modal-prod-old-price").textContent = formatMad(p.original_price);
    $("modal-prod-savings").textContent = `${t("modal_you_save")} ${formatMad(p.savings)} (-${p.discount_percent}%)`;
    $("modal-prod-desc").textContent = prodDesc(p);

    const highlights = prodHighlights(p);
    $("modal-prod-highlights").innerHTML = highlights.map((h) => `<li>${escapeHtml(h)}</li>`).join("");

    $("modal-prod-link").href = p.product_url;
    updateModalFavButton(p.is_favorite);

    openModal("product-modal");
  }

  // --- Sync Jumia.ma ---
  async function handleSyncJumia() {
    const btn = $("sync-jumia-btn");
    btn.disabled = true;
    btn.textContent = t("btn_syncing");

    const { status, data } = await api("/api/sync", { method: "POST" });
    btn.disabled = false;
    btn.textContent = t("btn_sync");

    if (status === 401) {
      showAuthView();
      return;
    }
    if (!data.ok) {
      showToast(data.error || t("err_sync"), "error");
      return;
    }
    showToast(data.message || t("toast_sync_done"));
    await loadProducts();
  }

  // --- Partager une offre ---
  async function handleSubmitDeal(e) {
    e.preventDefault();
    setAlert("submit-alert", "");
    const payload = {
      title: $("deal-title").value.trim(),
      brand: $("deal-brand").value.trim(),
      category: $("deal-category").value,
      promo_price: Number($("deal-promo-price").value),
      original_price: Number($("deal-orig-price").value),
      product_url: $("deal-url").value.trim(),
      description: $("deal-desc").value.trim(),
      is_flash_sale: $("deal-flash").checked,
    };

    const { status, data } = await api("/api/products", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (status === 401) {
      closeModal("submit-modal");
      showAuthView();
      return;
    }
    if (!data.ok) {
      setAlert("submit-alert", data.error || t("err_publish"));
      return;
    }
    $("submit-deal-form").reset();
    closeModal("submit-modal");
    showToast(data.message || t("toast_deal_published"));
    state.filters.sort = "newest";
    $("sort-select").value = "newest";
    await loadProducts();
  }

  // --- Profil ---
  function openProfileModal() {
    if (!state.user) return;
    setAlert("profile-alert", "");
    $("profile-avatar-lg").textContent = initials(state.user.full_name);
    $("profile-phone-display").textContent = state.user.phone_display;
    $("profile-name").value = state.user.full_name;
    $("profile-city").value = state.user.city;
    openModal("profile-modal");
  }

  async function handleUpdateProfile(e) {
    e.preventDefault();
    setAlert("profile-alert", "");
    const { data } = await api("/api/me", {
      method: "PATCH",
      body: JSON.stringify({
        full_name: $("profile-name").value.trim(),
        city: $("profile-city").value,
      }),
    });
    if (!data.ok) {
      setAlert("profile-alert", data.error || t("err_profile"));
      return;
    }
    state.user = { ...state.user, ...data.user };
    renderUserHeader();
    setAlert("profile-alert", t("toast_profile_saved"), "success");
    showToast(t("toast_profile_updated"));
  }

  // --- Filtres ---
  function updateResetVisibility() {
    const f = state.filters;
    const isFiltered =
      f.search.trim() !== "" ||
      f.category !== "all" ||
      Number(f.min_discount) > 0 ||
      String(f.min_price).trim() !== "" ||
      String(f.max_price).trim() !== "" ||
      f.flash_only ||
      f.express_only;
    $("reset-filters-btn").classList.toggle("hidden", !isFiltered);
  }

  function resetAllFilters() {
    state.filters = {
      search: "",
      category: "all",
      min_discount: 0,
      min_price: "",
      max_price: "",
      flash_only: false,
      express_only: false,
      favorites_only: false,
      sort: "discount_desc",
    };
    $("search-input").value = "";
    $("filter-discount").value = "0";
    $("filter-min-price").value = "";
    $("filter-max-price").value = "";
    $("sort-select").value = "discount_desc";
    $("filter-flash-btn").classList.remove("active");
    $("filter-express-btn").classList.remove("active");
    $("nav-all-btn").classList.add("active");
    $("nav-saved-btn").classList.remove("active");
    loadProducts();
  }

  function openModal(id) {
    $(id).classList.remove("hidden");
  }

  function closeModal(id) {
    $(id).classList.add("hidden");
  }

  function startCountdown() {
    const tick = () => {
      const now = new Date();
      const end = new Date(now);
      end.setHours(23, 59, 59, 999);
      const diff = Math.max(0, Math.floor((end - now) / 1000));
      const h = String(Math.floor(diff / 3600)).padStart(2, "0");
      const m = String(Math.floor((diff % 3600) / 60)).padStart(2, "0");
      const s = String(diff % 60).padStart(2, "0");
      const el = $("flash-countdown");
      if (el) el.textContent = `${h}:${m}:${s}`;
    };
    tick();
    setInterval(tick, 1000);
  }

  function bindEvents() {
    document.querySelectorAll("[data-set-lang]").forEach((btn) => {
      btn.addEventListener("click", () => applyLanguage(btn.dataset.setLang));
    });

    document.querySelectorAll(".auth-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchAuthTab(btn.dataset.tab));
    });

    document.querySelectorAll(".mode-pill").forEach((btn) => {
      btn.addEventListener("click", () => switchLoginMode(btn.dataset.mode));
    });

    document.querySelectorAll(".toggle-pwd-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = $(btn.dataset.target);
        const showing = input.type === "text";
        input.type = showing ? "password" : "text";
        btn.textContent = showing ? t("show_pwd") : t("hide_pwd");
      });
    });

    $("register-form").addEventListener("submit", handleRegister);
    $("login-form").addEventListener("submit", handleLogin);
    $("otp-form").addEventListener("submit", handleVerifyOtp);
    $("otp-resend-btn").addEventListener("click", handleResendOtp);
    $("otp-back-btn").addEventListener("click", () => switchAuthTab(state.authTab));

    let searchTimer = null;
    $("search-input").addEventListener("input", (e) => {
      state.filters.search = e.target.value;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(loadProducts, 200);
    });

    $("nav-all-btn").addEventListener("click", () => {
      state.filters.favorites_only = false;
      $("nav-all-btn").classList.add("active");
      $("nav-saved-btn").classList.remove("active");
      loadProducts();
    });

    $("nav-saved-btn").addEventListener("click", () => {
      state.filters.favorites_only = true;
      $("nav-saved-btn").classList.add("active");
      $("nav-all-btn").classList.remove("active");
      loadProducts();
    });

    $("brand-home-link").addEventListener("click", (e) => {
      e.preventDefault();
      resetAllFilters();
    });

    $("filter-flash-btn").addEventListener("click", (e) => {
      state.filters.flash_only = !state.filters.flash_only;
      e.currentTarget.classList.toggle("active", state.filters.flash_only);
      loadProducts();
    });

    $("filter-express-btn").addEventListener("click", (e) => {
      state.filters.express_only = !state.filters.express_only;
      e.currentTarget.classList.toggle("active", state.filters.express_only);
      loadProducts();
    });

    $("filter-discount").addEventListener("change", (e) => {
      state.filters.min_discount = Number(e.target.value);
      loadProducts();
    });

    let priceTimer = null;
    const onPriceChange = () => {
      state.filters.min_price = $("filter-min-price").value;
      state.filters.max_price = $("filter-max-price").value;
      clearTimeout(priceTimer);
      priceTimer = setTimeout(loadProducts, 260);
    };
    $("filter-min-price").addEventListener("input", onPriceChange);
    $("filter-max-price").addEventListener("input", onPriceChange);

    $("sort-select").addEventListener("change", (e) => {
      state.filters.sort = e.target.value;
      loadProducts();
    });

    $("reset-filters-btn").addEventListener("click", resetAllFilters);
    $("empty-reset-btn").addEventListener("click", resetAllFilters);
    $("sync-jumia-btn").addEventListener("click", handleSyncJumia);

    $("modal-prod-fav").addEventListener("click", () => {
      if (state.activeProduct) toggleFavorite(state.activeProduct.id);
    });

    $("open-submit-btn").addEventListener("click", () => {
      setAlert("submit-alert", "");
      openModal("submit-modal");
    });
    $("submit-deal-form").addEventListener("submit", handleSubmitDeal);

    $("open-profile-btn").addEventListener("click", openProfileModal);
    $("profile-form").addEventListener("submit", handleUpdateProfile);
    $("logout-btn").addEventListener("click", handleLogout);

    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });

    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) backdrop.classList.add("hidden");
      });
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".modal-backdrop").forEach((m) => m.classList.add("hidden"));
      }
    });
  }

  async function init() {
    bindEvents();
    startCountdown();
    applyLanguage(state.lang);

    const { status, data } = await api("/api/me");
    if (status === 200 && data.ok && data.user) {
      populateCities(data.cities);
      await showAppView(data.user);
    } else {
      showAuthView();
    }
  }

  init();
})();

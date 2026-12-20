(() => {
  "use strict";

  const ADMIN_I18N = {
    fr: {
      page_title: "decouvrir.net — Administration des utilisateurs",
      loading: "Chargement de l'espace administration…",
      admin_badge: "🛡️ Espace Administration",
      admin_short: "Admin",
      login_title: "Connexion Administrateur",
      login_sub: "Connectez-vous avec un compte administrateur pour consulter et gérer les utilisateurs inscrits.",
      label_phone: "Numéro de téléphone",
      label_password: "Mot de passe",
      placeholder_password: "Saisissez le mot de passe",
      show_pwd: "Afficher",
      hide_pwd: "Masquer",
      btn_admin_login: "Accéder au tableau de bord",
      back_site: "← Retour au site decouvrir.net",
      back_site_short: "← Retour au site",
      btn_logout: "Déconnexion",

      page_heading: "Gestion des utilisateurs",
      page_desc: "Consultez la liste complète des comptes créés par numéro de téléphone, leur statut de vérification et leur activité.",
      btn_export: "⬇ Exporter CSV",
      btn_refresh: "↻ Actualiser",

      kpi_total: "Utilisateurs inscrits",
      kpi_verified: "Comptes vérifiés",
      kpi_unverified: "En attente SMS",
      kpi_sessions: "Sessions actives",

      search_users_placeholder: "Rechercher par nom, numéro de téléphone ou ville…",
      status_all: "Tous",
      status_verified: "Vérifiés",
      status_unverified: "En attente",
      status_admin: "Admins",
      users_one: "utilisateur",
      users_many: "utilisateurs",

      col_user: "Utilisateur",
      col_phone: "Téléphone",
      col_password: "Mot de passe",
      col_city: "Ville",
      col_status: "Statut",
      col_favorites: "Favoris",
      col_created: "Inscrit le",
      col_last_login: "Dernière connexion",
      col_actions: "Actions",

      badge_verified: "✓ Vérifié",
      badge_pending: "⏳ En attente",
      badge_admin: "Admin",
      badge_you: "Vous",
      never: "Jamais",

      act_verify: "Vérifier",
      act_make_admin: "Promouvoir Admin",
      act_remove_admin: "Retirer Admin",
      act_delete: "Supprimer",
      confirm_delete: "Voulez-vous vraiment supprimer cet utilisateur ?",

      empty_users_title: "Aucun utilisateur trouvé",
      empty_users_desc: "Modifiez votre recherche ou vos filtres pour afficher d'autres comptes.",
      err_not_admin: "Ce compte ne dispose pas des droits administrateur.",
      err_generic: "Une erreur est survenue.",
      toast_exported: "Fichier CSV exporté !",
      toast_logout: "Déconnexion effectuée.",
    },
    ar: {
      page_title: "decouvrir.net — لوحة إدارة المستخدمين",
      loading: "جاري تحميل لوحة الإدارة…",
      admin_badge: "🛡️ لوحة الإدارة",
      admin_short: "مشرف",
      login_title: "دخول المشرف",
      login_sub: "سجّل الدخول بحساب مشرف لعرض وإدارة قائمة المستخدمين المسجلين برقم الهاتف.",
      label_phone: "رقم الهاتف",
      label_password: "كلمة المرور",
      placeholder_password: "أدخل كلمة المرور",
      show_pwd: "إظهار",
      hide_pwd: "إخفاء",
      btn_admin_login: "الدخول إلى لوحة الإدارة",
      back_site: "العودة إلى موقع decouvrir.net →",
      back_site_short: "العودة للموقع →",
      btn_logout: "تسجيل الخروج",

      page_heading: "إدارة المستخدمين",
      page_desc: "استعرض القائمة الكاملة للحسابات المسجلة برقم الهاتف، وحالة التوثيق، ونشاط كل مستخدم.",
      btn_export: "⬇ تصدير CSV",
      btn_refresh: "↻ تحديث",

      kpi_total: "إجمالي المستخدمين",
      kpi_verified: "الحسابات الموثقة",
      kpi_unverified: "في انتظار SMS",
      kpi_sessions: "الجلسات النشطة",

      search_users_placeholder: "ابحث بالاسم أو رقم الهاتف أو المدينة…",
      status_all: "الكل",
      status_verified: "موثقون",
      status_unverified: "قيد الانتظار",
      status_admin: "المشرفون",
      users_one: "مستخدم",
      users_many: "مستخدمين",

      col_user: "المستخدم",
      col_phone: "رقم الهاتف",
      col_password: "كلمة المرور",
      col_city: "المدينة",
      col_status: "الحالة",
      col_favorites: "المفضلة",
      col_created: "تاريخ التسجيل",
      col_last_login: "آخر دخول",
      col_actions: "إجراءات",

      badge_verified: "✓ موثق",
      badge_pending: "⏳ قيد الانتظار",
      badge_admin: "مشرف",
      badge_you: "أنت",
      never: "أبداً",

      act_verify: "توثيق",
      act_make_admin: "منح إشراف",
      act_remove_admin: "إزالة إشراف",
      act_delete: "حذف",
      confirm_delete: "هل أنت متأكد من حذف هذا المستخدم نهائياً؟",

      empty_users_title: "لم يتم العثور على مستخدمين",
      empty_users_desc: "جرّب تعديل كلمات البحث أو الفلاتر لعرض حسابات أخرى.",
      err_not_admin: "هذا الحساب لا يملك صلاحيات المشرف.",
      err_generic: "حدث خطأ غير متوقع.",
      toast_exported: "تم تصدير ملف CSV بنجاح!",
      toast_logout: "تم تسجيل الخروج بنجاح.",
    },
  };

  function getSavedLang() {
    try {
      const saved = localStorage.getItem("jumia_promo_lang");
      if (saved === "ar" || saved === "fr") return saved;
    } catch {
      // ignore
    }
    return "fr";
  }

  const state = {
    lang: getSavedLang(),
    admin: null,
    users: [],
    citiesMap: {},
    stats: null,
    search: "",
    status: "all",
  };

  const $ = (id) => document.getElementById(id);

  function t(key) {
    const dict = ADMIN_I18N[state.lang] || ADMIN_I18N.fr;
    return dict[key] ?? ADMIN_I18N.fr[key] ?? key;
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function initials(name) {
    const parts = (name || "MA").trim().split(/\s+/);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  function formatDate(iso) {
    if (!iso) return t("never");
    try {
      const d = new Date(iso);
      const locale = state.lang === "ar" ? "ar-MA" : "fr-MA";
      return d.toLocaleString(locale, {
        year: "numeric",
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return iso;
    }
  }

  function formatCity(cityId) {
    const entry = state.citiesMap[cityId];
    if (!entry) return cityId || "—";
    return state.lang === "ar" ? entry.ar || entry.fr : entry.fr;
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
    }, 3200);
  }

  function setAlert(message, type = "error") {
    const el = $("admin-auth-alert");
    if (!message) {
      el.classList.add("hidden");
      el.textContent = "";
      return;
    }
    el.className = `alert ${type}`;
    el.textContent = message;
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

    const pwd = $("admin-password");
    const toggleBtn = $("admin-toggle-pwd");
    if (pwd && toggleBtn) {
      toggleBtn.textContent = pwd.type === "text" ? t("hide_pwd") : t("show_pwd");
    }

    if (state.admin) {
      renderUsers();
    }
  }

  function showAuthView(errorMsg = "") {
    state.admin = null;
    $("admin-loading").classList.add("hidden");
    $("admin-app-view").classList.add("hidden");
    $("admin-auth-view").classList.remove("hidden");
    setAlert(errorMsg);
  }

  function showDashboard() {
    $("admin-loading").classList.add("hidden");
    $("admin-auth-view").classList.add("hidden");
    $("admin-app-view").classList.remove("hidden");
  }

  async function loadUsers() {
    const params = new URLSearchParams();
    if (state.search.trim()) params.set("search", state.search.trim());
    if (state.status !== "all") params.set("status", state.status);

    const { status, data } = await api(`/api/admin/users?${params.toString()}`);
    if (status === 401) {
      showAuthView();
      return;
    }
    if (status === 403) {
      showAuthView(data.error || t("err_not_admin"));
      return;
    }
    if (!data.ok) {
      showToast(data.error || t("err_generic"), "error");
      return;
    }

    state.admin = data.admin;
    state.users = data.users || [];
    state.stats = data.stats || {};
    state.citiesMap = {};
    (data.cities || []).forEach((c) => {
      state.citiesMap[c.id] = c;
    });

    showDashboard();
    renderStats();
    renderUsers();
  }

  function renderStats() {
    const s = state.stats || {};
    $("kpi-total").textContent = s.total_users ?? 0;
    $("kpi-verified").textContent = s.verified_users ?? 0;
    $("kpi-unverified").textContent = s.unverified_users ?? 0;
    $("kpi-sessions").textContent = s.active_sessions ?? 0;
  }

  function renderUsers() {
    const tbody = $("users-tbody");
    const empty = $("users-empty");
    const count = state.users.length;
    $("users-count-label").textContent = `${count} ${count === 1 ? t("users_one") : t("users_many")}`;

    if (count === 0) {
      tbody.innerHTML = "";
      empty.classList.remove("hidden");
      return;
    }

    empty.classList.add("hidden");
    tbody.innerHTML = state.users
      .map((u) => {
        const isSelf = state.admin && u.id === state.admin.id;
        const statusBadge = u.is_verified
          ? `<span class="status-pill verified">${escapeHtml(t("badge_verified"))}</span>`
          : `<span class="status-pill pending">${escapeHtml(t("badge_pending"))}</span>`;

        const roleBadges = [
          u.is_admin ? `<span class="mini-tag official">${escapeHtml(t("badge_admin"))}</span>` : "",
          isSelf ? `<span class="mini-tag express">${escapeHtml(t("badge_you"))}</span>` : "",
        ]
          .filter(Boolean)
          .join(" ");

        const verifyBtn = !u.is_verified
          ? `<button type="button" class="table-btn success" data-verify-id="${u.id}">${escapeHtml(t("act_verify"))}</button>`
          : "";

        const roleBtn = !isSelf
          ? `<button type="button" class="table-btn" data-role-id="${u.id}" data-next-admin="${u.is_admin ? "0" : "1"}">${escapeHtml(
              u.is_admin ? t("act_remove_admin") : t("act_make_admin")
            )}</button>`
          : "";

        const delBtn = !isSelf
          ? `<button type="button" class="table-btn danger" data-delete-id="${u.id}">${escapeHtml(t("act_delete"))}</button>`
          : "";

        return `
          <tr>
            <td class="mono-cell">#${u.id}</td>
            <td>
              <div class="table-user-cell">
                <span class="table-avatar">${escapeHtml(initials(u.full_name))}</span>
                <div>
                  <strong>${escapeHtml(u.full_name)}</strong>
                  <div class="table-badges-inline">${roleBadges}</div>
                </div>
              </div>
            </td>
            <td class="mono-cell" dir="ltr">${escapeHtml(u.phone_display)}</td>
            <td class="mono-cell" dir="ltr">${escapeHtml(u.password_plain || "—")}</td>
            <td>${escapeHtml(formatCity(u.city))}</td>
            <td>${statusBadge}</td>
            <td class="mono-cell">${u.favorites_count ?? 0}</td>
            <td class="date-cell">${escapeHtml(formatDate(u.created_at))}</td>
            <td class="date-cell">${escapeHtml(formatDate(u.last_login_at))}</td>
            <td>
              <div class="table-actions-row">
                ${verifyBtn}
                ${roleBtn}
                ${delBtn}
              </div>
            </td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll("[data-verify-id]").forEach((btn) => {
      btn.addEventListener("click", () => handleVerifyUser(Number(btn.dataset.verifyId)));
    });
    tbody.querySelectorAll("[data-role-id]").forEach((btn) => {
      btn.addEventListener("click", () =>
        handleToggleRole(Number(btn.dataset.roleId), btn.dataset.nextAdmin === "1")
      );
    });
    tbody.querySelectorAll("[data-delete-id]").forEach((btn) => {
      btn.addEventListener("click", () => handleDeleteUser(Number(btn.dataset.deleteId)));
    });
  }

  async function handleAdminLogin(e) {
    e.preventDefault();
    setAlert("");
    const btn = $("admin-login-btn");
    btn.disabled = true;

    const { data } = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        country_code: $("admin-country").value,
        phone: $("admin-phone").value.trim(),
        mode: "password",
        password: $("admin-password").value,
      }),
    });

    btn.disabled = false;
    if (!data.ok) {
      setAlert(data.error || t("err_generic"));
      return;
    }
    if (!data.user || !data.user.is_admin) {
      setAlert(t("err_not_admin"));
      return;
    }

    await loadUsers();
  }

  async function handleVerifyUser(userId) {
    const { data } = await api("/api/admin/users/verify", {
      method: "POST",
      body: JSON.stringify({ user_id: userId }),
    });
    if (!data.ok) {
      showToast(data.error || t("err_generic"), "error");
      return;
    }
    showToast(data.message);
    await loadUsers();
  }

  async function handleToggleRole(userId, isAdmin) {
    const { data } = await api("/api/admin/users/role", {
      method: "POST",
      body: JSON.stringify({ user_id: userId, is_admin: isAdmin }),
    });
    if (!data.ok) {
      showToast(data.error || t("err_generic"), "error");
      return;
    }
    showToast(data.message);
    await loadUsers();
  }

  async function handleDeleteUser(userId) {
    if (!window.confirm(t("confirm_delete"))) return;
    const { data } = await api(`/api/admin/users/${userId}`, { method: "DELETE" });
    if (!data.ok) {
      showToast(data.error || t("err_generic"), "error");
      return;
    }
    showToast(data.message);
    await loadUsers();
  }

  function handleExportCsv() {
    const header = ["ID", "Nom", "Telephone", "Mot_de_passe", "Ville", "Verifie", "Admin", "Favoris", "Cree_le", "Derniere_connexion"];
    const rows = state.users.map((u) => [
      u.id,
      u.full_name,
      u.phone,
      u.password_plain || "",
      u.city,
      u.is_verified ? "Oui" : "Non",
      u.is_admin ? "Oui" : "Non",
      u.favorites_count ?? 0,
      u.created_at || "",
      u.last_login_at || "",
    ]);
    const csv = [header, ...rows]
      .map((line) => line.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(","))
      .join("\n");
    const blob = new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "decouvrir-utilisateurs.csv";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(t("toast_exported"));
  }

  async function handleLogout() {
    await api("/api/auth/logout", { method: "POST" });
    showToast(t("toast_logout"));
    showAuthView();
  }

  function bindEvents() {
    document.querySelectorAll("[data-set-lang]").forEach((btn) => {
      btn.addEventListener("click", () => applyLanguage(btn.dataset.setLang));
    });

    $("admin-toggle-pwd").addEventListener("click", () => {
      const input = $("admin-password");
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      $("admin-toggle-pwd").textContent = showing ? t("show_pwd") : t("hide_pwd");
    });

    $("admin-login-form").addEventListener("submit", handleAdminLogin);
    $("admin-logout-btn").addEventListener("click", handleLogout);
    $("refresh-users-btn").addEventListener("click", loadUsers);
    $("export-csv-btn").addEventListener("click", handleExportCsv);

    let timer = null;
    $("admin-search").addEventListener("input", (e) => {
      state.search = e.target.value;
      clearTimeout(timer);
      timer = setTimeout(loadUsers, 200);
    });

    $("status-tabs").querySelectorAll("[data-status]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.status = btn.dataset.status;
        $("status-tabs").querySelectorAll("[data-status]").forEach((b) => {
          b.classList.toggle("active", b === btn);
        });
        loadUsers();
      });
    });
  }

  async function init() {
    bindEvents();
    applyLanguage(state.lang);
    await loadUsers();
  }

  init();
})();

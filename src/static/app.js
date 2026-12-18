(() => {
  "use strict";

  const STORAGE_TOKEN_KEY = "a101_jwt_token";
  const DEFAULT_DEMO_PASSWORD = "DemoPassword123!";

  const state = {
    token: localStorage.getItem(STORAGE_TOKEN_KEY) || "",
    user: null,
    jobs: [],
    technicians: [],
    notifications: [],
    emails: [],
    selectedJobId: null,
    lastRetryAction: null,
  };

  // DOM references
  const els = {
    loginSection: document.getElementById("login-section"),
    appSection: document.getElementById("app-section"),
    userBar: document.getElementById("user-bar"),
    userName: document.getElementById("user-name"),
    userRoleBadge: document.getElementById("user-role-badge"),
    btnRefresh: document.getElementById("btn-refresh"),
    btnLogout: document.getElementById("btn-logout"),

    banner: document.getElementById("banner"),
    bannerText: document.getElementById("banner-text"),
    btnRetry: document.getElementById("btn-retry"),
    btnDismissBanner: document.getElementById("btn-dismiss-banner"),

    loginForm: document.getElementById("login-form"),
    loginEmail: document.getElementById("login-email"),
    loginPassword: document.getElementById("login-password"),

    jobsHeading: document.getElementById("jobs-heading"),
    jobsSubtext: document.getElementById("jobs-subtext"),
    jobsCount: document.getElementById("jobs-count"),
    filterForm: document.getElementById("filter-form"),
    filterQ: document.getElementById("filter-q"),
    filterStatus: document.getElementById("filter-status"),
    filterPriority: document.getElementById("filter-priority"),
    jobsList: document.getElementById("jobs-list"),

    assignCard: document.getElementById("assign-card"),
    selectedJobEmpty: document.getElementById("selected-job-empty"),
    selectedJobPanel: document.getElementById("selected-job-panel"),
    detailRoom: document.getElementById("detail-room"),
    detailStatus: document.getElementById("detail-status"),
    detailPriority: document.getElementById("detail-priority"),
    detailTitle: document.getElementById("detail-title"),
    detailDescription: document.getElementById("detail-description"),
    detailId: document.getElementById("detail-id"),
    detailAssignee: document.getElementById("detail-assignee"),
    assignForm: document.getElementById("assign-form"),
    assignTechSelect: document.getElementById("assign-tech-select"),
    btnAssignSubmit: document.getElementById("btn-assign-submit"),

    createJobCard: document.getElementById("create-job-card"),
    createJobForm: document.getElementById("create-job-form"),
    newRoom: document.getElementById("new-room"),
    newPriority: document.getElementById("new-priority"),
    newTitle: document.getElementById("new-title"),
    newDescription: document.getElementById("new-description"),

    preferenceCard: document.getElementById("preference-card"),
    prefCurrentBadge: document.getElementById("pref-current-badge"),
    preferenceForm: document.getElementById("preference-form"),
    preferenceSelect: document.getElementById("preference-select"),
    btnSavePreference: document.getElementById("btn-save-preference"),

    inboxCount: document.getElementById("inbox-count"),
    inboxList: document.getElementById("inbox-list"),
    emailInboxCount: document.getElementById("email-inbox-count"),
    emailInboxList: document.getElementById("email-inbox-list"),
  };

  function showBanner(type, message, retryFn = null) {
    els.banner.className = `banner ${type}`;
    els.bannerText.textContent = message;
    state.lastRetryAction = retryFn;
    if (retryFn) {
      els.btnRetry.classList.remove("hidden");
    } else {
      els.btnRetry.classList.add("hidden");
    }
  }

  function hideBanner() {
    els.banner.className = "banner hidden";
    state.lastRetryAction = null;
  }

  function formatDate(isoString) {
    try {
      return new Date(isoString).toLocaleString("vi-VN");
    } catch {
      return isoString;
    }
  }

  function statusLabel(status) {
    return status === "assigned" ? "Đã phân công" : "Chưa phân công";
  }

  async function apiFetch(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.token) {
      headers.set("Authorization", `Bearer ${state.token}`);
    }
    if (options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    let response;
    try {
      response = await fetch(path, { ...options, headers });
    } catch (_networkErr) {
      const err = new Error(
        "Mất kết nối mạng tới máy chủ cục bộ. Vui lòng kiểm tra kết nối rồi bấm 'Thử lại'."
      );
      err.isNetworkError = true;
      throw err;
    }

    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }

    if (!response.ok) {
      const err = new Error(
        (payload && payload.message) || `Yêu cầu thất bại (HTTP ${response.status}).`
      );
      err.status = response.status;
      err.code = (payload && payload.code) || "HTTP_ERROR";
      throw err;
    }
    return payload;
  }

  function clearSession(reason = "") {
    state.token = "";
    state.user = null;
    state.jobs = [];
    state.technicians = [];
    state.notifications = [];
    state.emails = [];
    state.selectedJobId = null;
    localStorage.removeItem(STORAGE_TOKEN_KEY);
    renderAuthView();
    if (reason) {
      showBanner("warning", reason);
    }
  }

  function renderAuthView() {
    const loggedIn = Boolean(state.user);
    els.loginSection.classList.toggle("hidden", loggedIn);
    els.appSection.classList.toggle("hidden", !loggedIn);
    els.userBar.classList.toggle("hidden", !loggedIn);

    if (!loggedIn) {
      return;
    }

    const isCoord = state.user.role === "coordinator";
    els.userName.textContent = `${state.user.full_name} (${state.user.email})`;
    els.userRoleBadge.textContent = isCoord ? "Điều phối viên" : "Kỹ thuật viên";

    els.jobsHeading.textContent = isCoord
      ? "Toàn bộ phiếu sự cố phòng học"
      : "Phiếu sự cố được giao cho bạn";
    els.jobsSubtext.textContent = isCoord
      ? "Chọn phiếu chưa phân công để giao cho kỹ thuật viên đang sẵn sàng."
      : "Chỉ hiển thị các phiếu thuộc trách nhiệm của bạn (lọc từ máy chủ).";

    els.assignCard.classList.toggle("hidden", !isCoord);
    els.createJobCard.classList.toggle("hidden", !isCoord);
    els.preferenceCard.classList.toggle("hidden", isCoord);
    if (!isCoord) {
      const pref = state.user.notification_channel || "in_app";
      els.preferenceSelect.value = pref;
      els.prefCurrentBadge.textContent = pref;
    }
  }

  function renderJobs() {
    els.jobsCount.textContent = `${state.jobs.length} phiếu`;
    els.jobsList.replaceChildren();

    if (state.jobs.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-box";
      empty.textContent =
        state.user && state.user.role === "coordinator"
          ? "Không có phiếu sự cố nào khớp bộ lọc hiện tại."
          : "Hiện chưa có phiếu sự cố nào được giao cho bạn.";
      els.jobsList.appendChild(empty);
      renderSelectedJob();
      return;
    }

    for (const job of state.jobs) {
      const card = document.createElement("article");
      card.className = "job-item" + (job.job_id === state.selectedJobId ? " selected" : "");
      card.dataset.jobId = job.job_id;
      card.tabIndex = 0;

      const top = document.createElement("div");
      top.className = "job-top";

      const tags = document.createElement("div");
      tags.className = "job-tags";

      const roomTag = document.createElement("span");
      roomTag.className = "tag tag-room";
      roomTag.textContent = `Phòng ${job.room}`;

      const statusTag = document.createElement("span");
      statusTag.className = `tag tag-${job.status}`;
      statusTag.textContent = statusLabel(job.status);

      const prioTag = document.createElement("span");
      prioTag.className = `tag tag-${job.priority}`;
      prioTag.textContent = job.priority;

      tags.append(roomTag, statusTag, prioTag);
      top.appendChild(tags);

      const title = document.createElement("h3");
      title.className = "job-title";
      title.textContent = job.title;

      const desc = document.createElement("p");
      desc.className = "job-desc";
      desc.textContent = job.description;

      const footer = document.createElement("div");
      footer.className = "job-footer";

      const assigneeSpan = document.createElement("span");
      assigneeSpan.textContent = job.assignee_email
        ? `Người nhận: ${job.assignee_email}`
        : "Người nhận: Chưa phân công";

      const updatedSpan = document.createElement("span");
      updatedSpan.textContent = `Cập nhật: ${formatDate(job.updated_at)}`;

      footer.append(assigneeSpan, updatedSpan);
      card.append(top, title, desc, footer);

      card.addEventListener("click", () => {
        state.selectedJobId = job.job_id;
        renderJobs();
      });
      card.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          state.selectedJobId = job.job_id;
          renderJobs();
        }
      });

      els.jobsList.appendChild(card);
    }

    renderSelectedJob();
  }

  function renderTechnicians() {
    const previous = els.assignTechSelect.value;
    els.assignTechSelect.replaceChildren();

    for (const tech of state.technicians) {
      const opt = document.createElement("option");
      opt.value = tech.email;
      const availText = tech.availability === "AVAILABLE" ? "AVAILABLE - Sẵn sàng" : "BUSY - Đang bận";
      opt.textContent = `${tech.full_name} (${tech.email}) [${availText}]`;
      els.assignTechSelect.appendChild(opt);
    }

    if (previous && state.technicians.some((t) => t.email === previous)) {
      els.assignTechSelect.value = previous;
    }
  }

  function renderSelectedJob() {
    if (!state.user || state.user.role !== "coordinator") {
      return;
    }

    const job = state.jobs.find((item) => item.job_id === state.selectedJobId) || null;
    if (!job) {
      els.selectedJobEmpty.classList.remove("hidden");
      els.selectedJobPanel.classList.add("hidden");
      return;
    }

    els.selectedJobEmpty.classList.add("hidden");
    els.selectedJobPanel.classList.remove("hidden");

    els.detailRoom.textContent = `Phòng ${job.room}`;
    els.detailStatus.textContent = statusLabel(job.status);
    els.detailStatus.className = `tag tag-${job.status}`;
    els.detailPriority.textContent = job.priority;
    els.detailPriority.className = `tag tag-${job.priority}`;
    els.detailTitle.textContent = job.title;
    els.detailDescription.textContent = job.description;
    els.detailId.textContent = job.job_id;
    els.detailAssignee.textContent = job.assignee_email || "Chưa phân công";

    const isAssigned = job.status === "assigned";
    els.btnAssignSubmit.disabled = isAssigned || state.technicians.length === 0;
    els.btnAssignSubmit.textContent = isAssigned
      ? "Phiếu đã được phân công"
      : "Giao phiếu cho kỹ thuật viên";
  }

  function renderNotifications() {
    els.inboxCount.textContent = `${state.notifications.length} tin`;
    els.inboxList.replaceChildren();

    if (state.notifications.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-box";
      empty.textContent = "Chưa có thông báo mới trong hộp thư cá nhân.";
      els.inboxList.appendChild(empty);
      return;
    }

    for (const notif of state.notifications) {
      const box = document.createElement("div");
      box.className = "inbox-item";

      const msg = document.createElement("p");
      msg.className = "inbox-msg";
      msg.textContent = notif.message;

      const meta = document.createElement("div");
      meta.className = "inbox-meta";

      const jobSpan = document.createElement("span");
      jobSpan.textContent = `Phiếu: ${notif.job_id}`;

      const timeSpan = document.createElement("span");
      timeSpan.textContent = formatDate(notif.created_at);

      meta.append(jobSpan, timeSpan);
      box.append(msg, meta);
      els.inboxList.appendChild(box);
    }
  }

  function renderEmails() {
    els.emailInboxCount.textContent = `${state.emails.length} thư`;
    els.emailInboxList.replaceChildren();

    if (state.emails.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-box";
      empty.textContent = "Chưa có email giả lập nào trong hộp thư cục bộ.";
      els.emailInboxList.appendChild(empty);
      return;
    }

    for (const item of state.emails) {
      const box = document.createElement("div");
      box.className = "inbox-item";

      const subj = document.createElement("strong");
      subj.textContent = `${item.subject} → ${item.recipient_email}`;

      const body = document.createElement("p");
      body.className = "inbox-msg";
      body.textContent = item.body;

      const meta = document.createElement("div");
      meta.className = "inbox-meta";

      const jobSpan = document.createElement("span");
      jobSpan.textContent = `Phiếu: ${item.job_id}`;

      const timeSpan = document.createElement("span");
      timeSpan.textContent = formatDate(item.created_at);

      meta.append(jobSpan, timeSpan);
      box.append(subj, body, meta);
      els.emailInboxList.appendChild(box);
    }
  }

  async function loadDashboardData() {
    if (!state.user) return;
    const params = new URLSearchParams();
    if (els.filterStatus.value) params.set("status", els.filterStatus.value);
    if (els.filterPriority.value) params.set("priority", els.filterPriority.value);
    if (els.filterQ.value.trim()) params.set("q", els.filterQ.value.trim());

    const querySuffix = params.toString() ? `?${params.toString()}` : "";
    const requests = [
      apiFetch(`/jobs${querySuffix}`),
      apiFetch("/notifications"),
      apiFetch("/notifications/emails"),
    ];
    if (state.user.role === "coordinator") {
      requests.push(apiFetch("/technicians"));
    }

    try {
      const results = await Promise.all(requests);
      state.jobs = results[0];
      state.notifications = results[1];
      state.emails = results[2];
      if (state.user.role === "coordinator") {
        state.technicians = results[3];
        renderTechnicians();
      }
      renderJobs();
      renderNotifications();
      renderEmails();
    } catch (err) {
      if (err.status === 401) {
        clearSession("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.");
        return;
      }
      if (err.isNetworkError) {
        showBanner("error", err.message, () => loadDashboardData());
        return;
      }
      showBanner("error", `[${err.code}] ${err.message}`);
    }
  }

  async function bootstrap() {
    if (!state.token) {
      renderAuthView();
      return;
    }
    try {
      state.user = await apiFetch("/auth/me");
      renderAuthView();
      await loadDashboardData();
    } catch (err) {
      if (err.isNetworkError) {
        renderAuthView();
        showBanner("error", err.message, () => bootstrap());
        return;
      }
      clearSession();
    }
  }

  // Event listeners
  els.btnDismissBanner.addEventListener("click", hideBanner);
  els.btnRetry.addEventListener("click", () => {
    const fn = state.lastRetryAction;
    hideBanner();
    if (fn) fn();
  });

  document.querySelectorAll(".demo-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      els.loginEmail.value = btn.dataset.email || "";
      els.loginPassword.value = DEFAULT_DEMO_PASSWORD;
      els.loginEmail.focus();
    });
  });

  els.loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideBanner();
    const email = els.loginEmail.value.trim();
    const password = els.loginPassword.value;
    try {
      const data = await apiFetch("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      state.token = data.access_token;
      state.user = data.user;
      localStorage.setItem(STORAGE_TOKEN_KEY, state.token);
      renderAuthView();
      await loadDashboardData();
      showBanner("success", `Đăng nhập thành công với tài khoản ${data.user.full_name}.`);
    } catch (err) {
      if (err.isNetworkError) {
        showBanner("error", err.message);
        return;
      }
      showBanner("error", `[${err.code}] ${err.message}`);
    }
  });

  els.btnLogout.addEventListener("click", () => {
    hideBanner();
    clearSession("Bạn đã đăng xuất.");
  });

  els.btnRefresh.addEventListener("click", async () => {
    hideBanner();
    await loadDashboardData();
  });

  els.filterForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    await loadDashboardData();
  });

  els.createJobForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideBanner();
    const payload = {
      room: els.newRoom.value.trim(),
      priority: els.newPriority.value,
      title: els.newTitle.value.trim(),
      description: els.newDescription.value.trim(),
    };
    try {
      const created = await apiFetch("/jobs", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      els.createJobForm.reset();
      els.newPriority.value = "high";
      state.selectedJobId = created.job_id;
      await loadDashboardData();
      showBanner("success", `Đã tạo phiếu mới cho phòng ${created.room}: "${created.title}".`);
    } catch (err) {
      if (err.isNetworkError) {
        showBanner("error", err.message);
        return;
      }
      showBanner("error", `[${err.code}] ${err.message}`);
    }
  });

  els.assignForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!state.selectedJobId) return;
    hideBanner();

    const targetJobId = state.selectedJobId;
    const assigneeEmail = els.assignTechSelect.value;
    els.btnAssignSubmit.disabled = true;

    try {
      const result = await apiFetch(`/jobs/${encodeURIComponent(targetJobId)}/assign`, {
        method: "POST",
        body: JSON.stringify({ assignee_email: assigneeEmail }),
      });
      await loadDashboardData();
      showBanner(
        "success",
        `Đã phân công phiếu ${result.job_id} cho ${result.assignee_email} (trạng thái: ${result.status}).`
      );
    } catch (err) {
      if (err.status === 409) {
        // Bắt buộc tải lại danh sách phiếu & kỹ thuật viên trước khi cho chọn tiếp (Phần 16).
        await loadDashboardData();
        showBanner(
          "warning",
          `[${err.code}] ${err.message}. Hệ thống đã tự tải lại dữ liệu mới nhất trước khi bạn chọn tiếp.`
        );
        return;
      }
      if (err.isNetworkError) {
        showBanner("error", err.message, () => loadDashboardData());
        return;
      }
      showBanner("error", `[${err.code}] ${err.message}`);
    } finally {
      renderSelectedJob();
    }
  });

  els.preferenceForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!state.user) return;
    hideBanner();
    const chosen = els.preferenceSelect.value;
    els.btnSavePreference.disabled = true;
    try {
      const updatedUser = await apiFetch(
        `/users/${encodeURIComponent(state.user.id)}/notification-channel`,
        {
          method: "PUT",
          body: JSON.stringify({ notification_channel: chosen }),
        }
      );
      state.user = updatedUser;
      renderAuthView();
      showBanner(
        "success",
        `Đã lưu kênh nhận thông báo: ${updatedUser.notification_channel}.`
      );
    } catch (err) {
      if (err.isNetworkError) {
        showBanner("error", err.message);
        return;
      }
      showBanner("error", `[${err.code}] ${err.message}`);
    } finally {
      els.btnSavePreference.disabled = false;
    }
  });

  bootstrap();
})();

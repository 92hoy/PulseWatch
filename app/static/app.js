/* PulseWatch Dashboard Client */

(() => {
  "use strict";

  const THEME_STORAGE_KEY = "pulsewatch-theme";
  const AUTO_REFRESH_MS = 15000;

  const state = {
    targets: [],
    alerts: [],
    overview: null,
    selectedTargetId: null,
    selectedRange: "24h",
    searchQuery: "",
    statusFilter: "ALL",
    unackedOnly: false,
    autoRefresh: true,
    refreshTimer: null,
    chart: null,
    lastMetrics: null,
    pendingDeleteId: null,
  };

  const dom = {};

  function cacheDom() {
    dom.lastUpdated = document.getElementById("last-updated-label");
    dom.autoRefreshToggle = document.getElementById("auto-refresh-toggle");
    dom.checkAllBtn = document.getElementById("check-all-btn");
    dom.addTargetBtn = document.getElementById("add-target-btn");
    dom.themeToggleBtn = document.getElementById("theme-toggle-btn");

    dom.kpiTotalTargets = document.getElementById("kpi-total-targets");
    dom.kpiActiveSub = document.getElementById("kpi-active-sub");
    dom.kpiUpCount = document.getElementById("kpi-up-count");
    dom.kpiDegradedCount = document.getElementById("kpi-degraded-count");
    dom.kpiDownCount = document.getElementById("kpi-down-count");
    dom.kpiStatusBar = document.getElementById("kpi-status-bar");
    dom.kpiAvgLatency = document.getElementById("kpi-avg-latency");
    dom.kpiP95Latency = document.getElementById("kpi-p95-latency");
    dom.kpiUptime = document.getElementById("kpi-uptime");
    dom.kpiUnackedAlerts = document.getElementById("kpi-unacked-alerts");

    dom.chartTargetName = document.getElementById("chart-target-name");
    dom.chartTargetBadge = document.getElementById("chart-target-badge");
    dom.chartTargetUrl = document.getElementById("chart-target-url");
    dom.exportCsvBtn = document.getElementById("export-csv-btn");
    dom.metricAvg = document.getElementById("metric-avg");
    dom.metricP95 = document.getElementById("metric-p95");
    dom.metricUptime = document.getElementById("metric-uptime");
    dom.metricTotal = document.getElementById("metric-total");
    dom.latencyChartCanvas = document.getElementById("latency-chart");
    dom.chartEmptyState = document.getElementById("chart-empty-state");
    dom.rangeButtons = Array.from(document.querySelectorAll(".pw-seg-btn[data-range]"));

    dom.alertsUnackedPill = document.getElementById("alerts-unacked-pill");
    dom.alertsUnackedFilter = document.getElementById("alerts-unacked-filter");
    dom.alertsFeed = document.getElementById("alerts-feed");

    dom.targetSearchInput = document.getElementById("target-search-input");
    dom.targetStatusFilter = document.getElementById("target-status-filter");
    dom.targetsTbody = document.getElementById("targets-tbody");

    dom.targetModal = document.getElementById("target-modal");
    dom.targetModalTitle = document.getElementById("target-modal-title");
    dom.targetForm = document.getElementById("target-form");
    dom.modalCloseBtn = document.getElementById("modal-close-btn");
    dom.modalCancelBtn = document.getElementById("modal-cancel-btn");
    dom.modalSubmitBtn = document.getElementById("modal-submit-btn");

    dom.fieldId = document.getElementById("target-id-field");
    dom.fieldName = document.getElementById("target-name-field");
    dom.fieldUrl = document.getElementById("target-url-field");
    dom.fieldMethod = document.getElementById("target-method-field");
    dom.fieldExpectedStatus = document.getElementById("target-expected-status-field");
    dom.fieldInterval = document.getElementById("target-interval-field");
    dom.fieldTimeout = document.getElementById("target-timeout-field");
    dom.fieldLatency = document.getElementById("target-latency-field");
    dom.fieldKeyword = document.getElementById("target-keyword-field");
    dom.fieldActive = document.getElementById("target-active-field");

    dom.deleteModal = document.getElementById("delete-modal");
    dom.deleteModalDesc = document.getElementById("delete-modal-desc");
    dom.deleteCancelBtn = document.getElementById("delete-cancel-btn");
    dom.deleteConfirmBtn = document.getElementById("delete-confirm-btn");

    dom.toastContainer = document.getElementById("toast-container");
  }

  function refreshIcons() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value == null ? "" : String(value);
    return div.innerHTML;
  }

  function formatRelativeTime(iso) {
    if (!iso) return "미점검";
    const diffSec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
    if (diffSec < 10) return "방금 전";
    if (diffSec < 60) return `${diffSec}초 전`;
    const diffMin = Math.floor(diffSec / 60);
    if (diffMin < 60) return `${diffMin}분 전`;
    const diffHr = Math.floor(diffMin / 60);
    if (diffHr < 24) return `${diffHr}시간 전`;
    return `${Math.floor(diffHr / 24)}일 전`;
  }

  function formatClock(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    return d.toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
  }

  function formatChartTick(iso, range) {
    const d = new Date(iso);
    if (range === "7d") {
      return d.toLocaleDateString("ko-KR", { month: "numeric", day: "numeric" }) + " " +
        d.toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", hour12: false });
    }
    return d.toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", hour12: false });
  }

  function badgeClass(status) {
    const s = (status || "UNKNOWN").toUpperCase();
    if (s === "UP") return "pw-badge pw-badge-up";
    if (s === "DEGRADED") return "pw-badge pw-badge-degraded";
    if (s === "DOWN") return "pw-badge pw-badge-down";
    return "pw-badge pw-badge-unknown";
  }

  function dotClass(status, pulse = false) {
    const s = (status || "UNKNOWN").toUpperCase();
    const base = pulse ? "pw-pulse-dot" : "pw-dot";
    if (s === "UP") return `${base} pw-dot-up`;
    if (s === "DEGRADED") return `${base} pw-dot-degraded`;
    if (s === "DOWN") return `${base} pw-dot-down`;
    return `${base} pw-dot-unknown`;
  }

  function statusAccentColor(status) {
    if (status === "UP") return { stroke: "#10B981", fillTop: "rgba(16, 185, 129, 0.30)", fillBottom: "rgba(16, 185, 129, 0.01)" };
    if (status === "DEGRADED") return { stroke: "#F59E0B", fillTop: "rgba(245, 158, 11, 0.30)", fillBottom: "rgba(245, 158, 11, 0.01)" };
    if (status === "DOWN") return { stroke: "#F43F5E", fillTop: "rgba(244, 63, 94, 0.28)", fillBottom: "rgba(244, 63, 94, 0.01)" };
    return { stroke: "#38BDF8", fillTop: "rgba(56, 189, 248, 0.26)", fillBottom: "rgba(56, 189, 248, 0.01)" };
  }

  function showToast(message, type = "info") {
    const el = document.createElement("div");
    el.className = `pw-toast pw-toast-${type}`;
    el.textContent = message;
    dom.toastContainer.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 180ms ease";
      setTimeout(() => el.remove(), 200);
    }, 3200);
  }

  async function apiFetch(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        if (body && body.detail) {
          detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
        }
      } catch (_err) {}
      throw new Error(detail);
    }
    return res.json();
  }

  /* Theme Management */
  function getCurrentTheme() {
    return document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
  }

  function applyTheme(theme) {
    const resolved = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", resolved);
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) meta.setAttribute("content", resolved);
    try {
      localStorage.setItem(THEME_STORAGE_KEY, resolved);
    } catch (_err) {}
    if (state.lastMetrics) {
      renderChart(state.lastMetrics);
    }
  }

  function toggleTheme() {
    applyTheme(getCurrentTheme() === "dark" ? "light" : "dark");
  }

  /* Native dialog closedby fallback for older browsers */
  function installDialogLightDismissFallback() {
    if ("closedBy" in HTMLDialogElement.prototype) return;
    const isOutside = (event, dialog) => {
      const r = dialog.getBoundingClientRect();
      return event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom;
    };
    document.querySelectorAll('dialog[closedby="any"]').forEach((dialog) => {
      let pressedOutside = false;
      dialog.addEventListener("pointerdown", (e) => {
        pressedOutside = isOutside(e, dialog);
      });
      dialog.addEventListener("pointerup", (e) => {
        if (pressedOutside && isOutside(e, dialog)) dialog.close();
      });
    });
  }

  /* Rendering */
  function renderOverview(data) {
    if (!data) return;
    dom.kpiTotalTargets.textContent = data.total_targets;
    dom.kpiActiveSub.textContent = `활성 ${data.active_targets}개`;
    dom.kpiUpCount.textContent = data.up_count;
    dom.kpiDegradedCount.textContent = data.degraded_count;
    dom.kpiDownCount.textContent = data.down_count;
    dom.kpiAvgLatency.textContent = Number(data.avg_latency_ms || 0).toFixed(1);
    dom.kpiP95Latency.textContent = Number(data.p95_latency_ms || 0).toFixed(1);
    dom.kpiUptime.textContent = `${Number(data.overall_uptime_pct || 0).toFixed(2)}%`;
    dom.kpiUnackedAlerts.textContent = data.unacked_alerts_count;
    dom.alertsUnackedPill.textContent = data.unacked_alerts_count;
    dom.lastUpdated.textContent = `동기화 ${formatClock(data.last_updated_at)}`;

    const total = Math.max(1, data.total_targets);
    const upPct = (data.up_count / total) * 100;
    const degPct = (data.degraded_count / total) * 100;
    const downPct = (data.down_count / total) * 100;
    dom.kpiStatusBar.innerHTML = `
      <span style="width:${upPct}%; background:#10B981;"></span>
      <span style="width:${degPct}%; background:#F59E0B;"></span>
      <span style="width:${downPct}%; background:#F43F5E;"></span>
    `;
  }

  function renderUptimeBars(recentChecks) {
    const slots = 10;
    const padded = Array.isArray(recentChecks) ? recentChecks.slice(-slots) : [];
    const emptyCount = Math.max(0, slots - padded.length);
    let html = "";
    for (let i = 0; i < emptyCount; i++) {
      html += `<span class="pw-uptime-bar bar-empty" title="데이터 없음"></span>`;
    }
    for (const pt of padded) {
      const cls = pt.status === "UP" ? "bar-up" : pt.status === "DEGRADED" ? "bar-degraded" : "bar-down";
      const title = `${pt.status} · ${Number(pt.latency_ms).toFixed(1)}ms · HTTP ${pt.status_code ?? "ERR"} (${formatClock(pt.checked_at)})`;
      html += `<span class="pw-uptime-bar ${cls}" title="${escapeHtml(title)}"></span>`;
    }
    return `<div class="pw-uptime-bars" aria-label="최근 10회 상태">${html}</div>`;
  }

  function renderTargetsTable() {
    const q = state.searchQuery.trim().toLowerCase();
    const filtered = state.targets.filter((t) => {
      if (state.statusFilter !== "ALL" && t.current_status !== state.statusFilter) return false;
      if (q && !t.name.toLowerCase().includes(q) && !t.url.toLowerCase().includes(q)) return false;
      return true;
    });

    if (filtered.length === 0) {
      dom.targetsTbody.innerHTML = `
        <tr>
          <td colspan="7" class="py-12 text-center">
            <div class="flex flex-col items-center gap-2 pw-text-muted">
              <p class="text-sm font-medium">${state.targets.length === 0 ? "등록된 모니터링 타깃이 없습니다." : "검색 조건에 일치하는 타깃이 없습니다."}</p>
              <p class="text-xs">${state.targets.length === 0 ? '우측 상단 "타깃 추가" 버튼으로 첫 엔드포인트를 등록해 보세요.' : "검색어 또는 상태 필터를 변경해 보세요."}</p>
            </div>
          </td>
        </tr>`;
      return;
    }

    dom.targetsTbody.innerHTML = filtered
      .map((t) => {
        const selectedClass = t.id === state.selectedTargetId ? "is-selected" : "";
        const latencyText = t.last_latency_ms != null ? `${Number(t.last_latency_ms).toFixed(1)} ms` : "—";
        const uptimeVal = Number(t.uptime_24h_pct || 0).toFixed(2);
        const uptimeColor = t.uptime_24h_pct >= 98 ? "pw-color-up" : t.uptime_24h_pct >= 85 ? "pw-color-degraded" : "pw-color-down";
        const errHint = t.last_error ? `<p class="text-[11px] pw-color-down truncate max-w-[260px] mt-0.5" title="${escapeHtml(t.last_error)}">${escapeHtml(t.last_error)}</p>` : "";

        return `
          <tr class="${selectedClass}" data-target-id="${t.id}">
            <td>
              <div class="min-w-[180px] max-w-[300px]">
                <div class="flex items-center gap-2">
                  <span class="font-semibold pw-text-primary truncate">${escapeHtml(t.name)}</span>
                  ${t.is_active ? "" : '<span class="text-[10px] px-1.5 py-0.5 rounded bg-slate-500/20 pw-text-muted">PAUSED</span>'}
                </div>
                <p class="text-xs font-mono pw-text-muted truncate mt-0.5" title="${escapeHtml(t.url)}">${escapeHtml(t.url)}</p>
                ${errHint}
              </div>
            </td>
            <td>
              <span class="${badgeClass(t.current_status)}">
                <span class="${dotClass(t.current_status, t.current_status !== 'UNKNOWN')}"></span>
                ${escapeHtml(t.current_status)}
              </span>
            </td>
            <td>${renderUptimeBars(t.recent_checks)}</td>
            <td class="font-mono tabular-nums font-medium pw-text-primary whitespace-nowrap">${latencyText}</td>
            <td class="font-mono tabular-nums font-semibold ${uptimeColor} whitespace-nowrap">${uptimeVal}%</td>
            <td class="text-xs pw-text-muted whitespace-nowrap font-mono tabular-nums" title="${escapeHtml(t.last_checked_at || '')}">
              ${formatRelativeTime(t.last_checked_at)}
            </td>
            <td class="text-right whitespace-nowrap">
              <div class="inline-flex items-center gap-1" data-row-actions>
                <button type="button" class="pw-btn pw-btn-ghost h-8 px-2 text-xs" data-action="check" data-id="${t.id}" title="즉시 점검">
                  <i data-lucide="play" class="w-3.5 h-3.5"></i>
                </button>
                <button type="button" class="pw-btn pw-btn-ghost h-8 px-2 text-xs" data-action="edit" data-id="${t.id}" title="수정">
                  <i data-lucide="pencil" class="w-3.5 h-3.5"></i>
                </button>
                <button type="button" class="pw-btn pw-btn-ghost h-8 px-2 text-xs hover:text-rose-400" data-action="delete" data-id="${t.id}" title="삭제">
                  <i data-lucide="trash-2" class="w-3.5 h-3.5"></i>
                </button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");

    refreshIcons();
  }

  function renderAlertsFeed() {
    if (!state.alerts || state.alerts.length === 0) {
      dom.alertsFeed.innerHTML = `
        <div class="h-full min-h-[200px] flex flex-col items-center justify-center text-center pw-text-muted">
          <i data-lucide="check-circle-2" class="w-8 h-8 mb-2 opacity-50"></i>
          <p class="text-sm font-medium">${state.unackedOnly ? "미확인 알림이 없습니다." : "아직 발생한 알림이 없습니다."}</p>
          <p class="text-xs mt-1">상태 전환이 감지되면 이곳에 기록됩니다.</p>
        </div>`;
      refreshIcons();
      return;
    }

    dom.alertsFeed.innerHTML = state.alerts
      .map((a) => {
        const sevClass = a.severity === "CRITICAL" ? "pw-badge-down" : a.severity === "WARNING" ? "pw-badge-degraded" : "pw-badge-up";
        return `
          <div class="pw-alert-item ${a.acknowledged ? "is-acked" : ""}">
            <div class="flex items-start justify-between gap-2">
              <span class="pw-badge ${sevClass}">${escapeHtml(a.severity)}</span>
              <span class="text-[11px] font-mono pw-text-muted tabular-nums">${formatRelativeTime(a.created_at)}</span>
            </div>
            <p class="text-xs font-semibold pw-text-primary mt-2 truncate">${escapeHtml(a.target_name)}</p>
            <p class="text-[11px] font-mono pw-text-secondary mt-0.5">${escapeHtml(a.previous_status)} → ${escapeHtml(a.new_status)}</p>
            <p class="text-xs pw-text-muted mt-1 leading-relaxed break-words">${escapeHtml(a.message)}</p>
            <div class="mt-2.5 flex items-center justify-between gap-2">
              <span class="text-[11px] pw-text-muted">${a.webhook_sent ? "Webhook 전송됨" : "로컬 기록"}</span>
              ${
                a.acknowledged
                  ? '<span class="text-[11px] pw-color-up font-medium">확인 완료</span>'
                  : `<button type="button" class="pw-btn pw-btn-secondary h-7 px-2.5 text-[11px]" data-ack-id="${a.id}">확인 (Ack)</button>`
              }
            </div>
          </div>
        `;
      })
      .join("");
    refreshIcons();
  }

  function renderChart(metrics) {
    state.lastMetrics = metrics;
    const selectedTarget = state.targets.find((t) => t.id === state.selectedTargetId);

    if (!selectedTarget || !metrics) {
      dom.chartTargetName.textContent = "타깃을 선택하세요";
      dom.chartTargetUrl.textContent = "—";
      dom.chartTargetBadge.classList.add("hidden");
      dom.exportCsvBtn.disabled = true;
      dom.metricAvg.textContent = "— ms";
      dom.metricP95.textContent = "— ms";
      dom.metricUptime.textContent = "—%";
      dom.metricTotal.textContent = "0";
      dom.chartEmptyState.classList.remove("hidden");
      if (state.chart) {
        state.chart.destroy();
        state.chart = null;
      }
      return;
    }

    dom.chartTargetName.textContent = selectedTarget.name;
    dom.chartTargetUrl.textContent = selectedTarget.url;
    dom.chartTargetBadge.className = badgeClass(selectedTarget.current_status);
    dom.chartTargetBadge.textContent = selectedTarget.current_status;
    dom.chartTargetBadge.classList.remove("hidden");
    dom.exportCsvBtn.disabled = false;

    dom.metricAvg.textContent = `${Number(metrics.avg_latency_ms || 0).toFixed(1)} ms`;
    dom.metricP95.textContent = `${Number(metrics.p95_latency_ms || 0).toFixed(1)} ms`;
    dom.metricUptime.textContent = `${Number(metrics.uptime_pct || 0).toFixed(2)}%`;
    dom.metricTotal.textContent = String(metrics.total_checks || 0);

    const points = metrics.points || [];
    if (points.length === 0) {
      dom.chartEmptyState.classList.remove("hidden");
      if (state.chart) {
        state.chart.destroy();
        state.chart = null;
      }
      return;
    }
    dom.chartEmptyState.classList.add("hidden");

    const ctx = dom.latencyChartCanvas.getContext("2d");
    const accent = statusAccentColor(selectedTarget.current_status);
    const styles = getComputedStyle(document.documentElement);
    const gridColor = styles.getPropertyValue("--pw-chart-grid").trim() || "rgba(148,163,184,0.1)";
    const tickColor = styles.getPropertyValue("--pw-chart-tick").trim() || "#94A3B8";
    const isDark = getCurrentTheme() === "dark";

    const gradient = ctx.createLinearGradient(0, 0, 0, 260);
    gradient.addColorStop(0, accent.fillTop);
    gradient.addColorStop(1, accent.fillBottom);

    const labels = points.map((p) => formatChartTick(p.checked_at, metrics.range));
    const values = points.map((p) => Number(p.latency_ms));
    const pointColors = points.map((p) =>
      p.status === "DOWN" ? "#F43F5E" : p.status === "DEGRADED" ? "#F59E0B" : accent.stroke
    );

    if (state.chart) {
      state.chart.destroy();
    }

    state.chart = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "응답시간 (ms)",
            data: values,
            borderColor: accent.stroke,
            borderWidth: 2,
            backgroundColor: gradient,
            fill: true,
            tension: 0.34,
            pointRadius: points.length > 60 ? 0 : 2.5,
            pointHoverRadius: 5,
            pointBackgroundColor: pointColors,
            pointBorderColor: isDark ? "#0B0F19" : "#FFFFFF",
            pointBorderWidth: 1.5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: isDark ? "#0F172A" : "#FFFFFF",
            titleColor: isDark ? "#F1F5F9" : "#0F172A",
            bodyColor: isDark ? "#CBD5E1" : "#334155",
            borderColor: isDark ? "rgba(148,163,184,0.28)" : "rgba(15,23,42,0.16)",
            borderWidth: 1,
            padding: 10,
            callbacks: {
              label: (ctxItem) => {
                const pt = points[ctxItem.dataIndex];
                const code = pt.status_code != null ? `HTTP ${pt.status_code}` : "ERR";
                return ` ${Number(pt.latency_ms).toFixed(1)} ms · ${pt.status} (${code})`;
              },
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: {
              color: tickColor,
              maxTicksLimit: 8,
              font: { family: "JetBrains Mono, monospace", size: 10 },
            },
          },
          y: {
            beginAtZero: true,
            grid: { color: gridColor },
            ticks: {
              color: tickColor,
              callback: (v) => `${v}ms`,
              font: { family: "JetBrains Mono, monospace", size: 10 },
            },
          },
        },
      },
    });
  }

  /* Data Loading */
  async function loadTargetMetrics(targetId, range = state.selectedRange) {
    if (!targetId) {
      renderChart(null);
      return;
    }
    try {
      const metrics = await apiFetch(`/api/targets/${targetId}/metrics?range=${encodeURIComponent(range)}`);
      renderChart(metrics);
    } catch (err) {
      showToast(`메트릭 조회 실패: ${err.message}`, "error");
    }
  }

  async function refreshAll({ silent = false } = {}) {
    try {
      const [overview, targets, alerts] = await Promise.all([
        apiFetch("/api/overview"),
        apiFetch("/api/targets"),
        apiFetch(`/api/alerts?limit=50&unacked_only=${state.unackedOnly}`),
      ]);
      state.overview = overview;
      state.targets = targets;
      state.alerts = alerts;

      if (!state.selectedTargetId && targets.length > 0) {
        state.selectedTargetId = targets[0].id;
      } else if (state.selectedTargetId && !targets.some((t) => t.id === state.selectedTargetId)) {
        state.selectedTargetId = targets.length > 0 ? targets[0].id : null;
      }

      renderOverview(overview);
      renderTargetsTable();
      renderAlertsFeed();

      if (state.selectedTargetId) {
        await loadTargetMetrics(state.selectedTargetId, state.selectedRange);
      } else {
        renderChart(null);
      }
    } catch (err) {
      if (!silent) showToast(`데이터 동기화 실패: ${err.message}`, "error");
    }
  }

  /* Auto Refresh */
  function startAutoRefresh() {
    stopAutoRefresh();
    if (!state.autoRefresh) return;
    state.refreshTimer = setInterval(() => {
      refreshAll({ silent: true });
    }, AUTO_REFRESH_MS);
  }

  function stopAutoRefresh() {
    if (state.refreshTimer) {
      clearInterval(state.refreshTimer);
      state.refreshTimer = null;
    }
  }

  /* Modal Helpers */
  function openCreateModal() {
    dom.targetForm.reset();
    dom.fieldId.value = "";
    dom.fieldMethod.value = "GET";
    dom.fieldExpectedStatus.value = "200";
    dom.fieldInterval.value = "60";
    dom.fieldTimeout.value = "5";
    dom.fieldLatency.value = "800";
    dom.fieldActive.checked = true;
    dom.targetModalTitle.textContent = "새 모니터링 타깃 추가";
    dom.modalSubmitBtn.textContent = "타깃 생성";
    dom.targetModal.showModal();
  }

  function openEditModal(target) {
    dom.fieldId.value = String(target.id);
    dom.fieldName.value = target.name;
    dom.fieldUrl.value = target.url;
    dom.fieldMethod.value = target.method;
    dom.fieldExpectedStatus.value = String(target.expected_status);
    dom.fieldInterval.value = String(target.interval_seconds);
    dom.fieldTimeout.value = String(target.timeout_seconds);
    dom.fieldLatency.value = String(target.latency_threshold_ms);
    dom.fieldKeyword.value = target.expected_keyword || "";
    dom.fieldActive.checked = Boolean(target.is_active);
    dom.targetModalTitle.textContent = "모니터링 타깃 수정";
    dom.modalSubmitBtn.textContent = "변경 사항 저장";
    dom.targetModal.showModal();
  }

  function openDeleteModal(target) {
    state.pendingDeleteId = target.id;
    dom.deleteModalDesc.textContent = `"${target.name}" 타깃과 연결된 모든 점검 이력 및 알림 기록이 삭제됩니다.`;
    dom.deleteModal.showModal();
  }

  /* Event Handlers */
  function bindEvents() {
    dom.themeToggleBtn.addEventListener("click", toggleTheme);

    dom.autoRefreshToggle.addEventListener("click", () => {
      state.autoRefresh = !state.autoRefresh;
      dom.autoRefreshToggle.setAttribute("aria-pressed", String(state.autoRefresh));
      if (state.autoRefresh) {
        startAutoRefresh();
        showToast("15초 자동 새로고침이 활성화되었습니다.", "info");
      } else {
        stopAutoRefresh();
        showToast("자동 새로고침이 일시 중지되었습니다.", "info");
      }
    });

    dom.checkAllBtn.addEventListener("click", async () => {
      dom.checkAllBtn.disabled = true;
      const icon = dom.checkAllBtn.querySelector("svg, i");
      if (icon) icon.classList.add("pw-spin");
      try {
        const res = await apiFetch("/api/targets/check-all", { method: "POST" });
        showToast(`${res.checked_count}개 타깃 일괄 점검이 완료되었습니다.`, "success");
        await refreshAll({ silent: true });
      } catch (err) {
        showToast(`전체 점검 실패: ${err.message}`, "error");
      } finally {
        dom.checkAllBtn.disabled = false;
        const currIcon = dom.checkAllBtn.querySelector("svg, i");
        if (currIcon) currIcon.classList.remove("pw-spin");
      }
    });

    dom.addTargetBtn.addEventListener("click", openCreateModal);
    dom.modalCloseBtn.addEventListener("click", () => dom.targetModal.close());
    dom.modalCancelBtn.addEventListener("click", () => dom.targetModal.close());
    dom.deleteCancelBtn.addEventListener("click", () => dom.deleteModal.close());

    dom.targetForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const idVal = dom.fieldId.value.trim();
      const payload = {
        name: dom.fieldName.value.trim(),
        url: dom.fieldUrl.value.trim(),
        method: dom.fieldMethod.value,
        expected_status: Number(dom.fieldExpectedStatus.value),
        interval_seconds: Number(dom.fieldInterval.value),
        timeout_seconds: Number(dom.fieldTimeout.value),
        latency_threshold_ms: Number(dom.fieldLatency.value),
        expected_keyword: dom.fieldKeyword.value.trim() || null,
        is_active: dom.fieldActive.checked,
      };

      dom.modalSubmitBtn.disabled = true;
      try {
        if (idVal) {
          await apiFetch(`/api/targets/${idVal}`, {
            method: "PATCH",
            body: JSON.stringify(payload),
          });
          showToast("타깃 설정이 수정되었습니다.", "success");
        } else {
          const created = await apiFetch("/api/targets", {
            method: "POST",
            body: JSON.stringify(payload),
          });
          state.selectedTargetId = created.id;
          showToast("새 모니터링 타깃이 등록되었습니다.", "success");
        }
        dom.targetModal.close();
        await refreshAll({ silent: true });
      } catch (err) {
        showToast(`저장 실패: ${err.message}`, "error");
      } finally {
        dom.modalSubmitBtn.disabled = false;
      }
    });

    dom.deleteConfirmBtn.addEventListener("click", async () => {
      const id = state.pendingDeleteId;
      if (!id) return;
      dom.deleteConfirmBtn.disabled = true;
      try {
        await apiFetch(`/api/targets/${id}`, { method: "DELETE" });
        if (state.selectedTargetId === id) state.selectedTargetId = null;
        dom.deleteModal.close();
        showToast("타깃이 삭제되었습니다.", "success");
        await refreshAll({ silent: true });
      } catch (err) {
        showToast(`삭제 실패: ${err.message}`, "error");
      } finally {
        dom.deleteConfirmBtn.disabled = false;
        state.pendingDeleteId = null;
      }
    });

    dom.rangeButtons.forEach((btn) => {
      btn.addEventListener("click", async () => {
        const range = btn.getAttribute("data-range");
        if (!range || range === state.selectedRange) return;
        state.selectedRange = range;
        dom.rangeButtons.forEach((b) => b.classList.toggle("is-active", b === btn));
        if (state.selectedTargetId) {
          await loadTargetMetrics(state.selectedTargetId, range);
        }
      });
    });

    dom.exportCsvBtn.addEventListener("click", () => {
      if (!state.selectedTargetId) return;
      window.location.href = `/api/targets/${state.selectedTargetId}/export.csv`;
    });

    dom.alertsUnackedFilter.addEventListener("change", async () => {
      state.unackedOnly = dom.alertsUnackedFilter.checked;
      await refreshAll({ silent: true });
    });

    dom.alertsFeed.addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-ack-id]");
      if (!btn) return;
      const alertId = btn.getAttribute("data-ack-id");
      btn.disabled = true;
      try {
        await apiFetch(`/api/alerts/${alertId}/ack`, { method: "POST" });
        showToast("알림이 확인 처리되었습니다.", "success");
        await refreshAll({ silent: true });
      } catch (err) {
        btn.disabled = false;
        showToast(`알림 확인 실패: ${err.message}`, "error");
      }
    });

    dom.targetSearchInput.addEventListener("input", () => {
      state.searchQuery = dom.targetSearchInput.value;
      renderTargetsTable();
    });

    dom.targetStatusFilter.addEventListener("change", () => {
      state.statusFilter = dom.targetStatusFilter.value;
      renderTargetsTable();
    });

    dom.targetsTbody.addEventListener("click", async (e) => {
      const actionBtn = e.target.closest("button[data-action]");
      if (actionBtn) {
        e.stopPropagation();
        const action = actionBtn.getAttribute("data-action");
        const id = Number(actionBtn.getAttribute("data-id"));
        const target = state.targets.find((t) => t.id === id);
        if (!target) return;

        if (action === "check") {
          actionBtn.disabled = true;
          try {
            const res = await apiFetch(`/api/targets/${id}/check`, { method: "POST" });
            showToast(`${target.name}: ${res.status} (${Number(res.latency_ms).toFixed(1)}ms)`, res.status === "DOWN" ? "error" : "success");
            state.selectedTargetId = id;
            await refreshAll({ silent: true });
          } catch (err) {
            showToast(`점검 실패: ${err.message}`, "error");
          } finally {
            actionBtn.disabled = false;
          }
        } else if (action === "edit") {
          openEditModal(target);
        } else if (action === "delete") {
          openDeleteModal(target);
        }
        return;
      }

      const row = e.target.closest("tr[data-target-id]");
      if (row) {
        const id = Number(row.getAttribute("data-target-id"));
        if (id && id !== state.selectedTargetId) {
          state.selectedTargetId = id;
          renderTargetsTable();
          await loadTargetMetrics(id, state.selectedRange);
        }
      }
    });

    window.addEventListener("storage", (e) => {
      if (e.key === THEME_STORAGE_KEY && (e.newValue === "light" || e.newValue === "dark")) {
        applyTheme(e.newValue);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", async () => {
    cacheDom();
    installDialogLightDismissFallback();
    bindEvents();
    refreshIcons();
    await refreshAll();
    startAutoRefresh();
  });
})();

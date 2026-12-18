(function () {
  const overlay = document.getElementById("panel-overlay");
  const panel = document.getElementById("opp-side-panel");
  const backdrop = document.getElementById("panel-backdrop");
  if (!overlay || !panel || !backdrop) return;

  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

  const elTitle = document.getElementById("panel-title");
  const elPoster = document.getElementById("panel-poster");
  const elMeta = document.getElementById("panel-meta");
  const elDesc = document.getElementById("panel-description");
  const elInterests = document.getElementById("panel-interests");
  const elReqHeading = document.getElementById("panel-req-heading");
  const elBanner = document.getElementById("panel-status-banner");
  const elReqs = document.getElementById("panel-requirements");
  const elApplySlot = document.getElementById("panel-apply-slot");
  const btnSave = document.getElementById("panel-save-btn");
  const elSaveIcon = document.getElementById("panel-save-icon");
  const elSaveLabel = document.getElementById("panel-save-label");
  const btnClose = document.getElementById("panel-close-btn");

  let activeOppId = null;

  function openPanel() {
    overlay.classList.add("open");
    panel.setAttribute("aria-hidden", "false");
  }

  function closePanel() {
    overlay.classList.remove("open");
    panel.setAttribute("aria-hidden", "true");
  }

  function clearChildren(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function setSaveVisual(isSaved) {
    btnSave.dataset.saved = isSaved ? "1" : "0";
    elSaveLabel.textContent = isSaved ? "Saved" : "Save";
    elSaveIcon.textContent = isSaved ? "bookmark" : "bookmark_border";
    elSaveIcon.style.color = isSaved ? "var(--primary)" : "";
    elSaveIcon.style.fontVariationSettings = isSaved ? "'FILL' 1" : "";
  }

  function renderPanel(data) {
    activeOppId = data.opportunity_id;
    elTitle.textContent = data.title;
    elPoster.textContent = data.poster;

    clearChildren(elMeta);
    const catSpan = document.createElement("span");
    catSpan.className = "badge";
    catSpan.textContent = data.category;
    elMeta.appendChild(catSpan);

    const dlSpan = document.createElement("span");
    dlSpan.className = data.is_expired ? "badge badge-expired" : "badge badge-tint";
    const schedIcon = document.createElement("span");
    schedIcon.className = "material-symbols-outlined";
    schedIcon.style.fontSize = "15px";
    schedIcon.textContent = "schedule";
    dlSpan.appendChild(schedIcon);
    const dlText = document.createElement("span");
    dlText.textContent = data.is_expired ? "Expired (" + data.deadline + ")" : "Due " + data.deadline;
    dlSpan.appendChild(dlText);
    elMeta.appendChild(dlSpan);

    elDesc.textContent = data.description;

    clearChildren(elInterests);
    data.interests.forEach(function (name) {
      const b = document.createElement("span");
      b.className = "badge";
      b.textContent = name;
      elInterests.appendChild(b);
    });

    clearChildren(elBanner);
    clearChildren(elReqs);
    clearChildren(elApplySlot);
    setSaveVisual(data.is_saved);

    if (data.is_expired || data.status !== "active") {
      elReqHeading.textContent = "Opportunity status";
      const box = document.createElement("div");
      box.className = "error-box";
      const title = document.createElement("strong");
      title.textContent = data.is_expired ? "This opportunity has expired" : "This opportunity is inactive";
      const msg = document.createElement("span");
      msg.style.fontSize = "14px";
      msg.textContent = "Applications are closed.";
      box.appendChild(title);
      box.appendChild(msg);
      elBanner.appendChild(box);
    } else if (data.eligible) {
      elReqHeading.textContent = "Eligibility & requirements";
      const reqList = data.requirements.length ? data.requirements : ["No special restrictions."];
      reqList.forEach(function (req) {
        const li = document.createElement("li");
        const icon = document.createElement("span");
        icon.className = "material-symbols-outlined";
        icon.style.fontSize = "18px";
        icon.style.color = "var(--on-surface-variant)";
        icon.textContent = "check_circle";
        const span = document.createElement("span");
        span.textContent = req;
        li.appendChild(icon);
        li.appendChild(span);
        elReqs.appendChild(li);
      });

      const applyLink = document.createElement("a");
      applyLink.className = "btn";
      applyLink.href = data.apply_path;
      applyLink.textContent = "Apply now";
      applyLink.target = "_blank";
      applyLink.rel = "noopener noreferrer";
      elApplySlot.appendChild(applyLink);
    } else {
      elReqHeading.textContent = "Unmet requirements";
      const box = document.createElement("div");
      box.className = "error-box";
      const title = document.createElement("strong");
      title.textContent = "Not eligible to apply";
      const msg = document.createElement("span");
      msg.style.fontSize = "14px";
      msg.textContent = "Your profile does not currently meet the following requirements:";
      box.appendChild(title);
      box.appendChild(msg);
      elBanner.appendChild(box);

      data.failed_requirements.forEach(function (reason) {
        const li = document.createElement("li");
        li.className = "failed";
        const icon = document.createElement("span");
        icon.className = "material-symbols-outlined";
        icon.style.fontSize = "18px";
        icon.textContent = "cancel";
        const span = document.createElement("span");
        span.textContent = reason;
        li.appendChild(icon);
        li.appendChild(span);
        elReqs.appendChild(li);
      });
    }
  }

  function loadOpportunity(oppId) {
    elTitle.textContent = "Loading...";
    elPoster.textContent = "";
    clearChildren(elMeta);
    elDesc.textContent = "";
    clearChildren(elInterests);
    clearChildren(elBanner);
    clearChildren(elReqs);
    clearChildren(elApplySlot);
    openPanel();

    fetch("/opportunities/" + oppId + "/panel", {
      method: "POST",
      headers: {
        "X-CSRFToken": csrfToken,
        "Accept": "application/json"
      }
    })
      .then(function (res) {
        if (!res.ok) {
          throw new Error("Load failed");
        }
        return res.json();
      })
      .then(function (data) {
        renderPanel(data);
      })
      .catch(function () {
        elTitle.textContent = "Could not load opportunity";
      });
  }

  document.querySelectorAll(".opp-card[data-opportunity-id]").forEach(function (card) {
    card.addEventListener("click", function () {
      loadOpportunity(card.dataset.opportunityId);
    });
    card.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        loadOpportunity(card.dataset.opportunityId);
      }
    });
  });

  btnSave.addEventListener("click", function () {
    if (!activeOppId) return;
    fetch("/opportunities/" + activeOppId + "/save", {
      method: "POST",
      headers: {
        "X-CSRFToken": csrfToken,
        "Accept": "application/json"
      }
    })
      .then(function (res) {
        if (!res.ok) {
          return null;
        }
        return res.json();
      })
      .then(function (data) {
        if (!data) return;
        setSaveVisual(data.saved);

        const countEl = document.getElementById("saved-count");
        if (countEl) {
          const cur = parseInt(countEl.textContent || "0", 10);
          const next = Math.max(0, cur + (data.saved ? 1 : -1));
          countEl.textContent = String(next);
          const lbl = document.getElementById("saved-results-label");
          if (lbl) lbl.textContent = next + " saved";
        }

        if (!data.saved && window.location.pathname === "/saved") {
          const card = document.querySelector('.opp-card[data-opportunity-id="' + activeOppId + '"]');
          if (card) card.remove();
          closePanel();
        }
      })
      .catch(function () {
        // Ignore transient network errors
      });
  });

  btnClose.addEventListener("click", closePanel);
  backdrop.addEventListener("click", closePanel);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closePanel();
  });
})();

(function () {
  const panel = document.getElementById("opp-side-panel");
  const backdrop = document.getElementById("panel-backdrop");
  if (!panel || !backdrop) return;

  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

  const elTitle = document.getElementById("panel-title");
  const elMeta = document.getElementById("panel-meta");
  const elDesc = document.getElementById("panel-description");
  const elInterests = document.getElementById("panel-interests");
  const elReqs = document.getElementById("panel-requirements");
  const elAction = document.getElementById("panel-action");
  const btnSave = document.getElementById("panel-save-btn");
  const btnClose = document.getElementById("panel-close-btn");

  let activeOppId = null;

  function openPanel() {
    panel.classList.add("open");
    backdrop.classList.add("open");
    panel.setAttribute("aria-hidden", "false");
  }

  function closePanel() {
    panel.classList.remove("open");
    backdrop.classList.remove("open");
    panel.setAttribute("aria-hidden", "true");
  }

  function clearChildren(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function renderPanel(data) {
    activeOppId = data.opportunity_id;
    elTitle.textContent = data.title;

    clearChildren(elMeta);
    const catSpan = document.createElement("span");
    catSpan.className = "badge";
    catSpan.textContent = data.category;
    elMeta.appendChild(catSpan);

    if (data.is_expired) {
      const expSpan = document.createElement("span");
      expSpan.className = "badge badge-expired";
      expSpan.textContent = "Expired";
      elMeta.appendChild(expSpan);
    }

    const infoSpan = document.createElement("span");
    infoSpan.textContent = "By " + data.poster + " \u00B7 Deadline: " + data.deadline;
    elMeta.appendChild(infoSpan);

    elDesc.textContent = data.description;

    clearChildren(elInterests);
    data.interests.forEach(function (name) {
      const b = document.createElement("span");
      b.className = "badge";
      b.textContent = name;
      elInterests.appendChild(b);
    });

    clearChildren(elReqs);
    if (data.requirements.length === 0) {
      const li = document.createElement("li");
      li.textContent = "No special restrictions.";
      elReqs.appendChild(li);
    } else {
      data.requirements.forEach(function (req) {
        const li = document.createElement("li");
        li.textContent = req;
        elReqs.appendChild(li);
      });
    }

    btnSave.textContent = data.is_saved ? "Saved" : "Save";
    btnSave.className = data.is_saved ? "btn btn-secondary" : "btn btn-secondary";
    btnSave.dataset.saved = data.is_saved ? "1" : "0";
    btnSave.textContent = data.is_saved ? "Unsave" : "Save";

    clearChildren(elAction);
    if (data.is_expired || data.status !== "active") {
      const closedBox = document.createElement("div");
      closedBox.className = "failed-box";
      closedBox.textContent = data.is_expired
        ? "This opportunity has expired and is no longer accepting applications."
        : "This opportunity is not active.";
      elAction.appendChild(closedBox);
    } else if (data.eligible) {
      const applyLink = document.createElement("a");
      applyLink.className = "btn";
      applyLink.href = data.apply_path;
      applyLink.textContent = "Apply";
      applyLink.target = "_blank";
      applyLink.rel = "noopener noreferrer";
      elAction.appendChild(applyLink);
    } else {
      const box = document.createElement("div");
      box.className = "failed-box";
      const heading = document.createElement("strong");
      heading.textContent = "You are not eligible. Failed requirements:";
      box.appendChild(heading);

      const ul = document.createElement("ul");
      ul.className = "req-list";
      data.failed_requirements.forEach(function (reason) {
        const li = document.createElement("li");
        li.textContent = reason;
        ul.appendChild(li);
      });
      box.appendChild(ul);
      elAction.appendChild(box);
    }
  }

  async function loadOpportunity(oppId) {
    elTitle.textContent = "Loading...";
    clearChildren(elMeta);
    elDesc.textContent = "";
    clearChildren(elInterests);
    clearChildren(elReqs);
    clearChildren(elAction);
    openPanel();

    try {
      const res = await fetch("/opportunities/" + oppId + "/panel", {
        method: "POST",
        headers: {
          "X-CSRFToken": csrfToken,
          "Accept": "application/json",
        },
      });
      if (!res.ok) {
        elTitle.textContent = "Could not load opportunity";
        return;
      }
      const data = await res.json();
      renderPanel(data);
    } catch (err) {
      elTitle.textContent = "Could not load opportunity";
    }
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

  btnSave.addEventListener("click", async function () {
    if (!activeOppId) return;
    try {
      const res = await fetch("/opportunities/" + activeOppId + "/save", {
        method: "POST",
        headers: {
          "X-CSRFToken": csrfToken,
          "Accept": "application/json",
        },
      });
      if (!res.ok) return;
      const data = await res.json();
      btnSave.textContent = data.saved ? "Unsave" : "Save";
      btnSave.dataset.saved = data.saved ? "1" : "0";
      if (!data.saved && window.location.pathname === "/saved") {
        const card = document.querySelector('.opp-card[data-opportunity-id="' + activeOppId + '"]');
        if (card) card.remove();
        closePanel();
      }
    } catch (err) {
      // Ignore transient network errors
    }
  });

  btnClose.addEventListener("click", closePanel);
  backdrop.addEventListener("click", closePanel);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closePanel();
  });
})();

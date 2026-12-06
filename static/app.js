"use strict";

const rows = document.getElementById("nodes");
const message = document.getElementById("message");
const refresh = document.getElementById("refresh");
const statuses = new Set(["healthy", "warning", "critical"]);
const summaryMessage = document.getElementById("summary-message");
const summaryCounts = ["total", ...statuses].map(
    (key) => [key, document.getElementById("summary-" + key)]
);

function addCell(row, value, className) {
    const cell = document.createElement("td");
    cell.textContent = String(value);
    if (className) cell.classList.add(className);
    row.appendChild(cell);
}

function renderNodes(nodes) {
    const fragment = document.createDocumentFragment();
    for (const node of nodes) {
        const row = document.createElement("tr");
        const status = statuses.has(node.status) ? node.status : "unknown";
        addCell(row, node.name);
        addCell(row, status.toUpperCase(), status);
        addCell(row, `${node.cpu_percent}%`);
        addCell(row, `${node.memory_percent}%`);
        fragment.appendChild(row);
    }
    rows.replaceChildren(fragment);
}

async function refreshNodes() {
    message.textContent = "Loading...";
    try {
        const response = await fetch("/api/nodes", {cache: "no-store"});
        if (!response.ok) throw new Error("API request failed");
        const data = await response.json();
        if (!Array.isArray(data.nodes)) throw new Error("Invalid response");
        renderNodes(data.nodes);
        message.textContent = "Node data loaded.";
    } catch {
        rows.replaceChildren();
        message.textContent = "Unable to load node data.";
    }
}

async function refreshSummary() {
    summaryMessage.textContent = "Loading summary...";
    try {
        const response = await fetch("/api/summary", {cache: "no-store"});
        if (!response.ok) throw new Error("API request failed");
        const data = await response.json();
        if (!summaryCounts.every(([key]) => Number.isInteger(data[key]) && data[key] >= 0)) {
            throw new Error("Invalid summary response");
        }
        for (const [key, count] of summaryCounts) {
            count.textContent = String(data[key]);
        }
        summaryMessage.textContent = "";
    } catch {
        for (const [, count] of summaryCounts) {
            count.textContent = "—";
        }
        summaryMessage.textContent = "Unable to load node summary.";
    }
}

async function refreshDashboard() {
    refresh.disabled = true;
    try {
        await Promise.all([refreshNodes(), refreshSummary()]);
    } finally {
        refresh.disabled = false;
    }
}

refresh.addEventListener("click", refreshDashboard);
refreshDashboard();

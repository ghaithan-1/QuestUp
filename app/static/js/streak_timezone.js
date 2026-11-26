const streakStatus = document.getElementById("streak-setup-status");
const streakUrl = document.currentScript.dataset.streakUrl;
let streakReady = false;
const streakSetup = (async () => {
    try {
        const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
        if (!timezone) {
            throw new Error("Browser timezone unavailable.");
        }
        const response = await fetch(streakUrl, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": document.querySelector('meta[name="csrf-token"]').content,
            },
            body: JSON.stringify({ timezone }),
        });
        if (!response.ok) {
            throw new Error(`Timezone setup failed (${response.status}).`);
        }
        const streak = await response.json();
        const count = document.querySelector("[data-streak-count]");
        const hint = document.querySelector("[data-streak-hint]");
        if (count) count.textContent = streak.count;
        if (hint) hint.textContent = `${streak.status} · ${streak.timezone}`;
        streakReady = true;
        return true;
    } catch (error) {
        console.error(error);
        streakStatus.textContent = "Could not start streak tracking. Reload this page and try again.";
        return false;
    }
})();

document.querySelectorAll("form").forEach((form) => {
    if (form.action.endsWith("/logout")) return;
    form.addEventListener("submit", async (event) => {
        if (streakReady) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        const submitter = event.submitter;
        if (await streakSetup) form.requestSubmit(submitter);
    }, true);
});

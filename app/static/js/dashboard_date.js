function localDate() {
    const now = new Date();
    return [
        now.getFullYear(),
        String(now.getMonth() + 1).padStart(2, "0"),
        String(now.getDate()).padStart(2, "0"),
    ].join("-");
}

function updateDashboardDate() {
    const date = localDate();
    const url = new URL(window.location.href);
    if (url.searchParams.get("date") !== date) {
        url.searchParams.set("date", date);
        window.location.replace(url);
    }
}

document.querySelectorAll("[data-complete-task]").forEach((form) => {
    form.addEventListener("submit", (event) => {
        if (form.elements.date.value !== localDate()) {
            event.preventDefault();
            updateDashboardDate();
        }
    });
});

updateDashboardDate();
setInterval(updateDashboardDate, 60000);
document.addEventListener("visibilitychange", updateDashboardDate);

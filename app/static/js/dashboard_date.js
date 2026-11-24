function updateDashboardDate() {
    const now = new Date();
    const date = [
        now.getFullYear(),
        String(now.getMonth() + 1).padStart(2, "0"),
        String(now.getDate()).padStart(2, "0"),
    ].join("-");
    const url = new URL(window.location.href);
    if (url.searchParams.get("date") !== date) {
        url.searchParams.set("date", date);
        window.location.replace(url);
    }
}

updateDashboardDate();
setInterval(updateDashboardDate, 60000);
document.addEventListener("visibilitychange", updateDashboardDate);

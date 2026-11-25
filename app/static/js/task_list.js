document.querySelectorAll("[data-subtask-completion]").forEach((form) => {
    form.addEventListener("submit", () => {
        const now = new Date();
        form.elements.date.value = [
            now.getFullYear(),
            String(now.getMonth() + 1).padStart(2, "0"),
            String(now.getDate()).padStart(2, "0"),
        ].join("-");
    });
});

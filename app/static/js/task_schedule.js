document.querySelectorAll("[data-task-schedule]").forEach((schedule) => {
    const recurring = schedule.querySelector('[name="is_recurring"]');
    const dueDate = schedule.querySelector("[data-due-date]");
    const repeat = schedule.querySelector("[data-recurrence]");
    const frequency = schedule.querySelector('[name="recurrence"]');
    const start = schedule.querySelector("[data-recurrence-start]");
    const startInput = start.querySelector("input");
    const weekdays = schedule.querySelector("[data-weekdays]");

    function updateSchedule() {
        const isRecurring = recurring.checked;
        const useWeekdays = isRecurring && frequency.value === "weekdays";
        const useStart = isRecurring && ["weekly", "monthly"].includes(frequency.value);
        dueDate.hidden = isRecurring;
        dueDate.querySelector("input").disabled = isRecurring;
        repeat.hidden = !isRecurring;
        frequency.disabled = !isRecurring;
        start.hidden = !useStart;
        startInput.disabled = !useStart;
        startInput.required = useStart;
        weekdays.hidden = !useWeekdays;
        weekdays.disabled = !useWeekdays;
    }

    recurring.addEventListener("change", updateSchedule);
    frequency.addEventListener("change", updateSchedule);
    updateSchedule();
});

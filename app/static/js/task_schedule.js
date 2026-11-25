document.querySelectorAll("[data-task-schedule]").forEach((schedule) => {
    const recurring = schedule.querySelector('[name="is_recurring"]');
    const dueDate = schedule.querySelector("[data-due-date]");
    const repeat = schedule.querySelector("[data-recurrence]");
    const frequency = schedule.querySelector('[name="recurrence"]');
    const start = schedule.querySelector("[data-recurrence-start]");
    const startInput = start.querySelector("input");
    const weekdays = schedule.querySelector("[data-weekdays]");
    const form = schedule.closest("form");
    const taskType = form.querySelector('[name="task_type"]');
    const parentChoice = form.querySelector("[data-parent-choice]");
    const parent = parentChoice.querySelector("select");
    const recurringControl = schedule.querySelector("[data-recurring-control]");

    function updateSchedule() {
        const isGoal = taskType.value === "long";
        const isRecurring = recurring.checked && !isGoal;
        const useWeekdays = isRecurring && frequency.value === "weekdays";
        const useStart = isRecurring && ["weekly", "monthly"].includes(frequency.value);
        parentChoice.hidden = isGoal;
        parent.disabled = isGoal;
        recurringControl.hidden = isGoal;
        recurring.disabled = isGoal;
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
    taskType.addEventListener("change", updateSchedule);
    updateSchedule();
});

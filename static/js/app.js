document.addEventListener("DOMContentLoaded", function () {

    // Enable Bootstrap tooltips
    document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(function (element) {
        new bootstrap.Tooltip(element);
    });

    // Enable Bootstrap popovers
    document.querySelectorAll('[data-bs-toggle="popover"]').forEach(function (element) {
        new bootstrap.Popover(element);
    });

    // Confirm forms marked with data-confirm
    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            const message = form.getAttribute("data-confirm");

            if (message && !window.confirm(message)) {
                event.preventDefault();
            }
        });
    });

    // Toggle password visibility for inputs marked data-toggle-password
    document.querySelectorAll("[data-toggle-password]").forEach(function (button) {
        button.addEventListener("click", function () {
            const input = document.querySelector(button.getAttribute("data-toggle-password"));

            if (input) {
                input.type = input.type === "password" ? "text" : "password";
                button.textContent = input.type === "password" ? "Show" : "Hide";
            }
        });
    });

    // Add the current year to elements marked with data-current-year
    document.querySelectorAll("[data-current-year]").forEach(function (element) {
        element.textContent = new Date().getFullYear();
    });

    console.log("Traffic Accident Analysis JavaScript loaded successfully.");
});

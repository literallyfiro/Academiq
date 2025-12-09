document.getElementById("registerForm").addEventListener("submit", async (e) => {
    e.preventDefault();

    const username = document.getElementById("username").value;
    const email = document.getElementById("email").value;
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirmPassword").value;
    const alertContainer = document.getElementById("alertContainer");

    const registerForm = document.getElementById("registerForm");

    // Clear previous alerts
    alertContainer.innerHTML = '';

    if (password !== confirmPassword) {
        showAlert(alertContainer, "Passwords do not match", "danger");
        return;
    }

    try {
        const response = await api.auth.register(username, email, password);

        if (response.success) {
            registerForm.style.display = 'none';

            showAlert(
                alertContainer,
                "Registration submitted successfully! You will receive an email if your account has been approved.",
                "success",
            );

            registerForm.reset();
        }
    } catch (error) {
        showAlert(alertContainer, error.message, "danger");
    }
});
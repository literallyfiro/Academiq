document.getElementById("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();

    const email = document.getElementById("email").value;
    const password = document.getElementById("password").value;
    const alertContainer = document.getElementById("alertContainer");

    try {
        const response = await api.auth.login(email, password);

        if (response.success) {
            localStorage.setItem("access_token", response.data.access_token);
            localStorage.setItem("refresh_token", response.data.refresh_token);
            window.location.href = DASHBOARD_URL;
        }
    } catch (error) {
        showAlert(alertContainer, error.message, "danger");
    }
});
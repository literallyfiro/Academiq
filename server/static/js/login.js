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

      const userResponse = await api.auth.getCurrentUser();
      localStorage.setItem("user", JSON.stringify(userResponse.data));

      window.location.href = "{{ url_for('dashboard') }}";
    }
  } catch (error) {
    showAlert(alertContainer, error.message, "danger");
  }
});

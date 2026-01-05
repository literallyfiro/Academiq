document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('logoutButton').addEventListener('click', () => {
        api.auth.logout()
            .then(() => {
                window.location.href = '/';
            })
            .catch((error) => {
                console.error('Logout failed:', error);
            });
    });
});

document.getElementById('createTestForm').addEventListener('submit', async (e) => {
    e.preventDefault();

    const title = document.getElementById('modalTestTitle').value;
    const description = document.getElementById('modalTestDescription').value;
    const submitBtn = document.getElementById('confirmCreateBtn');
    const alertContainer = document.getElementById('modalAlertContainer');

    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Creating...`;

    try {
        const response = await api.tests.createTest(title, description)

        console.log(response)

        if (response.success) {
            const modalElement = document.getElementById('createTestModal');
            const modalInstance = bootstrap.Modal.getInstance(modalElement);
            modalInstance.hide();

            window.location.href = `/tests/${response.data.id}/manage`;
        } else {
            showError(response.message || "Failed to create test");
        }
    } catch (error) {
        showError(error.message || "An unexpected error occurred");
    }

    function showError(message) {
        alertContainer.innerHTML = `
            <div class="alert alert-danger mt-3 mb-0 py-2 small">
                <i class="bi bi-exclamation-triangle-fill me-2"></i>${message}
            </div>`;
        submitBtn.disabled = false;
        submitBtn.innerHTML = "Create Test";
    }
});
document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('logoutButton').addEventListener('click', () => {
        // Clear tokens and cached user data
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');

        api.auth.logout()
            .then(() => {
                window.location.href = LOGIN_URL;
            })
            .catch(err => {
                console.error('Error during logout:', err);
            });
    });
});
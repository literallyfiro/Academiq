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
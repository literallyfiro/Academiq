const AVAILABLE_ROLES = ['USER', 'ADMIN', 'TEST_MANAGER'];

document.addEventListener('DOMContentLoaded', async function () {
    await fetchRegistrationRequests();
    await loadUsers();
});

async function fetchRegistrationRequests() {
    const tableBody = document.getElementById('requestsTableBody');
    const alertContainer = document.getElementById('alertContainer');

    try {
        const result = await api.admin.getRegistrationRequests();

        if (result.data.length === 0) {
            tableBody.innerHTML = '<tr><td colspan="4" class="text-center p-4 text-muted">No pending requests found.</td></tr>';
            return;
        }

        renderTable(result.data);
    } catch (error) {
        showAlert(alertContainer, 'Error loading requests. Please try again later.', 'danger');
    }
}

async function loadUsers() {
    const alertContainer = document.getElementById('alertContainer');
    try {
        const result = await api.admin.getAllUsers();
        renderUsersTable(result.data);
    } catch (error) {
        showAlert(alertContainer, 'Error loading users. Please try again later.', 'danger');
    }
}

function renderTable(requests) {
    const tableBody = document.getElementById('requestsTableBody');
    tableBody.innerHTML = ''; // Clear the spinner
    requests.forEach(req => {
        const row = `
            <tr>
                <td><strong>${req.username}</strong></td>
                <td>${req.email}</td>
                <td>${new Date(req.created_at).toLocaleDateString()}</td>
                <td class="text-center">
                    <button class="btn btn-sm btn-success me-2" onclick="processRequest('${req.id}', 'approve')">Approve</button>
                    <button class="btn btn-sm btn-outline-danger" onclick="processRequest('${req.id}', 'reject')">Reject</button>
                </td>
            </tr>
        `;
        tableBody.insertAdjacentHTML('beforeend', row);
    });
}

function renderUsersTable(requests) {
    const tableBody = document.getElementById('usersTableBody');
    tableBody.innerHTML = ''; // Clear the spinner
    requests.forEach(req => {
        const row = `
            <tr>
                <td><strong>${req.username}</strong></td>
                <td>${req.email}</td>
                <td>${req.role}</td>
                <td class="text-center">
                    <button class="btn btn-sm btn-success me-2" onclick="showChangeUserModal('${req.id}')">Change role</button>
                </td>
            </tr>
        `;
        tableBody.insertAdjacentHTML('beforeend', row);
    });
}

function showChangeUserModal(userId) {
    const changeUserModal = new bootstrap.Modal(document.getElementById('createUserRoleModal'));
    const form = document.getElementById('createUserRoleModalForm');
    const roleSelect = document.getElementById('modalUserRoleSelect');
    const alertContainer = document.getElementById('alertContainer');

    form.reset();
    changeUserModal.show();

    form.onsubmit = async function (event) {
        event.preventDefault();
        const selectedRole = roleSelect.value.toUpperCase();

        if (!AVAILABLE_ROLES.includes(selectedRole)) {
            showAlert(alertContainer, 'Invalid role selected.', 'danger');
            return;
        }

        try {
            const result = await api.admin.updateUserRole(userId, selectedRole);
            if (result.success) {
                await loadUsers(); // Refresh the users table
                changeUserModal.hide();
                showAlert(alertContainer, "User role updated successfully", 'success');
            } else {
                showAlert(alertContainer, result.message, 'danger');
            }
        } catch (error) {
            console.error('Error:', error);
            showAlert(alertContainer, 'Failed to update user role. Please try again later.', 'danger');
        }
    };
}


async function processRequest(userId, action) {
    const alertContainer = document.getElementById('alertContainer');

    if (!confirm(`Are you sure you want to ${action} this request?`)) {
        return;
    }

    try {

        let result;
        if (action === 'approve') {
            result = await api.admin.approveRegistrationRequest(userId);
        } else if (action === 'reject') {
            result = await api.admin.rejectRegistrationRequest(userId);
        } else {
            showAlert(alertContainer, 'Invalid action. Valid actions are "approve" or "reject".', 'danger');
            return;
        }

        if (result.success) {
            alertContainer.innerHTML = `
                <div class="alert alert-success alert-dismissible fade show" role="alert">
                    Request ${action}d successfully.
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>`;
            await fetchRegistrationRequests(); // Refresh the table
        } else {
            showAlert(alertContainer, result.message, 'danger');
        }
    } catch (error) {
        console.error('Error:', error);
        showAlert(alertContainer, `Failed to ${action} request. Please try again later.`, 'danger');
    }
}
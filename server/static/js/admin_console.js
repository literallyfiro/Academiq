document.addEventListener('DOMContentLoaded', function() {
    fetchRegistrationRequests();
});

async function fetchRegistrationRequests() {
    const tableBody = document.getElementById('requestsTableBody');
    const alertContainer = document.getElementById('alertContainer');

    try {
        const response = await fetch('/api/registration-requests');
        const result = await response.json();

        if (result.success && result.data.length > 0) {
            renderTable(result.data);
        } else if (result.data.length === 0) {
            tableBody.innerHTML = '<tr><td colspan="4" class="text-center p-4 text-muted">No pending requests found.</td></tr>';
        } else {
            throw new Error('Failed to load data');
        }
    } catch (error) {
        console.error('Error:', error);
        alertContainer.innerHTML = `
            <div class="alert alert-danger alert-dismissible fade show" role="alert">
                Error loading requests. Please try again later.
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>`;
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

async function processRequest(userId, action) {
    const alertContainer = document.getElementById('alertContainer');

    if (!confirm(`Are you sure you want to ${action} this request?`)) {
        return;
    }

    try {
        const response = await fetch(`/api/registration-requests/${userId}/${action}`, {
            method: 'POST',
        });
        const result = await response.json();

        if (result.success) {
            alertContainer.innerHTML = `
                <div class="alert alert-success alert-dismissible fade show" role="alert">
                    Request ${action}d successfully.
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>`;
            await fetchRegistrationRequests(); // Refresh the table
        } else {
            throw new Error('Action failed');
        }
    } catch (error) {
        console.error('Error:', error);
        alertContainer.innerHTML = `
            <div class="alert alert-danger alert-dismissible fade show" role="alert">
                Failed to ${action} request. Please try again later.
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>`;
    }
}
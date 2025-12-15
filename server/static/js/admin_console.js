let allRequests = [];
const requestsTableBody = document.getElementById('requestsTableBody');
const alertContainer = document.getElementById('alertContainer');

function renderRequests(requestsToRender) {
    requestsTableBody.innerHTML = ''; // Clear existing rows

    if (requestsToRender.length === 0) {
        requestsTableBody.innerHTML = `
                <tr>
                    <td colspan="4" class="text-center p-4">
                        <i class="bi bi-check-circle-fill text-success fs-3"></i>
                        <p class="mt-2 mb-0 fw-semibold">No pending registration requests found.</p>
                    </td>
                </tr>`;
        return;
    }

    requestsToRender.forEach(request => {
        const row = requestsTableBody.insertRow();
        row.setAttribute('data-user-id', request.id);
        row.innerHTML = `
                <td>${request.username}</td>
                <td><a href="mailto:${request.email}">${request.email}</a></td>
                <td>${new Date(request.created_at).toLocaleString()}</td>
                <td class="text-center">
                    <button class="btn btn-sm btn-success me-2 fw-semibold action-btn" data-action="approve" data-id="${request.id}">
                        <i class="bi bi-check-circle me-1"></i> Approve
                    </button>
                    <button class="btn btn-sm btn-danger action-btn" data-action="reject" data-id="${request.id}">
                        <i class="bi bi-x-circle me-1"></i> Reject
                    </button>
                </td>
            `;
    });
}

document.getElementById('searchRequests').addEventListener('keyup', (e) => {
    const query = e.target.value.toLowerCase();
    const filteredRequests = allRequests.filter(req =>
        req.username.toLowerCase().includes(query) ||
        req.email.toLowerCase().includes(query)
    );
    renderRequests(filteredRequests);
});

async function fetchRequests() {
    requestsTableBody.innerHTML = `
            <tr>
                <td colspan="4" class="text-center p-4">
                    <div class="spinner-border text-primary" role="status"></div>
                    <p class="mt-2 text-muted">Loading pending requests...</p>
                </td>
            </tr>`;

    try {
        const response = await api.admin.getRegistrationRequests()
        allRequests = response.data;
        renderRequests(allRequests);
    } catch (error) {
        showAlert(alertContainer, `Error loading requests: ${error.message}`, "danger");
        requestsTableBody.innerHTML = `<tr><td colspan="4" class="text-center p-4 text-danger fw-semibold">Failed to load data.</td></tr>`;
    }
}

async function handleAction(userId, action) {
    const username = allRequests.find(req => req.id === userId)?.username || userId;

    const ACTIONS = {
        approve: {
            call: id => api.admin.approveRegistrationRequest(id),
            successMsg: username => `Request for ${username} was successfully approved.`,
            failPrefix: 'approve'
        },
        reject: {
            call: id => api.admin.rejectRegistrationRequest(id),
            successMsg: username => `Request for ${username} was successfully rejected.`,
            failPrefix: 'reject'
        }
    };
    const entry = ACTIONS[action];

    if (!entry) {
        showAlert(alertContainer, `Unknown action: ${action}`, "danger");
        return;
    }

    try {
        const response = await entry.call(userId);

        if (response && response.success) {
            allRequests = allRequests.filter(req => req.id !== userId);
            renderRequests(allRequests);
            showAlert(alertContainer, entry.successMsg(username), "success");
            return;
        }
        const serverError = response?.error || response?.message || 'Unknown error';
        showAlert(alertContainer, `Failed to ${entry.failPrefix} request: ${serverError}`, "danger");
    } catch (error) {
        showAlert(alertContainer, `Failed to ${entry.failPrefix} request: ${error.message}`, "danger");
    }
}

requestsTableBody.addEventListener('click', (e) => {
    const targetButton = e.target.closest('.action-btn');
    if (targetButton) {
        const userId = targetButton.dataset.id;
        const action = targetButton.dataset.action;

        if (confirm(`Are you sure you want to ${action} this request?`)) {
            handleAction(userId, action)
                .catch(err => {
                    showAlert(alertContainer, `Error processing request: ${err.message}`, "danger");
                });
        }
    }
});

document.addEventListener('DOMContentLoaded', fetchRequests);
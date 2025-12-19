let currentTestData = null;
let currentTab = 'settings';
let assignedUsersCache = null;

let tabContent = document.getElementById('tabContent');
let saveFooter = document.getElementById('saveFooter');
let saveBtn = document.getElementById('saveChangesBtn');
let statusBadge = document.getElementById('statusBadge');
let publishBtn = document.getElementById('publishBtn');
let displayTitle = document.getElementById('displayTitle');
let deleteBtn = document.getElementById('deleteTestBtn');

document.addEventListener('DOMContentLoaded', async () => {
    await fetchTestData();
    renderTab('settings');

    // Tab Switching
    document.querySelectorAll('#editorTabs button').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelector('#editorTabs .active').classList.remove('active');
            btn.classList.add('active');
            renderTab(btn.dataset.tab);
        });
    });
});

async function fetchTestData() {
    try {
        const response = await api.tests.getTest(TEST_ID);
        if (!response.success) {
            alert("Failed to load test: " + (response.message || "Unknown error."));
            return;
        }
        currentTestData = response.data;
        updateStatusUI();
    } catch (error) {
        alert("Failed to load test: " + error.message);
    }
}

function updateStatusUI() {
    displayTitle.textContent = currentTestData.title;
    const isPublished = currentTestData.status === 'PUBLISHED';
    statusBadge.textContent = currentTestData.status;
    statusBadge.className = `badge rounded-pill bg-${isPublished ? 'success' : 'warning'}`;
    publishBtn.disabled = isPublished;
}

function renderTab(tabName) {
    currentTab = tabName;
    saveFooter.classList.add('d-none');

    switch (tabName) {
        case 'settings':
            renderSettings();
            break;
        case 'question':
            renderQuestionEditor();
            break;
        case 'assignments':
            fetchAssignments();
            break;
    }
}

function renderSettings() {
    saveFooter.classList.remove('d-none');
    const s = currentTestData.settings;
    tabContent.innerHTML = `
        <h4 class="fw-bold mb-4">Test Settings</h4>
        <div class="row g-3">
            <div class="col-md-6">
                <label class="form-label fw-semibold">Total Time <span class="text-danger">*</span></label>
                <input type="number" class="form-control" id="set_tot_time" value="${s.total_time_seconds}" min="0" max="100">
            </div>
            <div class="col-12 mt-4">
                <div class="form-check form-switch">
                    <input class="form-check-input" type="checkbox" id="set_fullscreen" ${s.enforce_fullscreen ? 'checked' : ''}>
                    <label class="form-check-label fw-semibold">Enforce Fullscreen</label>
                </div>
            </div>
        </div>
    `;
}

function renderQuestionEditor() {
    saveFooter.classList.remove('d-none');
    const q = currentTestData.question || {};
    tabContent.innerHTML = `
        <h4 class="fw-bold mb-4">Editor</h4>
        <div class="mb-3">
            <label class="form-label fw-semibold">Problem Description <span class="text-danger">*</span></label>
            <textarea class="form-control" id="q_text" rows="4">${q.text || ''}</textarea>
        </div>
        <div class="mb-3">
            <label class="form-label fw-semibold">Starter Code</label>
            <textarea class="form-control font-monospace" id="q_starter" rows="6">${q.starter_code || ''}</textarea>
        </div>
        <div class="row g-3">
            <div class="col-md-6">
                <label class="form-label fw-semibold">Expected Output</label>
                <input type="text" class="form-control" id="q_expected" value="${q.expected_output || ''}">
            </div>
            <div class="col-md-3">
                <label class="form-label fw-semibold">Time Limit (ms)</label>
                <input type="number" class="form-control" id="q_time" value="${q.time_limit_ms || 2000}">
            </div>
        </div>
    `;
}

function fetchAssignments() {
    tabContent.innerHTML = `
        <h4 class="fw-bold mb-4">User Access Management</h4>
        <div class="input-group mb-4 shadow-sm">
            <input type="email" class="form-control" id="userEmailInput" placeholder="Enter user email to assign...">
            <button class="btn btn-primary px-4" id="assignBtn">Assign User</button>
        </div>
        <div id="userList" class="mt-3">
            <p class="text-muted text-center">Loading assigned users...</p>
        </div>
    `;

    document.getElementById('assignBtn').addEventListener('click', handleAssign);

    if (assignedUsersCache) {
        // use cached data instead of fetching again and again
        renderAssignments(assignedUsersCache);
        return
    }
    api.tests.getAssignedUsers(TEST_ID).then(resp => {
        let users = resp.data;

        if (users.length === 0) {
            document.getElementById('userList').innerHTML = '<p class="text-muted text-center">No users assigned yet.</p>';
            return;
        }

        assignedUsersCache = users;
        renderAssignments(users);
    }).catch(e => {
        document.getElementById('userList').innerHTML = `<p class="text-danger text-center">Error loading users: ${e.message}</p>`;
    });
}

function renderAssignments(users) {
    const userList = document.getElementById('userList');
    userList.innerHTML = '<ul class="list-group"></ul>';

    if (users.length === 0) {
        userList.innerHTML = '<p class="text-muted text-center">No users assigned yet.</p>';
        return;
    }

    const ul = userList.querySelector('ul');
    users.forEach(user => {
        const li = document.createElement('li');
        li.className = 'list-group-item d-flex justify-content-between align-items-center';
        li.textContent = user.email || user.username || '(unknown)';

        const btnWrap = document.createElement('div');

        const unassignBtn = document.createElement('button');
        unassignBtn.className = 'btn btn-sm btn-danger me-2';
        unassignBtn.textContent = 'Unassign';
        unassignBtn.addEventListener('click', async () => {
            if (!confirm(`Unassign ${user.email || user.username}?`)) return;
            try {
                await api.tests.unassignUser(TEST_ID, user.email || user.id);
                alert("User unassigned!");
                fetchAssignments(); // refresh list
            } catch (e) {
                alert(e.message);
            }
        });

        btnWrap.appendChild(unassignBtn);
        li.appendChild(btnWrap);
        ul.appendChild(li);
    });
}

function invalidateAssignmentsCache() {
    assignedUsersCache = null;
}


saveBtn.addEventListener('click', async () => {
    saveBtn.disabled = true;
    try {
        if (currentTab === 'settings') {
            const maxAttempts = document.getElementById('set_tot_time').value;
            if (maxAttempts <= 0) {
                alert("Max Attempts must be greater than 0.");
                return;
            }
            const payload = {
                settings: {
                    total_time_seconds: document.getElementById('set_tot_time').value,
                    enforce_fullscreen: document.getElementById('set_fullscreen').checked,
                }
            };
            await api.tests.updateTestSettings(TEST_ID, payload);
        } else if (currentTab === 'question') {
            if (!document.getElementById('q_text').value.trim()) {
                alert("Problem Description cannot be empty.");
                return;
            }

            const payload = {
                text: document.getElementById('q_text').value,
                starter_code: document.getElementById('q_starter').value,
                expected_output: document.getElementById('q_expected').value,
                time_limit_ms: document.getElementById('q_time').value
            };
            await api.tests.updateTestQuestion(TEST_ID, payload);
        }
        alert("Changes saved successfully!");
        await fetchTestData();
    } catch (e) {
        alert("Error saving: " + e.message);
    } finally {
        saveBtn.disabled = false;
    }
});

publishBtn.addEventListener('click', async () => {
    if (!confirm("Once published, settings cannot be modified. Continue?")) return;
    try {
        await api.tests.publishTest(TEST_ID);
        await fetchTestData();
        renderTab(currentTab);
    } catch (e) {
        alert(e.message);
    }
});
deleteBtn.addEventListener('click', async () => {
    if (!confirm("Are you sure you want to delete this test? This action cannot be undone.")) return;
    try {
        await api.tests.deleteTest(TEST_ID);
        alert("Test deleted.");
        window.location.href = '/dashboard';
    } catch (e) {
        alert("Error deleting test: " + e.message);
    }
});

async function handleAssign() {
    const email = document.getElementById('userEmailInput').value;
    try {
        await api.tests.assignUser(TEST_ID, email);
        alert("User assigned!");
        document.getElementById('userEmailInput').value = '';
        invalidateAssignmentsCache();
        fetchAssignments();
    } catch (e) {
        alert(e.message);
    }
}
const assignBtn = document.getElementById('assignBtn');
const publishBtn = document.getElementById('publishBtn');
const deleteBtn = document.getElementById('deleteTestBtn');
const saveBtn = document.getElementById('saveChangesBtn');

document.addEventListener('DOMContentLoaded', async function () {
    await loadAssignments();

    assignBtn.addEventListener('click', handleAssign);

    if (saveBtn !== null) {
        saveBtn.addEventListener('click', async () => {
            if (!document.getElementById('q_text').value.trim()) {
                alert("Problem description is required");
                return;
            }

            saveBtn.disabled = true;

            const duration_seconds = document.getElementById('q_test_duration').value * 60;

            try {
                await api.tests.updateTestQuestion(TEST_ID, {
                    text: document.getElementById('q_text').value,
                    language: document.getElementById('q_language').value,
                    starter_code: document.getElementById('q_starter').value,
                    expected_output: document.getElementById('q_expected').value,
                    time_limit_ms: document.getElementById('q_time').value,
                    memory_limit_mb: document.getElementById('q_memory').value,
                    total_time_seconds: duration_seconds
                });

                location.reload();
            } catch (e) {
                alert("Error: " + e.message);
            } finally {
                saveBtn.disabled = false;
            }
        });
    }

    if (publishBtn !== null) {
        publishBtn.addEventListener('click', async () => {
            if (!confirm("Once published, the test cannot be modified anymore. Continue?")) return;
            try {
                await api.tests.publishTest(TEST_ID);
                location.reload();
            } catch (e) {
                alert(e.message);
            }
        });

    }

    if (publishBtn !== null) {
        deleteBtn.addEventListener('click', async () => {
            if (!confirm("Delete this test permanently? This cannot be undone.")) return;
            try {
                await api.tests.deleteTest(TEST_ID);
                window.location.href = '/dashboard';
            } catch (e) {
                alert("Error: " + e.message);
            }
        });
    }

    assignBtn.addEventListener('click', handleAssign);
});

async function loadAssignments() {
    const userList = document.getElementById('userList');

    try {
        const resp = await api.tests.getAssignedUsers(TEST_ID);

        if (resp.data.length === 0) {
            userList.innerHTML = '<p class="text-muted text-center mb-0">No users assigned yet</p>';
            return;
        }

        userList.innerHTML = `
            <ul class="list-group">
                ${resp.data.map(user => `
                    <li class="list-group-item d-flex justify-content-between align-items-center">
                        <span>
                            <i class="bi bi-person-circle me-2 text-muted"></i>
                            ${user.email || user.username || '(unknown)'}
                        </span>
                        <button class="btn btn-sm btn-outline-danger"
                            onclick="handleUnassign('${user.email || user.id}', '${user.email || user.username}')">
                            <i class="bi bi-x-lg"></i>
                        </button>
                    </li>
                `).join('')}
            </ul>
        `;
    } catch (e) {
        userList.innerHTML = `<p class="text-danger text-center mb-0">Error: ${e.message}</p>`;
    }
}

async function handleUnassign(userId, userName) {
    if (!confirm(`Remove access for ${userName}?`)) return;

    try {
        await api.tests.unassignUser(TEST_ID, userId);
        await loadAssignments();
    } catch (e) {
        alert(e.message);
    }
}

async function handleAssign() {
    const email = document.getElementById('userEmailInput').value.trim();
    if (!email) return;

    try {
        await api.tests.assignUser(TEST_ID, email);
        document.getElementById('userEmailInput').value = '';
        await loadAssignments();
    } catch (e) {
        alert(e.message);
    }
}
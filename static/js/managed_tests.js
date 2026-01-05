async function loadManagedTests() {
    const alertContainer = document.getElementById('alertContainer');
    const container = document.getElementById('test-list-container');
    if (!container) return;

    try {
        const response = await api.tests.getManagedTests();
        if (!response.success) {
            showAlert(alertContainer, 'Error loading tests. Please try again later.', 'danger');
            return;
        }

        const tests = response.data;

        if (!tests || tests.length === 0) {
            container.innerHTML = `
                <div class="col-12">
                    <div class="card border-dashed bg-light rounded-4 p-5 text-center">
                        <div class="card-body">
                            <i class="bi bi-journal-x display-3 text-muted"></i>
                            <h5 class="mt-3 fw-bold">No tests created yet</h5>
                            <p class="text-muted">Click the "Create New Test" button in the top bar to get started.</p>
                        </div>
                    </div>
                </div>`;
            return;
        }

        container.innerHTML = tests.map(test => {
            const isPublished = test.status === 'PUBLISHED';
            const badgeClass = isPublished ? 'bg-success' : 'bg-warning text-dark';

            return `
            <div class="col-md-6 col-xl-4">
                <div class="card h-100 border-0 shadow-sm rounded-4 test-card">
                    <div class="card-body p-4">
                        <div class="d-flex justify-content-between align-items-start mb-3">
                            <span class="badge rounded-pill ${badgeClass} fw-bold">
                                ${test.status}
                            </span>
                            <small class="text-muted fw-medium">
                                <i class="bi bi-calendar3 me-1"></i>${new Date(test.created_at).toLocaleDateString()}
                            </small>
                        </div>
                        <h5 class="card-title fw-bold text-dark mb-2">${test.title}</h5>
                        <p class="card-text text-muted small mb-0" style="display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;">
                            ${test.description || 'No description provided.'}
                        </p>
                    </div>
                    <div class="card-footer bg-transparent border-0 p-4 pt-0">
                        <hr class="mt-0 mb-3 opacity-10">
                        <a href="/tests/${test.id}/manage" class="btn btn-primary w-100 fw-bold rounded-3">
                            <i class="bi bi-sliders me-2"></i>Manage Test
                        </a>
                    </div>
                </div>
            </div>`;
        }).join('');

    } catch (error) {
        console.error("Error loading tests:", error);
        container.innerHTML = `
            <div class="col-12">
                <div class="alert alert-danger rounded-4 p-4" role="alert">
                    <i class="bi bi-exclamation-octagon-fill me-2"></i>
                    <strong>Error:</strong> Could not load your tests. Please try again later.
                </div>
            </div>`;
    }
}

document.addEventListener('DOMContentLoaded', loadManagedTests);
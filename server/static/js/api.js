const api = {
    async request(endpoint, options = {}) {

        const headers = {
            "Content-Type": "application/json",
            ...options.headers,
        };

        const response = await fetch(`${endpoint}`, {
            ...options,
            headers,
            credentials: options.credentials ?? 'same-origin',
        });

        let data;
        const contentType = response.headers.get('content-type') || '';
        if (contentType.includes('application/json')) {
            data = await response.json();
        } else {
            data = await response.text();
        }

        if (!response.ok) {
            throw new Error(data.message || "Request failed");
        }

        return data;
    },

    auth: {
        async logout() {
            await api.request("/logout", {
                method: "POST",
            });
        },
    },

    admin: {
        async getRegistrationRequests() {
            return api.request("/registration-requests");
        },

        async approveRegistrationRequest(userId) {
            return api.request(`/registration-requests/${userId}/approve`, {
                method: "POST",
            });
        },

        async rejectRegistrationRequest(userId) {
            return api.request(`/registration-requests/${userId}/reject`, {
                method: "POST",
            });
        }
    },

    tests: {
        async getTest(testId) {
            return api.request(`/tests-management/${testId}`);
        },

        async createTest(title, description) {
            return api.request("/tests-management/create", {
                method: "POST",
                body: JSON.stringify({title, description}),
            });
        },

        async updateTestSettings(testId, settings) {
            return api.request(`/tests-management/${testId}/settings`, {
                method: "PATCH",
                body: JSON.stringify(settings),
            });
        },

        async publishTest(testId) {
            return api.request(`/tests-management/${testId}/publish`, {
                method: "POST",
            });
        },

        async deleteTest(testId) {
            return api.request(`/tests-management/${testId}`, {
                method: "DELETE",
            });
        },

        async updateTestQuestion(testId, questionData) {
            return api.request(`/tests-management/${testId}/question`, {
                method: "PATCH",
                body: JSON.stringify(questionData),
            });
        },

        async assignUser(testId, userEmail) {
            return api.request(`/tests-management/${testId}/assign`, {
                method: "POST",
                body: JSON.stringify({user_email: userEmail}),
            });
        },

        async unassignUser(testId, userEmail) {
            return api.request(`/tests-management/${testId}/unassign`, {
                method: "POST",
                body: JSON.stringify({user_email: userEmail}),
            });
        },

        async getAssignedUsers(testId) {
            return api.request(`/tests-management/${testId}/assigned-users`);
        }
    }

};

function showAlert(container, message, type, timeout = 20000) {
    // Clear the container before adding a new alert
    container.innerHTML = '';

    const alertElement = document.createElement("div");
    alertElement.classList.add("alert", `alert-${type}`, "alert-dismissible", "fade", "show");
    alertElement.textContent = message;

    const closeButton = document.createElement("button");
    closeButton.type = "button";
    closeButton.classList.add("btn-close");
    closeButton.setAttribute("data-bs-dismiss", "alert");
    closeButton.setAttribute("aria-label", "Close");

    alertElement.appendChild(closeButton);
    container.appendChild(alertElement);

    setTimeout(() => {
        if (container.contains(alertElement)) {
            container.removeChild(alertElement);
        }
    }, timeout);
}

const getCookie = (name) => {
    const match = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    return match ? decodeURIComponent(match.pop()) : null;
};

const api = {
    async request(endpoint, options = {}) {
        const token = getCookie("session")

        const headers = {
            "Content-Type": "application/json",
            ...options.headers,
        };

        if (token && !options.skipAuth) {
            headers["Authorization"] = `Bearer ${token}`;
        }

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

        async getCurrentUser() {
            return api.request("/api/auth/me");
        },
    },

    admin: {
        /**
         * @typedef {Object} RegistrationRequest
         *
         * @property {boolean} success
         * @property {{ id: string, username: string, email: string, created_at: string }} data[]
         */
        async getRegistrationRequests() {
            return api.request("/api/registration-requests");
        },

        async approveRegistrationRequest(userId) {
            return api.request(`/api/registration-requests/${userId}/approve`, {
                method: "POST",
            });
        },

        async rejectRegistrationRequest(userId) {
            return api.request(`/api/registration-requests/${userId}/reject`, {
                method: "POST",
            });
        }
    }
};

function showAlert(container, message, type, timeout = 10000) {
    // Clear the container before adding a new alert
    container.innerHTML = '';

    const alertElement = document.createElement("div");
    alertElement.classList.add("alert", `alert-${type}`);
    alertElement.textContent = message;
    container.appendChild(alertElement);

    setTimeout(() => {
        if (container.contains(alertElement)) {
            container.removeChild(alertElement);
        }
    }, timeout);
}
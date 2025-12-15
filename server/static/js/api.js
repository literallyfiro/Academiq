const api = {
    async request(endpoint, options = {}) {
        const token = localStorage.getItem("access_token");

        const headers = {
            "Content-Type": "application/json",
            ...options.headers,
        };

        if (token && !options.skipAuth) {
            headers["Authorization"] = `Bearer ${token}`;
        }

        const response = await fetch(`/api${endpoint}`, {
            ...options,
            headers,
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.message || "Request failed");
        }

        return data;
    },

    auth: {
        async register(username, email, password) {
            return api.request("/auth/register", {
                method: "POST",
                skipAuth: true,
                body: JSON.stringify({username, email, password}),
            });
        },

        /**
         * @typedef LoginResponse
         * @property {boolean} success
         * @property {{ access_token: string, refresh_token: string }} data
         */
        async login(email, password) {
            return api.request("/auth/login", {
                method: "POST",
                skipAuth: true,
                body: JSON.stringify({email, password}),
            });
        },

        async logout() {
            return api.request("/auth/logout", {
                method: "POST",
            });
        },

        async getCurrentUser() {
            return api.request("/auth/me");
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
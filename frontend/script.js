const API_URL = "https://campuscare-backend-k9xp.onrender.com";

// Switch student login/register tabs
function showStudentLogin() {
    document.getElementById("studentLoginForm").style.display = "block";
    document.getElementById("studentRegisterForm").style.display = "none";

    document.getElementById("loginTab").classList.add("active");
    document.getElementById("registerTab").classList.remove("active");

    document.getElementById("studentMessage").textContent = "";
}

function showStudentRegister() {
    document.getElementById("studentLoginForm").style.display = "none";
    document.getElementById("studentRegisterForm").style.display = "block";

    document.getElementById("registerTab").classList.add("active");
    document.getElementById("loginTab").classList.remove("active");

    document.getElementById("studentMessage").textContent = "";
}

// Display messages
function showMessage(elementId, message, success = false) {
    const element = document.getElementById(elementId);

    if (!element) return;

    element.textContent = message;
    element.style.color = success ? "green" : "red";
}

// API helper
async function apiRequest(endpoint, method = "GET", data = null, token = null) {
    const headers = {
        "Content-Type": "application/json"
    };

    if (token) {
        headers["Authorization"] = `Bearer ${token}`;
    }

    const options = {
        method,
        headers
    };

    if (data) {
        options.body = JSON.stringify(data);
    }

    const response = await fetch(`${API_URL}${endpoint}`, options);

    let result = {};

    try {
        result = await response.json();
    } catch {
        result = {};
    }

    if (!response.ok) {
        throw new Error(result.detail || result.message || "Something went wrong");
    }

    return result;
}

// Student registration
const studentRegisterForm = document.getElementById("studentRegisterForm");

if (studentRegisterForm) {
    studentRegisterForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const password = document.getElementById("registerPassword").value;
        const confirmPassword = document.getElementById("confirmPassword").value;

        if (password !== confirmPassword) {
            showMessage("studentMessage", "Passwords do not match!");
            return;
        }

        if (password.length < 8) {
            showMessage("studentMessage", "Password must contain at least 8 characters.");
            return;
        }

        const studentData = {
            full_name: document.getElementById("studentName").value.trim(),
            roll_number: document.getElementById("studentRoll").value.trim(),
            email: document.getElementById("studentEmail").value.trim(),
            department: document.getElementById("studentDepartment").value,
            year: Number(document.getElementById("studentYear").value),
            password: password
        };

        const button = studentRegisterForm.querySelector("button");
        button.disabled = true;
        button.textContent = "Creating account...";

        try {
            const result = await apiRequest(
                "/auth/register",
                "POST",
                studentData
            );

            showMessage(
                "studentMessage",
                result.message || "Registration successful! Please login.",
                true
            );

            studentRegisterForm.reset();

            setTimeout(() => {
                showStudentLogin();
                document.getElementById("loginRoll").value =
                    studentData.roll_number;
            }, 1200);

        } catch (error) {
            showMessage("studentMessage", error.message);
        } finally {
            button.disabled = false;
            button.textContent = "Create Student Account";
        }
    });
}

// Student login
const studentLoginForm = document.getElementById("studentLoginForm");

if (studentLoginForm) {
    studentLoginForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const identifier = document.getElementById("loginRoll").value.trim();
        const password = document.getElementById("loginPassword").value;

        const button = studentLoginForm.querySelector("button");
        button.disabled = true;
        button.textContent = "Logging in...";

        try {
            const result = await apiRequest(
                "/auth/login",
                "POST",
                { identifier, password }
            );

            const token = result.access_token;

            const user = await apiRequest(
                "/auth/me",
                "GET",
                null,
                token
            );

            if (user.role !== "student") {
                throw new Error("This account is not a student account.");
            }

            localStorage.setItem("campuscare_token", token);
            localStorage.setItem("campuscare_user", JSON.stringify(user));

            window.location.href = "student-dashboard.html";

        } catch (error) {
            showMessage("studentMessage", error.message);
        } finally {
            button.disabled = false;
            button.textContent = "Login to Student Portal";
        }
    });
}

// Teacher / Admin login
const teacherLoginForm = document.getElementById("teacherLoginForm");

if (teacherLoginForm) {
    teacherLoginForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const identifier = document.getElementById("teacherEmail").value.trim();
        const password = document.getElementById("teacherPassword").value;

        const button = teacherLoginForm.querySelector("button");
        button.disabled = true;
        button.textContent = "Verifying access...";

        try {
            const result = await apiRequest(
                "/auth/login",
                "POST",
                { identifier, password }
            );

            const token = result.access_token;

            const user = await apiRequest(
                "/auth/me",
                "GET",
                null,
                token
            );

            if (!["teacher", "admin"].includes(user.role)) {
                throw new Error("Access denied. Staff account required.");
            }

            localStorage.setItem("campuscare_token", token);
            localStorage.setItem("campuscare_user", JSON.stringify(user));

            window.location.href = "teacher-dashboard.html";

        } catch (error) {
            showMessage("teacherMessage", error.message);
        } finally {
            button.disabled = false;
            button.textContent = "Login to Dashboard";
        }
    });
}

// Logout helper for dashboards
function logout() {
    localStorage.removeItem("campuscare_token");
    localStorage.removeItem("campuscare_user");
    window.location.href = "index.html";
}

// Dashboard authentication helper
async function checkAuthentication(requiredRoles = []) {
    const token = localStorage.getItem("campuscare_token");

    if (!token) {
        window.location.href = "index.html";
        return null;
    }

    try {
        const user = await apiRequest("/auth/me", "GET", null, token);

        if (requiredRoles.length && !requiredRoles.includes(user.role)) {
            logout();
            return null;
        }

        localStorage.setItem("campuscare_user", JSON.stringify(user));

        return user;

    } catch (error) {
        logout();
        return null;
    }
}

(function () {
    const form = document.getElementById('fv-register-form');
    if (!form) return;

    const emailInput = document.getElementById('id_email');
    const phoneInput = document.getElementById('id_phone_number');
    const usernameInput = document.getElementById('id_username');
    const passwordInput = document.getElementById('id_password');
    const confirmInput = document.getElementById('id_confirm_password');
    const clientBanner = document.getElementById('fv-client-banner');
    const ruleLen = document.getElementById('rule-len');
    const ruleMix = document.getElementById('rule-mix');
    const ruleMatch = document.getElementById('rule-match');

    form.querySelectorAll('.fv-pw-toggle').forEach(btn => {
        btn.addEventListener('click', () => {
            const target = document.getElementById(btn.dataset.target);
            const show = target.type === 'password';
            target.type = show ? 'text' : 'password';
            btn.textContent = show ? 'Hide' : 'Show';
            btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
        });
    });

    function setFieldError(name, message) {
        const input = document.getElementById('id_' + name);
        const err = document.getElementById('err_' + name);
        const field = input.closest('.fv-auth-field');
        if (message) {
            field.classList.add('has-error');
            input.setAttribute('aria-invalid', 'true');
            err.textContent = message;
            err.hidden = false;
        } else {
            field.classList.remove('has-error');
            input.setAttribute('aria-invalid', 'false');
            err.textContent = '';
            err.hidden = true;
        }
    }

    function updatePasswordRules() {
        const pw = passwordInput.value;
        const cpw = confirmInput.value;
        ruleLen.classList.toggle('is-ok', pw.length >= 8);
        ruleMix.classList.toggle('is-ok', /[A-Za-z]/.test(pw) && /\d/.test(pw));
        ruleMatch.classList.toggle('is-ok', pw.length > 0 && cpw === pw);
    }

    phoneInput.addEventListener('input', () => {
        phoneInput.value = phoneInput.value.replace(/\D/g, '').slice(0, 10);
        setFieldError('phone_number', '');
    });
    emailInput.addEventListener('input', () => setFieldError('email', ''));
    usernameInput.addEventListener('input', () => setFieldError('username', ''));
    passwordInput.addEventListener('input', () => {
        setFieldError('password', '');
        updatePasswordRules();
    });
    confirmInput.addEventListener('input', () => {
        setFieldError('confirm_password', '');
        updatePasswordRules();
    });

    function validateField(name) {
        if (name === 'email') {
            const v = emailInput.value.trim();
            if (!v) return 'Email address is required.';
            if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)) return 'Please enter a valid email address.';
        } else if (name === 'phone_number') {
            const v = phoneInput.value.trim();
            if (!v) return 'Phone number is required.';
            if (!/^\d{10}$/.test(v)) return 'Enter a valid 10-digit phone number (digits only).';
        } else if (name === 'username') {
            const v = usernameInput.value.trim();
            if (!v) return 'Username is required.';
            if (v.length < 3 || v.length > 30) return 'Username must be between 3 and 30 characters.';
            if (!/^[A-Za-z0-9_]+$/.test(v)) return 'Use only letters, numbers, and underscores.';
        } else if (name === 'password') {
            const v = passwordInput.value;
            if (!v) return 'Password is required.';
            if (v.length < 8) return 'Password must be at least 8 characters long.';
            if (!/[A-Za-z]/.test(v) || !/\d/.test(v)) return 'Password must include at least one letter and one number.';
            if (usernameInput.value.trim() && v.toLowerCase() === usernameInput.value.trim().toLowerCase()) {
                return 'Password cannot be the same as your username.';
            }
            if (emailInput.value.trim() && v.toLowerCase() === emailInput.value.trim().toLowerCase()) {
                return 'Password cannot be the same as your email.';
            }
        } else if (name === 'confirm_password') {
            const v = confirmInput.value;
            if (!v) return 'Please confirm your password.';
            if (passwordInput.value && v !== passwordInput.value) return 'Passwords do not match.';
        }
        return '';
    }

    const fieldNames = ['email', 'phone_number', 'username', 'password', 'confirm_password'];
    fieldNames.forEach(name => {
        document.getElementById('id_' + name).addEventListener('blur', () => {
            const msg = validateField(name);
            if (msg) setFieldError(name, msg);
        });
    });

    form.addEventListener('submit', (e) => {
        let errorCount = 0;
        let firstInvalid = null;
        fieldNames.forEach(name => {
            const msg = validateField(name);
            setFieldError(name, msg);
            if (msg) {
                errorCount++;
                if (!firstInvalid) firstInvalid = document.getElementById('id_' + name);
            }
        });
        if (errorCount > 0) {
            e.preventDefault();
            clientBanner.textContent = `Please fix ${errorCount} error${errorCount !== 1 ? 's' : ''} highlighted below.`;
            clientBanner.hidden = false;
            const serverAlerts = document.getElementById('fv-server-alerts');
            if (serverAlerts) serverAlerts.hidden = true;
            firstInvalid.focus();
        } else {
            clientBanner.hidden = true;
        }
    });
})();

const form = document.getElementById('gpters-login-form');
const emailInput = document.getElementById('gpters-login-email');
const passwordInput = document.getElementById('gpters-login-password');
const status = document.getElementById('gpters-auth-status');

const oauthError = new URLSearchParams(window.location.search).get('error');
if (oauthError) {
  status.textContent = oauthError === 'oauth_start'
    ? '카카오 로그인 연결을 시작하지 못했습니다. 잠시 후 다시 시도해 주세요.'
    : '카카오 로그인을 완료하지 못했습니다. 다시 시도해 주세요.';
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || '요청에 실패했습니다.');
  return payload;
}

async function redirectIfAuthenticated() {
  try {
    const session = await api('/api/gpters/session');
    if (session.authenticated) window.location.replace('/');
  } catch (_) {
    status.textContent = '로그인 상태를 확인하지 못했습니다.';
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const submitButton = form.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  status.textContent = 'GPTers에 로그인하는 중입니다...';
  try {
    await api('/api/gpters/login', {
      method: 'POST',
      body: JSON.stringify({
        usernameOrEmail: emailInput.value.trim(),
        password: passwordInput.value,
      }),
    });
    passwordInput.value = '';
    status.textContent = '로그인되었습니다. 대시보드로 이동합니다.';
    window.location.replace('/');
  } catch (error) {
    passwordInput.value = '';
    status.textContent = `로그인 실패: ${error.message}`;
    submitButton.disabled = false;
    passwordInput.focus();
  }
});

redirectIfAuthenticated();

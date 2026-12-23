/* Team 639 登录页交互 */
const TOKEN_KEY = 'token639';
const USER_KEY = 'user639';
const $ = (id) => document.getElementById(id);

const nextUrl = () => {
  const next = new URLSearchParams(location.search).get('next');
  return next && next.startsWith('/') && !next.startsWith('//') ? next : '/';
};

async function existingSession() {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return false;
  try {
    const res = await fetch('/api/auth/me', { headers: { Authorization: `Bearer ${token}` } });
    return res.ok;
  } catch {
    return false;
  }
}

existingSession().then((ok) => {
  if (ok) location.replace(nextUrl());
});

$('toggle-pwd').onclick = () => {
  const input = $('password');
  const show = input.type === 'password';
  input.type = show ? 'text' : 'password';
  $('toggle-pwd').textContent = show ? '隐藏' : '显示';
};

document.querySelectorAll('.demo-account').forEach((btn) => {
  btn.onclick = () => {
    $('username').value = btn.dataset.user;
    $('password').value = btn.dataset.pwd;
    $('login-msg').textContent = '';
    $('login-msg').className = 'login-msg';
  };
});

$('login-form').onsubmit = async (e) => {
  e.preventDefault();
  const msg = $('login-msg');
  const btn = $('btn-login');
  msg.className = 'login-msg';
  msg.textContent = '正在登录…';
  btn.disabled = true;
  try {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username: $('username').value.trim(),
        password: $('password').value,
        remember: $('remember').checked,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || `登录失败（HTTP ${res.status}）`);
    localStorage.setItem(TOKEN_KEY, data.token);
    localStorage.setItem(USER_KEY, JSON.stringify(data.user));
    msg.textContent = '登录成功，正在进入监控大屏…';
    location.replace(nextUrl());
  } catch (err) {
    msg.className = 'login-msg error';
    msg.textContent = err.message;
    btn.disabled = false;
  }
};

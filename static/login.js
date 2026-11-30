const form = document.querySelector('#login-form');
const errorBox = document.querySelector('#login-error');
const submit = document.querySelector('#login-submit');
fetch('/api/auth').then(response => { if (response.ok) location.replace('/'); }).catch(() => {});
document.querySelector('#toggle-password').addEventListener('click', event => {
  const input = document.querySelector('#password');
  const reveal = input.type === 'password';
  input.type = reveal ? 'text' : 'password';
  event.currentTarget.textContent = reveal ? 'Hide' : 'Show';
  event.currentTarget.setAttribute('aria-label', reveal ? 'Hide password' : 'Show password');
});
form.addEventListener('submit', async event => {
  event.preventDefault(); errorBox.textContent = ''; submit.disabled = true; submit.innerHTML = 'Signing in…';
  const payload = Object.fromEntries(new FormData(form));
  try {
    const response = await fetch('/api/auth', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'Could not sign in.');
    location.replace('/');
  } catch (error) {
    errorBox.textContent = error.message || 'Could not connect. Please try again.';
    submit.disabled = false; submit.innerHTML = 'Sign in <span>→</span>';
  }
});

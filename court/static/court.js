const roles = document.querySelectorAll('input[name="role"]');

function updateRole() {
  const subject = document.querySelector('input[name="role"]:checked')?.value === 'subject';
  for (const field of document.querySelectorAll('.age, .email')) {
    const input = field.querySelector('input');
    field.hidden = !subject;
    input.disabled = !subject;
    input.required = subject;
  }
}

if (roles.length) {
  roles.forEach(role => role.addEventListener('change', updateRole));
  window.addEventListener('pageshow', updateRole);
  updateRole();
}

for (const toggle of document.querySelectorAll('.secret button')) {
  const input = document.getElementById(toggle.getAttribute('aria-controls'));
  toggle.hidden = false;
  toggle.addEventListener('click', () => {
    const show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    toggle.setAttribute('aria-label', show ? 'Скрыть пароль' : 'Показать пароль');
  });
}

document.querySelector('[role="alert"], [aria-invalid="true"]')?.focus();

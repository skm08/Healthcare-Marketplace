import { expect, test, type Page } from '@playwright/test';

const demoPassword = 'DemoOnly!Change2026';
const patientPassword = 'Mango!River#Cobalt82';

async function login(page: Page, email: string, password = demoPassword) {
  await page.goto('/login');
  await page.getByLabel(/Email address/).fill(email);
  await page.getByLabel(/^Password/).fill(password);
  await page.getByRole('button', { name: 'Log in', exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
}

async function registerPatient(page: Page) {
  const email = `fictional-booking-${Date.now()}@example.test`;
  await page.goto('/register');
  await page.getByLabel(/Email address/).fill(email);
  await page.getByLabel(/^Password/).fill(patientPassword);
  await page.getByLabel(/Full name/).fill('Fictional Booking Patient');
  await page.getByLabel(/Mobile number/).fill('01712345678');
  await page.getByLabel(/Account type/).selectOption('patient');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page).toHaveURL(/\/login$/);
  await login(page, email, patientPassword);
  return email;
}

async function logout(page: Page) {
  await page.getByRole('button', { name: 'Log out' }).click();
  await expect(page).toHaveURL(/\/$/);
}

test('patient requests a doctor appointment and provider confirms it', async ({ page }) => {
  const patient = await registerPatient(page);
  await page.goto('/doctors/1');
  const date = new Date();
  date.setDate(date.getDate() + 1);
  const tomorrow = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Dhaka', year: 'numeric', month: '2-digit', day: '2-digit',
  }).format(date);
  await page.locator('input[type="date"]').fill(tomorrow);
  const slot = page.locator('select').first();
  await expect.poll(async () => slot.locator('option').count()).toBeGreaterThan(1);
  await slot.selectOption({ index: 1 });
  await page.getByRole('button', { name: 'Request appointment' }).click();
  await expect(page.getByRole('status')).toContainText('request has been sent');
  await page.goto('/appointments');
  await expect(page.getByText('Requested', { exact: true }).first()).toBeVisible();
  const visitKey = await page.locator('.visit-card').filter({ hasText: 'Dr. Fictional Farhan' }).filter({ hasText: 'Requested' }).first().locator('.eyebrow').innerText();

  await logout(page);
  await login(page, 'doctor@demo.example');
  await page.goto('/appointments');
  const request = page.locator('.visit-card').filter({ hasText: visitKey });
  await expect(request).toBeVisible();
  await request.getByRole('button', { name: 'confirmed', exact: true }).click();
  await expect(request.getByText('Confirmed', { exact: true })).toBeVisible();
  await logout(page);

  await login(page, patient, patientPassword);
  await page.goto('/appointments');
  const confirmed = page.locator('.visit-card').filter({ hasText: visitKey });
  await expect(confirmed).toBeVisible();
  await expect(confirmed.getByRole('button', { name: 'Check in' })).toHaveCount(0);
});

test('patient books a diagnostic test and center confirms it', async ({ page }) => {
  const patient = await registerPatient(page);
  await page.goto('/centers/2');
  const preferred = new Date();
  preferred.setDate(preferred.getDate() + 2);
  const day = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Dhaka', year: 'numeric', month: '2-digit', day: '2-digit',
  }).format(preferred);
  const datetime = `${day}T${13 + (Date.now() % 6)}:00`;
  await page.locator('input[type="datetime-local"]').first().fill(datetime);
  await page.getByRole('button', { name: 'Request test booking' }).click();
  await page.goto('/bookings');
  const booking = page.locator('.visit-card').filter({ hasText: 'Fictional Dhaka Diagnostics' }).filter({ hasText: 'Requested' }).first();
  await expect(booking).toBeVisible();
  await expect(booking.getByText('Requested', { exact: true })).toBeVisible();
  const bookingKey = await booking.locator('.eyebrow').innerText();

  await logout(page);
  await login(page, 'center@demo.example');
  await page.goto('/bookings');
  const request = page.locator('.visit-card').filter({ hasText: bookingKey });
  await request.getByRole('button', { name: 'confirmed', exact: true }).click();
  await expect(request.getByText('Confirmed', { exact: true })).toBeVisible();
  await expect(request.getByRole('button', { name: 'Check in' })).toHaveCount(0);
  await logout(page);

  await login(page, patient, patientPassword);
  await page.goto('/bookings');
  await expect(page.locator('.visit-card').filter({ hasText: bookingKey }).getByText('Confirmed', { exact: true })).toBeVisible();
});

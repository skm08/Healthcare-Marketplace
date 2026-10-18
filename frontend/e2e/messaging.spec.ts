import { expect, test, type Page } from '@playwright/test';

const demoPassword = 'DemoOnly!Change2026';
const patientPassword = 'Mango!River#Cobalt82';

async function login(page: Page, email: string, password: string) {
  await page.goto('/login');
  await page.getByLabel(/Email address/).fill(email);
  await page.getByLabel(/^Password/).fill(password);
  await page.getByRole('button', { name: 'Log in', exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
}

test('patient and doctor exchange private messages and unread count updates', async ({ page }) => {
  const patient = `coordination-${Date.now()}@example.test`;
  await page.goto('/register');
  await page.getByLabel(/Email address/).fill(patient);
  await page.getByLabel(/^Password/).fill(patientPassword);
  await page.getByLabel(/Full name/).fill('Amina Demo Patient');
  await page.getByLabel(/Mobile number/).fill('01712345678');
  await page.getByLabel(/Account type/).selectOption('patient');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page).toHaveURL(/\/login$/);
  await login(page, patient, patientPassword);

  const firstMessage = `Fictional care coordination ${Date.now()}`;
  await page.goto('/doctors/1');
  await page.getByRole('button', { name: 'Message' }).click();
  await expect(page).toHaveURL(/\/messages\?conversation=\d+/);
  await page.getByLabel('Message').fill(firstMessage);
  await page.getByRole('button', { name: 'Send message' }).click();
  await expect(page.getByText(firstMessage, { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Log out' }).click();

  await login(page, 'doctor@demo.example', demoPassword);
  await page.goto('/messages');
  const inboxItem = page.getByRole('button', { name: /Amina Demo Patient/ }).first();
  await expect(inboxItem).toBeVisible();
  await expect(inboxItem.getByText(/1 unread/)).toBeVisible();
  await inboxItem.click();
  await expect(page.getByText(firstMessage, { exact: true })).toBeVisible();

  const reply = `Fictional provider reply ${Date.now()}`;
  await page.getByLabel('Message').fill(reply);
  await page.getByRole('button', { name: 'Send message' }).click();
  await expect(page.getByText(reply, { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Log out' }).click();

  await login(page, patient, patientPassword);
  await page.goto('/messages');
  const patientInboxItem = page.getByRole('button', { name: /Dr\. Fictional Farhan/ }).first();
  await expect(patientInboxItem).toBeVisible();
  await expect(patientInboxItem.getByText(/1 unread/)).toBeVisible();
  await patientInboxItem.click();
  await expect(page.getByText(reply, { exact: true })).toBeVisible();
});

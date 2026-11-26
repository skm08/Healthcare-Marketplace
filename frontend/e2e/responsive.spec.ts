import { expect, test } from '@playwright/test';

test('public discovery pages fit mobile, tablet and desktop widths', async ({ page }, testInfo) => {
  let demoRole: 'doctor' | null = null;
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/auth/me/')) return demoRole
      ? route.fulfill({ contentType: 'application/json', body: JSON.stringify({ id: 101, email: 'visual-doctor@example.test', full_name: 'Fictional Doctor', role: demoRole, phone: '', district: 'Dhaka', address: '', date_of_birth: null, gender: 'undisclosed', avatar: null, email_verified: true }) })
      : route.fulfill({ status: 403, contentType: 'application/json', body: JSON.stringify({ detail: 'Authentication required' }) });
    if (path.endsWith('/districts/')) return route.fulfill({ contentType: 'application/json', body: JSON.stringify({ districts: [] }) });
    if (path.endsWith('/dashboard/')) return route.fulfill({ contentType: 'application/json', body: JSON.stringify({ appointments: { requested: 2, confirmed: 3 }, diagnostic_bookings: {}, completed_consultations: 18, unique_patients: 15, upcoming_appointments: 3, active_chambers: 2, unread_messages: 1, average_rating: 4.6, waiting: 0 }) });
    return route.fulfill({ contentType: 'application/json', body: JSON.stringify({ count: 0, next: null, previous: null, results: [] }) });
  });
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  await expect(page.getByRole('heading', { name: 'Our care network is growing' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'No diagnostic tests listed yet' })).toBeVisible();
  for (const width of [360, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(page.locator('.hero h1')).toBeVisible();
    const homepageWidth = await page.evaluate(() => ({ viewport: window.innerWidth, document: document.documentElement.scrollWidth, offenders: [...document.querySelectorAll('body *')].map(element => { const rect = element.getBoundingClientRect(); const style = getComputedStyle(element); return { element: element.tagName, className: typeof element.className === 'string' ? element.className : '', left: Math.round(rect.left), right: Math.round(rect.right), width: Math.round(rect.width), marginLeft: style.marginLeft, marginRight: style.marginRight }; }).filter(item => item.right > window.innerWidth + 1 || item.left < -1).slice(0, 8) }));
    expect(homepageWidth.document, `Homepage overflow at ${width}px: ${JSON.stringify(homepageWidth.offenders)}`).toBeLessThanOrEqual(width);
    if (width === 390 || width === 1440) {
      await page.screenshot({ path: testInfo.outputPath(`homepage-${width}.png`), fullPage: true });
    }
    if (width === 390) {
      const menu = page.getByRole('button', { name: 'Open navigation menu' });
      await menu.click();
      await expect(page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Diagnostic centers' })).toBeVisible();
      await page.getByRole('button', { name: 'Close navigation menu' }).click();
    }

  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/doctors', { waitUntil: 'domcontentloaded' });
  await expect(page.getByRole('heading', { name: 'Find a doctor' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'No matching providers' })).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.screenshot({ path: testInfo.outputPath('doctors-390.png'), fullPage: true });
  await page.goto('/tests', { waitUntil: 'domcontentloaded' });
  await expect(page.getByRole('heading', { name: 'Browse diagnostic tests' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'No diagnostic tests listed yet' })).toBeVisible();
  const filters = page.getByRole('button', { name: 'Filters', exact: true });
  await filters.click();
  await expect(filters).toHaveAttribute('aria-expanded', 'true');
  await expect(page.getByLabel('Test name or category')).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  demoRole = 'doctor';
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/dashboard', { waitUntil: 'domcontentloaded' });
  await expect(page.getByRole('heading', { name: 'Your practice at a glance' })).toBeVisible();
  await expect(page.getByText('18', { exact: true })).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.screenshot({ path: testInfo.outputPath('doctor-dashboard-390.png'), fullPage: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await expect.poll(() => page.locator('.dashboard-stat-grid').evaluate(element => getComputedStyle(element).gridTemplateColumns.split(' ').length)).toBeGreaterThan(1);
  await page.screenshot({ path: testInfo.outputPath('doctor-dashboard-1440.png'), fullPage: true });
});

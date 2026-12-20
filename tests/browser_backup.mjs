import {chromium,expect} from '@playwright/test';
const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
const context=await browser.newContext({viewport:{width:1440,height:1000}});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
try{
 await page.goto('http://127.0.0.1:3001');
 await page.locator('[name=username]').fill('demo-admin');await page.locator('[name=password]').fill('Synthetic-Test-Password-123');await page.locator('.auth-box form .primary').click();await page.locator('.stats-grid').waitFor();
 if(await page.locator('html').getAttribute('dir')==='rtl')await page.locator('.topbar .language').click();
 await page.locator('.sidebar nav button').filter({hasText:'Backup & restore'}).click();await expect(page.locator('.backup-panel')).toBeVisible();await expect(page.locator('.scope-bar')).toHaveCount(0);
 const account=page.locator('[name=backupAccountPassword]'),password=page.locator('[name=backupPassword]');
 await account.fill('Synthetic-Test-Password-123');await password.fill('Synthetic-Backup-Password-123');await page.locator('[name=backupRepeat]').fill('Synthetic-Backup-Password-123');
 const download=page.waitForEvent('download');await page.getByRole('button',{name:'Download encrypted backup',exact:true}).click();await (await download).saveAs('/tmp/fly-browser-test.flybackup');await expect(account).toHaveValue('');
 await account.fill('Synthetic-Test-Password-123');await password.fill('Synthetic-Backup-Password-123');await page.locator('[name=backupFile]').setInputFiles('/tmp/fly-browser-test.flybackup');await page.getByRole('button',{name:'Review backup file',exact:true}).click();await expect(page.locator('.backup-preview')).toContainText('Backup contents');
 await expect(page.getByRole('button',{name:'Replace data & restore',exact:true})).toBeDisabled();
 await page.screenshot({path:'/workspace/rooja-it/screenshots/backup-preview-en.png',fullPage:true});
 await page.locator('.topbar .language').click();await page.screenshot({path:'/workspace/rooja-it/screenshots/backup-preview-fa.png',fullPage:true});
 await page.setViewportSize({width:390,height:844});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Backup mobile overflow');
 await page.locator('[name=restoreConfirm]').fill('RESTORE');await page.locator('.backup-grid button.danger').click();await expect(page.locator('.backup-panel')).toContainText('بازیابی انجام شد');await page.getByRole('button',{name:'ورود مجدد',exact:true}).click();await expect(page.locator('[name=username]')).toBeVisible();
 if(errors.length)throw Error(errors.join('\n'));console.log('PASS: encrypted backup download, preview, confirmation gate, restore, logout, Persian/English and mobile.');
}finally{await context.close();await browser.close()}

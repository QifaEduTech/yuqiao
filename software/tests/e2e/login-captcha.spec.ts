import {test,expect} from '@playwright/test';
test.use({storageState:{cookies:[],origins:[]}});

test('登录页不再要求验证码，用户名密码可直接提交',async({page})=>{
  await page.goto('/');
  await expect(page.locator('#auth-title')).toBeVisible({timeout:20000});
  await expect(page.getByLabel('验证码',{exact:true})).toHaveCount(0);
  await expect(page.getByRole('img',{name:'登录验证码'})).toHaveCount(0);
  let payload: Record<string, unknown> | null = null;
  await page.route('**/api/auth/login',async route=>{
    payload=route.request().postDataJSON();
    await route.fulfill({json:{user:{id:'test-user',username:'a'}}});
  });
  await page.getByLabel('用户名',{exact:true}).fill('a');
  await page.getByLabel('密码',{exact:true}).fill('x');
  await page.getByRole('button',{name:'登录账号'}).click();
  await expect(page.getByRole('heading',{name:'让交流，自然发生。'})).toBeVisible({timeout:20000});
  expect(payload).toEqual({username:'a',password:'x'});
});

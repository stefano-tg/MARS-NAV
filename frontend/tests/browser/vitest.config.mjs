import {defineConfig} from "vitest/config";
import {playwright} from '@vitest/browser-playwright';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../../',import.meta.url));
const chromium = process.env.USE_SWIFTSHADER === '1'
  ? (await import('@sparticuz/chromium')).default : null;
const launchOptions = chromium
  ? {executablePath:await chromium.executablePath(),args:chromium.args}
  : {};
export default defineConfig({
  publicDir:root+'public',
  server:{fs:{allow:[root]}},
  test:{
    testTimeout:90000,
    browser:{
      enabled:true,headless:true,
      provider:playwright({launchOptions}),
      viewport:{width:1366,height:800}, instances:[{browser:'chromium'}]
    }
  }
});

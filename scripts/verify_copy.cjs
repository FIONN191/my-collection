// Exercise the delivered DOM without touching a personal profile or the OS clipboard.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const home = os.homedir();
const runtime = path.join(home,'.cache/codex-runtimes/codex-primary-runtime/dependencies/node');
const {chromium} = require(require.resolve('playwright',{paths:[__dirname,runtime]}));
const input = JSON.parse(fs.readFileSync(0,'utf8'));
const selectors = {button:'#transition [data-prompt]', body:'#transition .prompt-body',
                   images:'.zoom img', ...input.selectors};

function executable() {
  const cache = path.join(home,'Library/Caches/ms-playwright');
  const paths = [process.env.MY_COLLECTION_CHROMIUM,chromium.executablePath()];
  if (fs.existsSync(cache)) {
    for (const folder of fs.readdirSync(cache).filter(s=>/^chromium-\d+$/.test(s)).sort().reverse()) {
      for (const arch of ['arm64','x64']) {
        paths.push(path.join(cache,folder,'chrome-mac-'+arch,
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'));
      }
    }
  }
  return paths.find(p=>p && fs.existsSync(p));
}

(async()=>{
  const browser = await chromium.launch({headless:true, executablePath:executable()});
  const checked = [];
  try {
    const url = pathToFileURL(process.argv[2]).href;
    const context = await browser.newContext({offline:true,serviceWorkers:'block'});
    await context.route('**/*',route=>route.request().url()===url ? route.continue() : route.abort());
    await context.addInitScript(()=>{
      window.writes=[];
      Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{window.writes.push(text)}}});
    });
    const page = await context.newPage();
    page.setDefaultTimeout(10000);
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    for(const width of [1440,390]){
      await page.setViewportSize({width,height:920});
      await page.goto(url);
      assert.equal(await page.locator(selectors.body).textContent(),input.prompt,'Displayed transition prompt differs');
      const button = page.locator(selectors.button);
      await button.click();
      await page.waitForFunction(()=>window.writes.length>0);
      const written = await page.evaluate(()=>window.writes);
      assert.equal(written.length,1,'Expected a single clipboard write');
      assert.equal(written[0],input.prompt,'Copied transition prompt differs');
      // Confirm the actual embedded bytes, not just labels or filenames.
      const hashes = await page.locator(selectors.images).evaluateAll(async imgs=>{
        const list=[];
        for(const img of imgs){
          await img.decode();
          const src = img.currentSrc || img.src;
          if(!src.startsWith('data:image/')) throw Error('Expected offline image data');
          const bytes = Uint8Array.fromBase64 ? Uint8Array.fromBase64(src.split(',')[1]) :
            Uint8Array.from(atob(src.split(',')[1]),x=>x.charCodeAt(0));
          const hash = new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
          list.push([...hash].map(x=>x.toString(16).padStart(2,'0')).join(''));
        }
        return list;
      });
      assert.equal(hashes.length,input.frames.length,'Gallery image count differs');
      for (let i=0;i<hashes.length;i++){
        assert.equal(hashes[i],input.frames[i].sha,'Wrong frame at '+(i+1)+' expected '+input.frames[i].file);
      }
      assert.deepEqual(errors,[]);
      checked.push({width,copy:'matched',ordered_frames:hashes.length});
    }
    console.log(JSON.stringify(checked));
  } finally {await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});

from playwright.sync_api import sync_playwright
from pathlib import Path
import json
p=Path(__file__).resolve().parent
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':1180,'height':950});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content((p/'CHIBI01_V204_Hybrid_Preview.html').read_text(),wait_until='load');page.wait_for_function("document.querySelector('#actor').naturalWidth===256");page.screenshot(path=str(p/'V204_map_screen.png'),full_page=True)
 page.locator('[data-action=Walk]').click();page.wait_for_timeout(500);assert page.locator('#counter').inner_text()!='1/18';page.locator('#pause').click();page.locator('#size').select_option('192');assert page.locator('#actor').evaluate('e=>e.clientWidth')==192
 page.locator('[data-mode=combat]').click();page.wait_for_timeout(700);page.locator('#pause').click();page.screenshot(path=str(p/'V204_combat_screen.png'),full_page=True);assert page.locator('#stageLabel').inner_text().startswith('Đánh kiếm')
 page.locator('[data-mode=portrait]').click();page.wait_for_function("document.querySelector('#heroImage').naturalWidth===1024");page.screenshot(path=str(p/'V204_character_screen.png'),full_page=True);page.locator('[data-portrait="0"]').click();assert page.locator('#hero').is_visible()
 page.locator('[data-az="90"]').click();assert page.locator('#stageLabel').inner_text().find('90°')>=0
 assert not errors,errors
 print(json.dumps({'map':True,'combat':True,'portrait':True,'direction_switch':True,'walk_playback':True,'sprite_size':True,'js_errors':errors},indent=2));b.close()

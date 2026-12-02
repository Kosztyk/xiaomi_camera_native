#!/usr/bin/env python3
"""Real Chromium, synthetic HA popup: no cameras or HA credentials required.
Run directly: python tests/ptz_browser_check.py (pip install playwright; install Chromium).
"""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

SCRIPT = Path(__file__).resolve().parents[1] / 'custom_components/xiaomi_camera_native/frontend/camera-controls.js'
HTML = '''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><style>
body{margin:0;background:#151515;color:white;font:14px Arial;--primary-text-color:#eee;--card-background-color:#242424;--secondary-background-color:#383838;--divider-color:#555;--secondary-text-color:#bbb}
#popup{width:min(680px,100%);margin:auto}header{height:50px;display:flex;align-items:center;padding-left:12px}
more-info-camera{display:block} </style><div id="popup"><header>Living Room Camera</header><more-info-camera></more-info-camera></div>
<script>
window.calls=[];window.nativeClicks=0;window.pending=null;
class MoreInfo extends HTMLElement{
 constructor(){super();this.attachShadow({mode:'open'});this.shadowRoot.innerHTML=`<style>ha-camera-stream{display:block;width:100%;aspect-ratio:16/9;background:linear-gradient(135deg,#baa589,#596f74);position:relative} .native{position:absolute;bottom:0;left:0;right:0;height:44px;background:#1118;color:white;border:0} </style><ha-camera-stream><button class="native">Native video controls</button></ha-camera-stream>`;this.shadowRoot.querySelector('.native').onclick=()=>nativeClicks++;this.hass={callService:(...args)=>{calls.push(args);return new Promise((resolve,reject)=>pending={resolve,reject})}};this.stateObj={entity_id:'camera.test',state:'idle',attributes:{xiaomi_pan_tilt_buttons:{left:'button.left',right:'button.right',up:'button.up',down:'button.down'},pan_tilt_ready:true}};}
 updated(){}
}
customElements.define('more-info-camera',MoreInfo);window.cam=document.querySelector('more-info-camera');
window.update=(buttons,ready=true,id='camera.test',state='idle')=>{cam.stateObj={entity_id:id,state,attributes:{xiaomi_pan_tilt_buttons:buttons,pan_tilt_ready:ready}};cam.updated();};
</script>'''
FULL = dict(left='button.left', right='button.right', up='button.up', down='button.down')
HORIZONTAL = dict(left='button.left', right='button.right')


def check_open_dialog(browser):
    """Load the module after a native-style dialog has already rendered."""
    page = browser.new_page(viewport={"width": 390, "height": 700})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_content(HTML)
    page.evaluate("""() => {
        let parent = document.querySelector("#popup");
        for (const tag of ["home-assistant", "ha-more-info-dialog", "ha-more-info-info", "more-info-content"]) {
          const element = document.createElement(tag);
          element.style.display = "block";
          parent.append(element);
          parent = element.attachShadow({mode: "open"});
        }
        window.fullscreenContainer = document.createElement("section");
        parent.append(fullscreenContainer);
        fullscreenContainer.append(cam);
        cam.style.display = "block";
        cam.updated();
    }""")
    page.add_script_tag(path=str(SCRIPT))
    pad = page.locator("xiaomi-camera-ptz-controls")
    pad.locator('button[data-direction="up"]').wait_for(state="visible")
    assert page.evaluate("calls.length") == 0
    print("PASS late module mounts in an already-rendered camera dialog")

    page.add_script_tag(path=str(SCRIPT))
    page.evaluate("cam.updated()")
    assert pad.count() == 1
    pad.locator('button[data-direction="up"]').click()
    assert page.evaluate("calls") == [["button", "press", {"entity_id": "button.up"}]]
    page.evaluate("pending.resolve()")
    print("PASS repeated module load keeps one D-pad and one service call")

    pad.locator(".configure").click()
    pad.locator(".mode").select_option("overlay")
    pad.locator(".configure").click()

    def is_overlaid():
        page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        return pad.get_attribute("data-overlay") is not None

    page.evaluate("fullscreenContainer.requestFullscreen()")
    assert is_overlaid()
    assert page.evaluate("fullscreenContainer.getRootNode().fullscreenElement === fullscreenContainer")
    page.evaluate("document.exitFullscreen()")
    page.evaluate("cam.shadowRoot.querySelector('ha-camera-stream').requestFullscreen()")
    assert not is_overlaid()
    page.evaluate("document.exitFullscreen()")
    assert is_overlaid()
    print("PASS container fullscreen, player-only fullscreen and exit across shadow roots")

    page.evaluate("update({zoom: 'button.zoom'})")
    assert pad.count() == 0
    page.evaluate("directions => update(directions)", HORIZONTAL)
    assert pad.locator('button[data-direction="left"]').is_visible()
    assert not pad.locator('button[data-direction="up"]').is_visible()
    assert not errors, errors
    print("PASS unknown-only map hides controls and supported directions restore them")
    page.close()


def run():
    with sync_playwright() as pw:
        opts = dict(headless=True, args=['--no-sandbox'])
        if os.environ.get('CHROMIUM_PATH'): opts['executable_path'] = os.environ['CHROMIUM_PATH']
        browser = pw.chromium.launch(**opts)
        check_open_dialog(browser)
        page = browser.new_page(viewport={'width': 1000,'height': 900})
        errors=[]; page.on('pageerror',lambda err:errors.append(str(err)))
        page.set_content(HTML); # A synthetic storage adapter is used because about:blank has no storage origin.
        page.evaluate('''() => { const store = new Map(); Object.defineProperty(window, "localStorage", {value:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,String(v)),removeItem:k=>store.delete(k)}}); }'''); page.add_script_tag(path=str(SCRIPT)); page.evaluate('cam.updated()')
        host=page.locator('xiaomi-camera-ptz-controls'); player=page.locator('ha-camera-stream')
        def settle(): page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r))))')
        def overlay(): return host.get_attribute('data-overlay') is not None
        def control(d): return host.locator(f'button[data-direction="{d}"]')
        def within():
            h=host.bounding_box(); v=player.bounding_box()
            assert h['x']>=v['x'] and h['y']>=v['y'] and h['x']+h['width']<=v['x']+v['width']+.1
            assert h['y']+h['height']<=v['y']+v['height']-44+.1,(h,v)
        settle(); assert not overlay(); assert host.bounding_box()['y']>=player.bounding_box()['y']+player.bounding_box()['height']; print('PASS desktop below video')
        page.set_viewport_size({'width':320,'height':420}); settle(); assert overlay(); within(); assert host.get_attribute('data-compact') is not None; print('PASS small portrait compact overlay')
        for d in FULL: assert control(d).bounding_box()['width']==44 and control(d).bounding_box()['height']==44
        page.set_viewport_size({'width':700,'height':400});settle();assert overlay();within();assert host.get_attribute('data-compact') is None;print('PASS short landscape circular overlay')
        page.set_viewport_size({'width':320,'height':420});settle();
        player.locator('.native').click(); assert page.evaluate('nativeClicks')==1;print('PASS native controls reachable')
        control('left').click(); assert page.evaluate('calls')==[['button','press',{'entity_id':'button.left'}]];assert control('right').is_disabled();page.evaluate('pending.resolve()');settle();assert control('right').is_enabled();print('PASS command mapping, busy guard')
        control('up').click();page.evaluate('pending.reject(new Error("<b>test</b>"))');settle();assert host.locator('.status').inner_text()=='<b>test</b>';assert host.locator('.status b').count()==0;print('PASS error text escaped')
        page.evaluate('args=>update(args,false)', HORIZONTAL);settle();assert overlay();within();assert not control('up').is_visible() and not control('down').is_visible();assert control('left').is_disabled();page.evaluate('args=>update(args,true)',HORIZONTAL);settle();assert control('left').is_enabled();assert host.locator('.arrows').bounding_box()['height']==44;print('PASS horizontal only and live readiness')
        page.evaluate('args=>update(args)',FULL);settle();
        old=host.bounding_box(); handle=host.locator('.drag').bounding_box();x=handle['x']+22;y=handle['y']+22; page.mouse.move(x,y);page.mouse.down();page.mouse.move(x-80,y-12,steps=8);page.mouse.up();settle();new=host.bounding_box();assert new['x']<old['x'];within();assert page.evaluate('calls.length')==2;print('PASS bounded drag without motor command')
        stored=page.evaluate('JSON.parse(localStorage.getItem("xiaomi_camera_native.ptz.v1:camera.test"))');assert stored['x']<1
        host.locator('.toggle').click();settle();assert not control('left').is_visible();assert host.locator('.toggle').is_visible();host.locator('.toggle').click();settle();assert control('left').is_visible();print('PASS hide and restore')
        host.locator('.configure').click();settle();assert not overlay();host.locator('.mode').select_option('below');host.locator('.opacity').fill('45');host.locator('.position').select_option('tl');host.locator('.configure').click();settle();assert not overlay();host.locator('.configure').click();host.locator('.mode').select_option('overlay');host.locator('.configure').click();settle();assert overlay();within();assert host.bounding_box()['x']<20;assert host.evaluate('e=>e.style.getPropertyValue("--ptz-opacity")')=='0.45';print('PASS settings, forced modes, opacity and corner')
        page.evaluate('args=>update(args,true,"camera.other")',FULL);settle();assert host.evaluate('e=>e.style.getPropertyValue("--ptz-opacity")')=='0.35';page.evaluate('args=>update(args)',FULL);settle();assert host.evaluate('e=>e.style.getPropertyValue("--ptz-opacity")')=='0.45';print('PASS per-camera preference isolation')
        control('right').click();page.evaluate('args=>update(args,true,"camera.other")',FULL);page.evaluate('pending.resolve()');settle();assert control('left').is_enabled();print('PASS stale async completion isolated')
        page.evaluate('args=>update(args,true,"camera.other","unavailable")',FULL);settle();assert control('left').is_disabled();page.evaluate('update({up:"invalid"})');settle();assert host.count()==0;assert page.evaluate('cam.style.position')=='';print('PASS unavailable, invalid targets and cleanup')
        assert not errors,errors
        # Dedicated clock-controlled test in a fresh mobile-like popup.
        page = browser.new_page(viewport={'width': 390, 'height': 700}, has_touch=True, is_mobile=True)
        host=page.locator("xiaomi-camera-ptz-controls"); player=page.locator("ha-camera-stream")
        errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
        page.set_content(HTML)
        page.evaluate('''() => { const store = new Map(); Object.defineProperty(window, "localStorage", {value:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,String(v)),removeItem:k=>store.delete(k)}}); }''')
        page.clock.install()
        page.add_script_tag(path=str(SCRIPT));page.evaluate('cam.updated()');settle()
        def advance(ms):
            page.clock.fast_forward(ms);settle()
        def hidden(): return host.get_attribute('data-auto-hidden') is not None
        def tap_image():
            v=player.bounding_box();page.touchscreen.tap(v['x']+15,v['y']+15);settle()
        assert overlay() and control('left').is_visible()
        advance(15_000);page.evaluate('args=>update(args)',FULL);settle();advance(14_000)
        assert control('left').is_visible() and not hidden()
        advance(1_500);assert hidden() and not control('left').is_visible();assert host.locator('.toggle').is_visible();within()
        assert page.evaluate('calls.length')==0;print('PASS 30s inactivity timeout, state updates do not postpone it')
        player.locator('.native').tap();assert page.evaluate('nativeClicks')==1 and hidden()
        tap_image();assert not hidden() and control('left').is_visible();within();assert page.evaluate('calls.length')==0
        print('PASS native controls unaffected; mobile image tap reveals without motion')
        advance(20_000);tap_image();advance(20_000);assert not hidden();advance(11_000);assert hidden()
        print('PASS image interaction resets inactivity timer')
        tap_image();control('left').tap();assert page.evaluate('calls.length')==1;advance(35_000);assert not hidden() and control('right').is_disabled()
        page.evaluate('pending.resolve()');settle();advance(29_000);assert not hidden();advance(2_000);assert hidden()
        print('PASS timer suspended during movement, restarts after command completion')
        tap_image();host.locator('.configure').tap();settle();advance(40_000);assert not hidden() and host.locator('.settings').is_visible()
        host.locator('.auto-hide').uncheck();host.locator('.configure').tap();settle();advance(40_000);assert not hidden()
        host.locator('.configure').tap();host.locator('.auto-hide').check();host.locator('.configure').tap();settle();advance(31_000);assert hidden()
        print('PASS settings suspend timer and auto-hide can be disabled/re-enabled')
        tap_image();host.locator('.toggle').tap();settle();assert not control('left').is_visible() and not hidden();tap_image();assert control('left').is_visible()
        print('PASS manual hide and image restore')
        # An active pointer drag must survive a full inactivity interval.
        handle=host.locator('.drag').bounding_box();x=handle['x']+22;y=handle['y']+22
        page.mouse.move(x,y);page.mouse.down();advance(35_000)
        assert not hidden() and host.evaluate('e=>!!e._drag')
        page.mouse.move(x-10,y-5);page.mouse.up();settle();advance(31_000);assert hidden()
        print('PASS auto-hide suspended during drag, resumes after release')
        tap_image();page.keyboard.press('Tab');control('left').focus()
        assert control('left').evaluate('e=>e.matches(":focus-visible")')
        advance(35_000);assert not hidden();control('left').evaluate('e=>e.blur()');advance(31_000);assert hidden()
        print('PASS keyboard focus prevents auto-hide; blur restarts timeout')
        tap_image();host.locator('.configure').tap();settle();host.locator('.mode').select_option('below');host.locator('.configure').tap();settle()
        assert not overlay();advance(31_000);assert hidden();tap_image();assert control('left').is_visible() and not overlay()
        host.locator('.configure').tap();settle();host.locator('.mode').select_option('auto');host.locator('.configure').tap();settle()
        print('PASS below-video mode auto-hide and image reveal')
        advance(20_000);page.evaluate('args=>update(args,true,"camera.other")',HORIZONTAL);settle();advance(15_000)
        assert not hidden() and control('left').is_visible() and not control('up').is_visible()
        advance(16_000);assert hidden();tap_image();assert not hidden() and not control('up').is_visible()
        print('PASS camera change resets timer; horizontal-only remains restricted')
        # Native player replacement removes the old listener and binds the new one.
        page.evaluate('''() => {window.oldPlayer=cam.shadowRoot.querySelector("ha-camera-stream");const replacement=oldPlayer.cloneNode(true);oldPlayer.replaceWith(replacement);cam.updated();}''');settle();advance(31_000);assert hidden()
        page.evaluate('''() => oldPlayer.dispatchEvent(new MouseEvent("click",{bubbles:true,composed:true,detail:1,clientX:15,clientY:65}))''');assert hidden();tap_image();assert not hidden()
        print('PASS player replacement listener lifecycle')
        page.evaluate('window.oldControls=cam.shadowRoot.querySelector("xiaomi-camera-ptz-controls");update({up:"invalid"})');settle();advance(35_000);assert host.count()==0
        assert page.evaluate('oldControls._idleTimer===null');assert not errors,errors
        print('PASS timer and listeners cleaned up on popup removal')
        browser.close()

if __name__=='__main__': run()

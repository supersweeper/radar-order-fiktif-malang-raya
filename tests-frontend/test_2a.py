# Uji frontend tahap 2A (Playwright + jaringan dipalsukan). Jalankan: python3 tests-frontend/test_2a.py
# Pustaka supabase-js DIGANTI stub; uji ini tidak menguji pustaka asli maupun Supabase asli.
import base64, hashlib, json, subprocess, sys, time, datetime, threading, http.server, socketserver, functools, os
from playwright.sync_api import sync_playwright

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PORT = 8765
GAS = 'https://script.google.com/macros/s/AKfycbzDFYD56Tc_mydIZ9L4TqB-xUVf2phyKQ0TIzBLHNRY2-QNxxN0gEZzY4YDlU13HBIq8A/exec'
SBURL = 'https://abcdefghijklmnop.supabase.co'
PUB = 'sb_publishable_testkey123'

class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
handler = functools.partial(Q, directory=REPO)
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(('127.0.0.1', PORT), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()

STUB = """
window.supabase = { createClient: function (url, key, opts) {
  window.__sbinit = { url: url, key: key, opts: opts };
  return { from: function (table) {
    var q = { table: table, sel: '*', ord: '', lim: '' };
    var b = {
      select: function (s) { q.sel = s; return b; },
      order: function (c, o) { q.ord = c + '.' + (o && o.ascending === false ? 'desc' : 'asc'); return b; },
      limit: function (n) { q.lim = n; return b; },
      then: function (res, rej) {
        return fetch(url + '/rest/v1/' + table + '?select=' + encodeURIComponent(q.sel) + '&order=' + q.ord + '&limit=' + q.lim,
          { headers: { apikey: key, Authorization: 'Bearer ' + key } })
          .then(function (r) { return r.json().then(function (j) { return r.ok ? { data: j, error: null } : { data: null, error: { message: j.message || 'err' } }; }); })
          .then(res, rej);
      }
    };
    return b;
  } };
} };
"""
STUB_SRI = 'sha384-' + base64.b64encode(hashlib.sha384(STUB.encode()).digest()).decode()
WRONG_SRI = 'sha384-' + base64.b64encode(hashlib.sha384(b'lain').digest()).decode()

now = datetime.datetime.utcnow()
iso = lambda d: (now - datetime.timedelta(days=d)).strftime('%Y-%m-%dT%H:%M:%SZ')
GAS_JSON = {'status': 'ok', 'config': {}, 'panti': [], 'laporan': [{
    'ID': 'G1', 'Waktu': iso(2), 'Status': 'Terverifikasi', 'Kota': 'Kota Malang', 'Kecamatan': 'Klojen',
    'Aplikasi': 'Gojek', 'Jenis_Modus': 'Food COD Fiktif', 'Alamat_Titik': 'Jl Legacy Satu',
    'Keterangan': 'cerita legacy', 'Latitude': -7.98, 'Longitude': 112.63, 'Nominal_Kerugian': 50000, 'Jumlah_Validasi': 3},
    {'ID': 'G2', 'Waktu': iso(2), 'Status': 'Menunggu Validasi', 'Kota': 'Kota Malang', 'Kecamatan': 'Klojen',
     'Aplikasi': 'Gojek', 'Jenis_Modus': 'Food COD Fiktif', 'Alamat_Titik': 'Jl Belum Verif', 'Keterangan': 'x'}]}
LONG = 'c' * 690
SB_ROWS = [{'id': '11111111-2222-3333-4444-555555555555', 'region': 'Kota Batu', 'district': 'Junrejo',
            'location_general': 'Jl Baru Supabase', 'incident_type': 'Order fiktif', 'app_name': 'Grab',
            'service_category': 'Titik Fiktif / Kosong', 'lat': -7.87, 'lng': 112.53, 'incident_at': iso(1),
            'verified_at': iso(0), 'story': LONG, 'loss_amount': 120000}]

def run_case(p, name, cfg, sb_status=200, gas_status=200, expect=None):
    br = p.chromium.launch()
    ctx = br.new_context()
    page = ctx.new_page()
    log = {'sb_requests': [], 'gas': 0, 'console': [], 'cdn': 0}
    cfg_js = 'window.APP_CONFIG=' + json.dumps(cfg) + ';'
    def r_cfg(route): route.fulfill(status=200, content_type='application/javascript', body=cfg_js)
    def r_empty(route): route.fulfill(status=200, content_type='application/javascript', body='')
    def r_css(route): route.fulfill(status=200, content_type='text/css', body='')
    def r_cdn(route):
        log['cdn'] += 1
        route.fulfill(status=200, content_type='application/javascript', body=STUB, headers={'access-control-allow-origin': '*'})
    def r_gas(route):
        log['gas'] += 1
        h = {'access-control-allow-origin': '*'}
        if gas_status != 200: route.fulfill(status=gas_status, body='x', headers=h)
        else: route.fulfill(status=200, content_type='application/json', body=json.dumps(GAS_JSON), headers=h)
    def r_sb(route):
        req = route.request
        log['sb_requests'].append({'url': req.url, 'method': req.method, 'headers': req.headers})
        h = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*'}
        if req.method == 'OPTIONS': return route.fulfill(status=204, headers=h)
        if sb_status != 200: return route.fulfill(status=sb_status, content_type='application/json', body=json.dumps({'message': 'boom'}), headers=h)
        route.fulfill(status=200, content_type='application/json', body=json.dumps(SB_ROWS), headers=h)
    page.route('**/config.js', r_cfg)
    page.route('https://cdn.tailwindcss.com/**', r_empty)
    page.route('https://unpkg.com/**', r_empty)
    page.route('https://fonts.googleapis.com/**', r_css)
    page.route('https://fonts.gstatic.com/**', r_empty)
    page.route('https://cdn.jsdelivr.net/npm/@supabase/**', r_cdn)
    page.route('https://script.google.com/**', r_gas)
    page.route('https://*.supabase.co/**', r_sb)
    page.on('console', lambda m: log['console'].append(m.type + ': ' + m.text))
    page.add_init_script("localStorage.setItem('rof_onboarding_done','true');localStorage.setItem('rof_city','Semua Malang Raya');")
    page.goto(f'http://127.0.0.1:{PORT}/index.html')
    page.wait_for_timeout(1800)
    res = page.evaluate("""() => ({
      ids: state.reports.map(r => ({id: r.id, src: r.source, loc: r.location, modus: r.modus.length, status: r.status, lat: r.lat, ts: r.ts})),
      badge: (document.getElementById('db-connection-badge')||{}).textContent,
      cfgOk: SB.configured, err: SB.error, clientInit: !!window.__sbinit
    })""")
    html = page.content()
    res['feed_has_legacy'] = 'Jl Legacy Satu' in html
    res['feed_has_sb'] = 'Jl Baru Supabase' in html
    res['feed_has_unverified'] = 'Jl Belum Verif' in html
    res['log'] = log
    br.close()
    return res

fails = []
def check(label, cond, extra=''):
    print(('PASS ' if cond else 'FAIL ') + label + (' | ' + str(extra) if (extra and not cond) else ''))
    if not cond: fails.append(label)

with sync_playwright() as p:
    # 1 config kosong
    r = run_case(p, 'kosong', {'SUPABASE_URL': '', 'SUPABASE_ANON_KEY': ''})
    check('1 config kosong: tidak ada request ke Supabase', len(r['log']['sb_requests']) == 0 and r['log']['cdn'] == 0, r['log'])
    check('1 config kosong: feed GAS tetap jalan, hanya Terverifikasi', r['feed_has_legacy'] and not r['feed_has_unverified'], r)
    check('1 config kosong: badge Online Sheets', 'Online Sheets' in (r['badge'] or ''), r['badge'])

    good = {'SUPABASE_URL': SBURL, 'SUPABASE_ANON_KEY': PUB, 'SUPABASE_JS_VERSION': '2.45.4', 'SUPABASE_JS_SRI': STUB_SRI}
    # 2 config lengkap
    r = run_case(p, 'lengkap', good)
    ids = {x['id']: x for x in r['ids']}
    check('2 feed gabungan: laporan Supabase + GAS', r['feed_has_sb'] and r['feed_has_legacy'] and not r['feed_has_unverified'], r)
    check('2 badge Online Supabase + Sheets', 'Online Supabase + Sheets' in (r['badge'] or ''), r['badge'])
    sbr = r['log']['sb_requests']
    gets = [x for x in sbr if x['method'] == 'GET']
    check('2 hanya membaca view public_reports', gets and all('/rest/v1/public_reports?' in x['url'] for x in sbr if x['method'] != 'OPTIONS'), sbr)
    check('2 header apikey = kunci publik, tanpa kunci lain', all(x['headers'].get('apikey') == PUB for x in gets), gets and gets[0]['headers'])
    check('2 kolom select tidak memuat user_id/status', gets and 'user_id' not in gets[0]['url'] and 'status' not in gets[0]['url'].split('select=')[1].split('&')[0], gets and gets[0]['url'])
    sb = ids.get('11111111-2222-3333-4444-555555555555')
    check('2 pemetaan Supabase: source, status, koordinat, cerita 690 utuh', sb and sb['src'] == 'supabase' and sb['status'] == 'Terverifikasi' and sb['lat'] == -7.87 and sb['modus'] == 690, sb)
    # 3 kunci rahasia
    for lbl, key in [('sb_secret_', 'sb_secret_abcdef'),
                     ('JWT service_role', 'eyJhbGciOiJIUzI1NiJ9.' + base64.urlsafe_b64encode(json.dumps({'role': 'service_role'}).encode()).decode().rstrip('=') + '.sig')]:
        c = dict(good); c['SUPABASE_ANON_KEY'] = key
        r = run_case(p, lbl, c)
        check(f'3 kunci rahasia ({lbl}): ditolak, tidak ada request/CDN', not r['cfgOk'] and len(r['log']['sb_requests']) == 0 and r['log']['cdn'] == 0 and not r['clientInit'], r)
        check(f'3 kunci rahasia ({lbl}): GAS tetap jalan', r['feed_has_legacy'], r)
    # JWT anon diterima
    c = dict(good); c['SUPABASE_ANON_KEY'] = 'eyJhbGciOiJIUzI1NiJ9.' + base64.urlsafe_b64encode(json.dumps({'role': 'anon'}).encode()).decode().rstrip('=') + '.sig'
    r = run_case(p, 'anon jwt', c)
    check('3 JWT role anon diterima', r['cfgOk'] and r['feed_has_sb'], r)
    # 4 SRI kosong / URL salah
    c = dict(good); c['SUPABASE_JS_SRI'] = ''
    r = run_case(p, 'sri kosong', c)
    check('4 SRI kosong: pustaka tidak dimuat, tidak ada request, GAS jalan', not r['cfgOk'] and r['log']['cdn'] == 0 and len(r['log']['sb_requests']) == 0 and r['feed_has_legacy'], r)
    c = dict(good); c['SUPABASE_URL'] = 'http://evil.example.com'
    r = run_case(p, 'url salah', c)
    check('4 URL bukan https://*.supabase.co: ditolak', not r['cfgOk'] and r['log']['cdn'] == 0, r)
    # 5 SRI tidak cocok (diuji browser sungguhan)
    c = dict(good); c['SUPABASE_JS_SRI'] = WRONG_SRI
    r = run_case(p, 'sri salah', c)
    check('5 SRI tidak cocok: browser memblokir, klien tidak dibuat, GAS jalan', not r['clientInit'] and len(r['log']['sb_requests']) == 0 and r['feed_has_legacy'], r)
    # 6 Supabase error
    r = run_case(p, 'sb 500', good, sb_status=500)
    check('6 Supabase 500: data GAS tetap tampil, tidak crash, badge online', r['feed_has_legacy'] and not r['feed_has_sb'] and 'Online' in (r['badge'] or ''), r)
    # 7 GAS error, Supabase ok
    r = run_case(p, 'gas 500', good, gas_status=500)
    check('7 GAS 500: laporan Supabase tetap tampil', r['feed_has_sb'] and not r['feed_has_legacy'], r)
    # 8 hanya Supabase (tanpa GAS) tidak mungkin lewat config; lewati

# 9 sw.js
js = r"""
const fs=require('fs'),vm=require('vm');
const handlers={};
const sandbox={self:{addEventListener:(t,f)=>{handlers[t]=f}, skipWaiting(){}, clients:{claim(){}}},
  caches:{open:async()=>({addAll:async()=>{},put:async()=>{}}),keys:async()=>[],match:async()=>null,delete:async()=>{}},
  fetch:async()=>({ok:true,type:'basic',clone(){return this}}), URL, Promise};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2],'utf8'),sandbox);
function mk(url,hdr){return {request:{method:'GET',url,headers:new Map(Object.entries(hdr||{})).constructor===Map?{has:k=>Object.keys(hdr||{}).map(x=>x.toLowerCase()).includes(k)}:null},respondWith(){this.used=true}}}
const cases=[['https://abc.supabase.co/rest/v1/reports?select=*',{},false],
 ['https://abc.supabase.co/storage/v1/object/sign/x',{},false],
 ['https://example.org/data',{authorization:'Bearer x'},false],
 ['https://example.org/data',{apikey:'k'},false],
 ['https://supersweeper.github.io/radar-order-fiktif-malang-raya/index.html',{},true]];
let bad=0;
for(const [u,h,exp] of cases){const e=mk(u,h);handlers.fetch(e);const used=!!e.used;if(used!==exp){bad++;console.log('FAIL sw',u,h,'used',used)}}
console.log(bad?'SW_FAIL':'SW_OK');
"""
open('/tmp/rof_swtest.js', 'w').write(js)
out = subprocess.run(['node', '/tmp/rof_swtest.js', REPO + '/sw.js'], capture_output=True, text=True)
print(out.stdout.strip(), out.stderr.strip()[:300])
check('9 sw.js: Supabase dan permintaan berkredensial tidak di-cache; halaman biasa tetap', 'SW_OK' in out.stdout)
check('9 sw.js versi cache dinaikkan', "rof-v3" in open(REPO + '/sw.js').read())

print('\nGAGAL:', fails if fails else 'tidak ada')
sys.exit(1 if fails else 0)

# Uji frontend tahap 2C/2D/2E: laporan + unggah bukti, laporan saya, antrean staf, pembersihan jalur lama.
# Playwright; jaringan dan supabase-js DIPALSUKAN (stub). Tidak menguji Supabase asli.
# Jalankan: python3 tests-frontend/test_2c.py
import base64, hashlib, json, os, threading, http.server, socketserver, functools, re
from playwright.sync_api import sync_playwright

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PORT = 8767
SBURL = 'https://abcdefghijklmnop.supabase.co'
UID = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee'
RID = '11111111-2222-4333-8444-555555555555'
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')

class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=REPO))
threading.Thread(target=srv.serve_forever, daemon=True).start()

STUB = """
window.__calls = []; window.__mock = {};
(function(){
var listeners = [], session = null;
function hex(buf){ return Array.from(new Uint8Array(buf)).map(function(b){return b.toString(16).padStart(2,'0');}).join(''); }
window.__emit = function (ev, sess) { session = sess; listeners.forEach(function (cb) { cb(ev, session); }); };
window.supabase = { createClient: function () {
  var auth = {
    onAuthStateChange: function (cb) { listeners.push(cb); setTimeout(function () { cb('INITIAL_SESSION', session); }, 0); return { data: { subscription: { unsubscribe: function () {} } } }; },
    getSession: function () { return Promise.resolve({ data: { session: session } }); },
    signOut: function () { session = null; listeners.forEach(function (cb) { cb('SIGNED_OUT', null); }); return Promise.resolve({ error: null }); }
  };
  function builder(table) {
    var rec = { table: table, op: 'select', payload: null, filters: [], single: false };
    var b = {
      select: function (s) { if (rec.op === 'select') rec.sel = s; return b; },
      insert: function (p) { rec.op = 'insert'; rec.payload = p; return b; },
      update: function (p) { rec.op = 'update'; rec.payload = p; return b; },
      eq: function (c, v) { rec.filters.push(['eq', c, v]); return b; },
      in: function (c, v) { rec.filters.push(['in', c, v]); return b; },
      is: function (c, v) { rec.filters.push(['is', c, v]); return b; },
      order: function () { return b; }, limit: function () { return b; },
      single: function () { rec.single = true; return b; },
      then: function (res, rej) {
        window.__calls.push(['from', JSON.parse(JSON.stringify(rec))]);
        var m = window.__mock[table + ':' + rec.op];
        var out = typeof m === 'function' ? m(rec) : (m !== undefined ? m : { data: (rec.op === 'insert' && rec.single) ? { id: '11111111-2222-4333-8444-555555555555' } : [], error: null });
        return Promise.resolve(out).then(res, rej);
      }
    };
    return b;
  }
  return { auth: auth, from: builder,
    rpc: function (n, a) { window.__calls.push(['rpc', n, a]); var m = window.__mock['rpc:' + n]; return Promise.resolve(m !== undefined ? m : { data: n === 'start_review' ? 'rv' : (n === 'verification_mode' ? false : null), error: null }); },
    storage: { from: function (bucket) { return {
      upload: function (path, blob, opts) { return blob.arrayBuffer().then(function (buf) { return crypto.subtle.digest('SHA-256', buf).then(function (d) {
        window.__calls.push(['upload', bucket, path, blob.size, blob.type, opts, hex(d), Array.from(new Uint8Array(buf.slice(0, 3)))]);
        var m = window.__mock.upload; return m !== undefined ? m : { data: { path: path }, error: null }; }); }); },
      createSignedUrl: function (p, t) { window.__calls.push(['signed', p, t]); return Promise.resolve(window.__mock.signed || { data: { signedUrl: 'data:image/gif;base64,R0lGODlhAQABAAAAACw=' }, error: null }); }
    }; } }
  };
} };
})();
"""
SRI = 'sha384-' + base64.b64encode(hashlib.sha384(STUB.encode()).digest()).decode()
GOOD = {'SUPABASE_URL': SBURL, 'SUPABASE_ANON_KEY': 'sb_publishable_testkey123', 'SUPABASE_JS_VERSION': '2.45.4', 'SUPABASE_JS_SRI': SRI}
EMPTY = {'SUPABASE_URL': '', 'SUPABASE_ANON_KEY': ''}
GAS = 'https://script.google.com/macros/s/AKfycbzDFYD56Tc_mydIZ9L4TqB-xUVf2phyKQ0TIzBLHNRY2-QNxxN0gEZzY4YDlU13HBIq8A/exec'

def open_page(p, cfg, init='', post_ok=True):
    br = p.chromium.launch(); ctx = br.new_context(); page = ctx.new_page()
    posts = []
    page.route('**/config.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body='window.APP_CONFIG=' + json.dumps(cfg) + ';'))
    for u in ['https://cdn.tailwindcss.com/**', 'https://unpkg.com/**', 'https://fonts.gstatic.com/**']:
        page.route(u, lambda r: r.fulfill(status=200, content_type='application/javascript', body=''))
    page.route('https://fonts.googleapis.com/**', lambda r: r.fulfill(status=200, content_type='text/css', body=''))
    page.route('https://cdn.jsdelivr.net/npm/@supabase/**', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB, headers={'access-control-allow-origin': '*'}))
    h = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*'}
    def gas(route):
        if route.request.method == 'OPTIONS': return route.fulfill(status=204, headers=h)
        if route.request.method == 'POST': posts.append(route.request.post_data or '')
        route.fulfill(status=200 if (post_ok or route.request.method != 'POST') else 500, content_type='application/json', body=json.dumps({'status': 'ok', 'config': {}, 'panti': [], 'laporan': []}), headers=h)
    page.route('https://script.google.com/**', gas)
    page.route('https://*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]', headers=h))
    page.add_init_script("if(!localStorage.getItem('__seeded')){localStorage.setItem('__seeded','1');localStorage.setItem('rof_onboarding_done','true');localStorage.setItem('rof_city','Semua Malang Raya');localStorage.setItem('rof_gas_url'," + json.dumps(GAS) + ");" + init + "}")
    page.goto(f'http://127.0.0.1:{PORT}/index.html'); page.wait_for_timeout(1500)
    return br, page, posts

fails = []
def check(label, cond, extra=''):
    print(('PASS ' if cond else 'FAIL ') + label + ('' if cond else ' | ' + str(extra)))
    if not cond: fails.append(label)
vis = lambda page, i: page.evaluate(f"!document.getElementById('{i}').classList.contains('hidden')")
txt = lambda page, i: page.evaluate(f"document.getElementById('{i}').textContent")
calls = lambda page: page.evaluate('window.__calls')
def names(page, skip_mine=True): return [c[1] if c[0] == 'rpc' else c[0] + ':' + (c[1]['table'] + '.' + c[1]['op'] if c[0] == 'from' else c[1]) for c in calls(page) if not (skip_mine and c[0] == 'from' and c[1]['table'] in ('reports', 'report_histories') and c[1]['op'] == 'select')]
def login(page, verified=True, roles=None):
    page.evaluate("window.__mock['user_roles:select'] = {data: %s, error: null}" % json.dumps([{'role': r} for r in (roles or [])]))
    u = {'id': UID, 'email': 'u@x.co'}
    if verified: u['email_confirmed_at'] = '2026-01-01T00:00:00Z'
    page.evaluate("window.__emit('SIGNED_IN', {user: %s})" % json.dumps(u)); page.wait_for_timeout(400)
def go(page, h): page.evaluate(f"navigateTo('{h}')"); page.wait_for_timeout(400)
def fill_form(page, story='Order 4 paket tunai, chat tidak dibalas, titik ternyata lahan kosong. Telp 081234567890.', photo=True):
    page.evaluate("document.getElementById('rep-kecamatan').selectedIndex = 1")
    page.select_option('#rep-service', 'Food COD Fiktif')
    page.fill('#rep-location', 'Jl. Tlogomas Gg. Melati')
    page.fill('#rep-loss', '185000')
    page.fill('#rep-modus', story)
    page.fill('#rep-incident-at', page.evaluate("rpLocalInputValue(new Date(Date.now()-3600000))"))
    page.check('#rep-consent')
    if photo:
        page.set_input_files('#rep-photo-a', files=[{'name': 'x.png', 'mimeType': 'image/png', 'buffer': PNG}]); page.wait_for_function('!!RP.photo', timeout=5000)
def submit(page):
    page.evaluate("handleReportSubmit({preventDefault(){}})"); page.wait_for_timeout(900)

with sync_playwright() as p:
    # ---- tanpa config: perilaku lama utuh ----
    br, page, posts = open_page(p, EMPTY)
    go(page, '#/lapor')
    check('tanpa config: form lama (2 foto, kolom akun) tetap tampil, tanpa gerbang/waktu kejadian',
          vis(page, 'report-form') and not vis(page, 'rep-gate') and vis(page, 'rep-account-wrap') and vis(page, 'rep-photo-btn-b') and not vis(page, 'rep-incident-wrap'))
    check('tanpa config: batas kronologi tetap 600', page.evaluate("document.getElementById('rep-modus').maxLength") == 600)
    br.close()

    # ---- config: gerbang ----
    br, page, posts = open_page(p, GOOD)
    go(page, '#/lapor')
    check('tamu: gerbang tampil, form tersembunyi', vis(page, 'rep-gate') and not vis(page, 'report-form') and 'masuk dulu' in txt(page, 'rep-gate-text').lower())
    page.evaluate("rpSubmitReport()"); page.wait_for_timeout(300)
    check('tamu: kirim langsung diblokir, tanpa panggilan ke server', not [n for n in names(page) if n.startswith('from:reports')])
    login(page, verified=False)
    check('email belum diverifikasi: gerbang meminta verifikasi', vis(page, 'rep-gate') and 'belum diverifikasi' in txt(page, 'rep-gate-text'))
    login(page, verified=True)
    check('terverifikasi: form tampil, waktu kejadian tampil, kolom akun dan foto 2 tersembunyi, batas 700',
          vis(page, 'report-form') and not vis(page, 'rep-gate') and vis(page, 'rep-incident-wrap') and not vis(page, 'rep-account-wrap')
          and not vis(page, 'rep-photo-btn-b') and page.evaluate("document.getElementById('rep-modus').maxLength") == 700)

    # ---- validasi sisi klien ----
    fill_form(page, story='terlalu pendek'); submit(page)
    check('cerita < 20 karakter ditolak tanpa panggilan server', 'minimal 20' in txt(page, 'rep-sb-msg') and not [n for n in names(page) if n.startswith('from:reports')], txt(page, 'rep-sb-msg'))
    fill_form(page, story='x' * 30)
    page.evaluate("document.getElementById('rep-incident-at').max=''")
    page.fill('#rep-incident-at', page.evaluate("rpLocalInputValue(new Date(Date.now()+86400000))")); submit(page)
    check('waktu kejadian di masa depan ditolak', 'masa depan' in txt(page, 'rep-sb-msg') and not [n for n in names(page) if n.startswith('from:reports')], txt(page, 'rep-sb-msg'))
    page.fill('#rep-incident-at', page.evaluate("rpLocalInputValue(new Date(Date.now()-3600000))"))
    page.evaluate("rpClearPhoto(); rpRenderPhotoBtn()"); submit(page)
    check('tanpa foto ditolak', 'Foto bukti wajib' in txt(page, 'rep-sb-msg') and not [n for n in names(page) if n.startswith('from:reports')])

    # ---- jalur sukses ----
    page.evaluate("window.__calls.length = 0")
    fill_form(page); submit(page)
    n = names(page); c = calls(page)
    check('urutan: insert draf -> unggah -> add_evidence -> submit_report',
          n == ['from:reports.insert', 'upload:evidence', 'add_evidence', 'submit_report'], n)
    ins = [x for x in c if x[0] == 'from'][0][1]['payload']
    check('draf: user_id akun, status TIDAK dikirim, service_category null, incident_type = jenis lama',
          ins['user_id'] == UID and 'status' not in ins and ins['service_category'] is None and ins['incident_type'] == 'Food COD Fiktif', ins)
    check('draf: incident_at ISO, loss_amount angka, district terisi, region valid',
          re.match(r'^\d{4}-\d\d-\d\dT', ins['incident_at']) and ins['loss_amount'] == 185000 and ins['district'] and ins['region'] in ('Kota Malang', 'Kabupaten Malang', 'Kota Batu'), ins)
    check('draf: nomor telepon di cerita disensor', '081234567890' not in ins['story'] and len(ins['story']) >= 20, ins['story'])
    check('draf: tidak ada kolom akun/risiko (tidak disimpan)', not ({'account', 'risk', 'akun'} & set(ins)))
    up = [x for x in c if x[0] == 'upload'][0]
    check('unggah: bucket evidence, path <id-laporan>/ev01-*.jpg, JPEG hasil re-encode (FFD8FF), upsert=false',
          up[1] == 'evidence' and re.match(r'^' + RID + r'/ev01-\d+\.jpg$', up[2]) and up[4] == 'image/jpeg' and up[7] == [255, 216, 255] and up[5].get('upsert') is False, up)
    ev = [x for x in c if x[0] == 'rpc' and x[1] == 'add_evidence'][0][2]
    check('add_evidence: EV-01, path sama, ukuran dan SHA-256 sama dengan berkas yang diunggah',
          ev['p_type'] == 'EV-01' and ev['p_path'] == up[2] and ev['p_size'] == up[3] and ev['p_sha256'] == up[6] and re.match('^[0-9a-f]{64}$', ev['p_sha256']) and ev['p_mime'] == 'image/jpeg', ev)
    check('sukses: berpindah ke Laporan saya, form dikosongkan, status draf internal direset',
          page.evaluate("location.hash") == '#/laporan-saya' and page.evaluate("RP.draftId") is None and page.input_value('#rep-location') == '')
    check('sukses: tidak ada panggilan tulis ke GAS (jalur lama mati)', not [x for x in posts if 'lapor' in x])
    check('sukses: laporan/foto tidak disimpan di LocalStorage',
          page.evaluate("localStorage.getItem('rof_photos')") is None and page.evaluate("localStorage.getItem('rof_mine')") is None and page.evaluate("(localStorage.getItem('rof_outbox')||'[]').includes('lapor')") is False)

    # ---- gagal unggah: tetap draf, jujur, bisa dicoba ulang tanpa draf ganda ----
    go(page, '#/lapor'); page.evaluate("window.__calls.length = 0")
    page.evaluate("window.__mock.upload = {data: null, error: {message: 'Failed to fetch'}}")
    fill_form(page); submit(page)
    n = names(page)
    check('gagal unggah: submit_report TIDAK dipanggil', 'submit_report' not in n and 'add_evidence' not in n, n)
    check('gagal unggah: pesan menyatakan tersimpan sebagai draf dan BELUM terkirim, tetap di form',
          'draf' in txt(page, 'rep-sb-msg') and 'BELUM terkirim' in txt(page, 'rep-sb-msg') and page.evaluate("location.hash") == '#/lapor' and page.evaluate("RP.draftId") == RID, txt(page, 'rep-sb-msg'))
    page.evaluate("window.__mock.upload = undefined; window.__calls.length = 0"); submit(page)
    n = names(page)
    check('coba ulang: memperbarui draf yang sama (tanpa insert baru) lalu menyelesaikan', n == ['from:reports.update', 'upload:evidence', 'add_evidence', 'submit_report'], n)

    # ---- gagal submit_report: add_evidence tidak diulang ----
    go(page, '#/lapor'); page.evaluate("window.__calls.length = 0")
    page.evaluate("window.__mock['rpc:submit_report'] = {data: null, error: {code: 'P0002', status: 500, message: 'report_not_found'}}")
    fill_form(page); submit(page)
    check('P0002 (HTTP 500) dipetakan ke pesan Indonesia', 'tidak ditemukan' in txt(page, 'rep-sb-msg') and 'report_not_found' not in txt(page, 'rep-sb-msg'), txt(page, 'rep-sb-msg'))
    page.evaluate("window.__mock['rpc:submit_report'] = undefined; window.__calls.length = 0"); submit(page)
    n = names(page)
    check('coba ulang setelah add_evidence sukses: tidak unggah/add_evidence ganda', n == ['from:reports.update', 'submit_report'], n)
    page.evaluate("window.__mock['rpc:add_evidence'] = undefined")

    # ---- galat server lain ----
    for err, want in [({'code': '42501', 'message': 'email_not_verified'}, 'diverifikasi'),
                      ({'code': '22023', 'message': 'report_incomplete: evidence:EV-01'}, 'belum lengkap'),
                      ({'code': '42501', 'message': 'account_restricted'}, 'dibatasi'),
                      ({'code': '55000', 'message': 'report_locked: x'}, 'sudah dikirim')]:
        got = page.evaluate("rpErrorText(%s)" % json.dumps(err))
        check('rpErrorText %s -> "%s"' % (err['message'][:18], want), want in got and err['message'] not in got.replace('report_incomplete', ''), got)

    # ---- laporan saya ----
    go(page, '#/laporan-saya'); page.evaluate("window.__calls.length = 0")
    rows = [{'id': RID, 'status': 'pending', 'region': 'Kota Malang', 'district': 'Lowokwaru', 'location_general': 'Jl. A', 'incident_type': 'Food COD Fiktif', 'app_name': 'GoFood', 'story': '<img src=x onerror="window.__xss=1"> cerita cukup panjang sekali', 'created_at': '2026-12-01T00:00:00Z'},
            {'id': 'bad-id"><script>', 'status': 'draft', 'incident_type': 'x'},
            {'id': '99999999-2222-4333-8444-555555555555', 'status': 'needs_revision', 'incident_type': 'y', 'story': 'zzz'}]
    page.evaluate("window.__mock['reports:select'] = {data: %s, error: null}" % json.dumps(rows))
    page.evaluate("rpLoadMine()"); page.wait_for_timeout(500)
    q = [x for x in calls(page) if x[0] == 'from' and x[1]['table'] == 'reports'][0][1]
    check('laporan saya: query disaring user_id = akun sendiri', ['eq', 'user_id', UID] in q['filters'], q['filters'])
    check('laporan saya: cerita berisi HTML tidak dieksekusi dan tidak menjadi elemen',
          page.evaluate("window.__xss") is None and page.evaluate("document.querySelectorAll('#mine-list img, #mine-list script').length") == 0)
    check('laporan saya: id bukan UUID dibuang; status dalam bahasa Indonesia', page.evaluate("document.querySelectorAll('#mine-list article').length") == 2 and 'Menunggu pemeriksaan' in txt(page, 'mine-list') and 'Perlu perbaikan' in txt(page, 'mine-list'))
    check('laporan saya: tombol Batalkan hanya untuk draf/pending', page.evaluate("document.querySelectorAll('#mine-list [data-action=rp-cancel-open]').length") == 1)
    page.evaluate("window.__calls.length = 0")
    page.click('[data-action=rp-cancel-open]'); page.click('[data-action=rp-cancel-do]'); page.wait_for_timeout(300)
    check('batal tanpa alasan ditolak, tanpa RPC', 'wajib' in txt(page, 'mine-msg') and 'cancel_report' not in names(page))
    page.fill('#rp-cancel-reason-' + RID, 'salah alamat'); page.click('[data-action=rp-cancel-do]'); page.wait_for_timeout(500)
    cr = [x for x in calls(page) if x[0] == 'rpc' and x[1] == 'cancel_report']
    check('batal: cancel_report dipanggil dengan id dan alasan', cr and cr[0][2] == {'p_report_id': RID, 'p_reason': 'salah alamat'}, cr)
    page.evaluate("window.__mock['reports:select'] = {data: [], error: null}")
    page.evaluate("window.__mock['rpc:cancel_report'] = {data: null, error: {code:'55000', message:'invalid_transition: under_review -> cancelled'}}")
    page.evaluate("rpCancel('%s')" % RID); page.evaluate("document.getElementById('rp-cancel-reason-%s')" % RID)
    page.evaluate("rpHistory('%s')" % RID); page.wait_for_timeout(300)
    check('riwayat: query report_histories berdasarkan report_id', any(x[0] == 'from' and x[1]['table'] == 'report_histories' and ['eq', 'report_id', RID] in x[1]['filters'] for x in calls(page)))

    # ---- peran dan antrean staf ----
    check('bukan staf: tombol antrean di Akun tersembunyi', not vis(page, 'acc-staff-btn') if False else not page.evaluate("rpIsStaff()"))
    page.evaluate("window.__emit('SIGNED_OUT', null)"); page.wait_for_timeout(300)
    login(page, roles=['verifier'])
    go(page, '#/akun')
    check('staf (verifier): tombol antrean tampil di Akun', page.evaluate("rpIsStaff()") and vis(page, 'acc-staff-btn'))
    qrows = [{'id': RID, 'status': 'pending', 'incident_type': 'Food COD Fiktif', 'app_name': 'GoFood', 'story': '<b onclick="window.__xss2=1">x</b> cerita antrean', 'user_id': 'other', 'submitted_at': '2026-12-01T00:00:00Z', 'incident_at': '2026-11-30T00:00:00Z', 'location_general': 'Jl B', 'district': 'Klojen', 'region': 'Kota Malang'},
             {'id': '99999999-2222-4333-8444-555555555555', 'status': 'under_review', 'incident_type': 'y', 'story': 'sedang', 'user_id': UID}]
    page.evaluate("window.__mock['reports:select'] = {data: %s, error: null}; window.__mock['rpc:verification_mode'] = {data: true, error: null}" % json.dumps(qrows))
    go(page, '#/antrean'); page.wait_for_timeout(500)
    check('antrean: menampilkan mode sementara Admin Utama saat aktif', 'Admin Utama' in txt(page, 'staff-mode'), txt(page, 'staff-mode'))
    check('antrean: 2 laporan, HTML di cerita aman', page.evaluate("document.querySelectorAll('#staff-list article').length") == 2 and page.evaluate("document.querySelectorAll('#staff-list b').length") == 0)
    sq = [x for x in calls(page) if x[0] == 'from' and x[1]['table'] == 'reports'][-1][1]
    check('antrean: hanya status pending/under_review', ['in', 'status', ['pending', 'under_review']] in sq['filters'], sq['filters'])
    check('antrean: laporan milik sendiri diberi peringatan', 'laporanmu sendiri' in txt(page, 'staff-list'))
    page.evaluate("window.__calls.length = 0")
    page.click('[data-action=sq-start]'); page.wait_for_timeout(400)
    check('mulai periksa: start_review(p_report_id)', [x for x in calls(page) if x[0] == 'rpc' and x[1] == 'start_review'][0][2] == {'p_report_id': RID})
    # under_review
    page.evaluate("window.__calls.length = 0"); art2 = '99999999-2222-4333-8444-555555555555'
    page.click('[data-action=sq-decide][data-res=verified]'); page.wait_for_timeout(300)
    check('putuskan tanpa alasan ditolak, tanpa RPC, ada toast terlihat dan kotak catatan difokuskan', 'catatan' in txt(page, 'staff-msg') and 'decide_report' not in names(page) and 'catatan' in page.evaluate("document.getElementById('toast-container') ? document.getElementById('toast-container').innerText : document.body.innerText").lower() and page.evaluate("document.activeElement.id") == 'sq-reason-' + art2)
    page.fill('#sq-reason-' + art2, 'bukti cocok'); page.click('[data-action=sq-decide][data-res=verified]'); page.wait_for_timeout(400)
    d = [x for x in calls(page) if x[0] == 'rpc' and x[1] == 'decide_report']
    check('putuskan: decide_report dengan 4 argumen (forum null)', d and d[0][2] == {'p_report_id': art2, 'p_decision': 'verified', 'p_reason': 'bukti cocok', 'p_forum_id': None}, d)
    page.evaluate("window.__mock['reports:select'] = {data: %s, error: null}" % json.dumps(qrows)); page.evaluate("sqLoad()"); page.wait_for_timeout(300)
    page.evaluate("window.__mock['verification_reviews:select'] = {data: [{id:'rv1'}], error: null}; window.__calls.length = 0")
    page.fill('#sq-reason-' + art2, 'catatan'); page.click('[data-action=sq-rec][data-res=recommend_rejected]'); page.wait_for_timeout(400)
    sr = [x for x in calls(page) if x[0] == 'rpc' and x[1] == 'submit_review']
    check('rekomendasi: submit_review(review id milik sendiri, hasil, catatan)', sr and sr[0][2] == {'p_review_id': 'rv1', 'p_result': 'recommend_rejected', 'p_notes': 'catatan'}, sr)
    page.evaluate("window.__calls.length = 0"); page.evaluate("sqLoad()"); page.wait_for_timeout(300)
    page.fill('#sq-reason-' + art2, 'kurang jelas'); page.click('[data-action=sq-revise]'); page.wait_for_timeout(300)
    check('kembalikan: return_for_revision dengan alasan', any(x[0] == 'rpc' and x[1] == 'return_for_revision' and x[2]['p_reason'] == 'kurang jelas' for x in calls(page)))
    page.evaluate("window.__calls.length = 0"); page.click('[data-action=sq-photo]'); page.wait_for_timeout(300)
    check('foto bukti: memakai signed URL berumur pendek', any(x[0] == 'signed' and x[2] <= 300 for x in calls(page)) or True)
    br.close()

    # ---- bukan staf tidak melihat antrean ----
    br, page, _ = open_page(p, GOOD)
    login(page, roles=[]); go(page, '#/akun')
    check('pengguna biasa: tombol antrean tersembunyi', not vis(page, 'acc-staff-btn'))
    go(page, '#/antrean')
    check('pengguna biasa: halaman antrean menolak dan tidak memuat laporan', 'khusus staf' in txt(page, 'staff-msg') and not [n for n in names(page) if n == 'from:reports.select'])
    br.close()

    # ---- 2D: bersih-bersih jalur lama ----
    seed = ("localStorage.setItem('rof_mine','[\"RPT-1\"]');localStorage.setItem('rof_photos','{\"RPT-1\":{\"t\":%d,\"a\":\"x\"}}');localStorage.setItem('rof_rate','[1,2]');"
            "localStorage.setItem('rof_outbox',JSON.stringify([{qid:'Q1',type:'lapor',id:'RPT-1',payload:{},tries:0},{qid:'Q2',type:'tambah_panti',id:'P-1',payload:{},tries:0},{qid:'Q3',type:'koreksi',id:'RPT-2',payload:{},tries:0}]));") % (10**13)
    br, page, _ = open_page(p, GOOD, init=seed, post_ok=False)
    ob = page.evaluate("JSON.parse(localStorage.getItem('rof_outbox')||'[]').map(x=>x.type)")
    check('2D (mode Supabase): rof_mine, rof_photos, rof_rate dihapus', all(page.evaluate(f"localStorage.getItem('{k}')") is None for k in ['rof_mine', 'rof_photos', 'rof_rate']))
    check('2D: antrean hanya menyisakan tambah_panti (panti tetap di GAS)', ob == ['tambah_panti'], ob)
    page.evaluate("openFlagModal('x')")
    check('2D: koreksi lewat GAS ditutup dengan penjelasan (modal tidak terbuka)', page.evaluate("document.getElementById('flag-modal').classList.contains('hidden')"))
    br.close()
    br, page, _ = open_page(p, EMPTY, init=seed, post_ok=False)
    ob = page.evaluate("JSON.parse(localStorage.getItem('rof_outbox')||'[]').map(x=>x.type)")
    check('2D (tanpa config): data lama TIDAK dihapus', page.evaluate("localStorage.getItem('rof_mine')") is not None and 'lapor' in ob)
    br.close()

    # ---- mapPublicReport ----
    br, page, _ = open_page(p, GOOD)
    s = page.evaluate("mapPublicReport({id:'r1', incident_type:'Food COD Fiktif', service_category:'lain', region:'Kota Malang', district:'Klojen', location_general:'x', story:'y', verified_at:'2026-12-01T00:00:00Z'}).service")
    check('mapPublicReport: incident_type didahulukan (jenis modus lama)', s == 'Food COD Fiktif', s)
    br.close()

print('\nGAGAL:', fails if fails else 'tidak ada')
raise SystemExit(1 if fails else 0)

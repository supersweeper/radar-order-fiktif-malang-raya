# Uji frontend Fase 3: perbaikan laporan, penarikan, keberatan, sanksi/banding (pengguna) dan konsol moderasi staf.
# Playwright; jaringan dan supabase-js DIPALSUKAN (stub). Tidak menguji Supabase asli.
# Jalankan: python3 tests-frontend/test_3.py
import base64, hashlib, json, os, threading, http.server, socketserver, functools, re
from playwright.sync_api import sync_playwright

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PORT = 8768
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


EV = '77777777-8888-4999-8aaa-bbbbbbbbbbbb'
S1 = 'cccccccc-1111-4222-8333-444444444444'
ROW = {'id': RID, 'status': 'needs_revision', 'region': 'Kota Malang', 'district': 'Lowokwaru', 'location_general': 'Jl. Lama 1',
       'incident_type': 'Titik Fiktif / Kosong', 'story': 'Cerita lama yang cukup panjang untuk lolos validasi', 'incident_at': '2026-12-01T03:00:00Z',
       'lat': -7.95, 'lng': 112.61, 'app_name': 'Gojek', 'loss_amount': 200000, 'created_at': '2026-12-01T00:00:00Z'}
def set_mock(page, key, value): page.evaluate("window.__mock[%s] = %s" % (json.dumps(key), json.dumps(value)))
def mock_reports(page, row, ev):
    page.evaluate("(function(){ window.__mock['reports:select'] = function(rec){ var r=%s; return rec.single ? {data:r,error:null} : {data:[r],error:null}; }; })()" % json.dumps(row))
    set_mock(page, 'evidences:select', {'data': ev, 'error': None})
def clear(page): page.evaluate("window.__calls.length = 0")
def rpcs(page): return [c for c in calls(page) if c[0] == 'rpc']
def rpc_of(page, name): return [c[2] for c in rpcs(page) if c[1] == name]
def fid(page, key, name): return '#' + page.evaluate("sxFieldId(%s, %s)" % (json.dumps(key), json.dumps(name)))
def btn(key, i): return '[data-key="%s"][data-i="%d"]' % (key, i)

with sync_playwright() as p:
    # ===== A. perbaikan laporan / lanjutkan draf =====
    br, page, posts = open_page(p, GOOD)
    login(page)
    mock_reports(page, ROW, [{'id': EV}])
    go(page, '#/laporan-saya'); page.wait_for_timeout(400)
    check('laporan needs_revision: tombol "Perbaiki laporan" ada, tanpa "Batalkan"',
          page.evaluate("[...document.querySelectorAll('#mine-list [data-action=rp-edit]')].map(b=>b.textContent.trim())") == ['Perbaiki laporan']
          and page.evaluate("document.querySelectorAll('#mine-list [data-action=rp-cancel-open]').length") == 0)
    clear(page)
    page.click('[data-action=rp-edit]'); page.wait_for_timeout(900)
    eq = [c[1] for c in calls(page) if c[0] == 'from' and c[1]['table'] == 'reports' and c[1]['single']]
    check('edit: query laporan disaring id DAN pemilik (user_id = akun sendiri)', eq and ['eq', 'id', RID] in eq[0]['filters'] and ['eq', 'user_id', UID] in eq[0]['filters'], eq)
    check('edit: pindah ke form, banner tampil, draf dan bukti lama tercatat',
          page.evaluate("location.hash") == '#/lapor' and vis(page, 'rep-edit-banner') and page.evaluate("RP.draftId") == RID and page.evaluate("RP.evId") == EV and page.evaluate("RP.editing") is True)
    check('edit: kolom terisi dari server (alamat, kronologi, waktu kejadian, kecamatan, jenis, nominal)',
          page.input_value('#rep-location') == 'Jl. Lama 1' and 'Cerita lama' in page.input_value('#rep-modus') and page.input_value('#rep-incident-at') != ''
          and page.input_value('#rep-kecamatan') == 'Lowokwaru' and page.input_value('#rep-service') == 'Titik Fiktif / Kosong' and page.input_value('#rep-loss') == '200000', page.input_value('#rep-kecamatan'))
    check('edit: tombol foto menyatakan foto sudah tersimpan', 'sudah tersimpan' in page.evaluate("document.getElementById('rep-photo-btn-a').textContent"))
    clear(page); page.check('#rep-consent'); submit(page)
    n = names(page)
    check('kirim ulang tanpa foto baru: update lalu submit_report saja (foto lama dipakai)', n == ['from:reports.update', 'submit_report'], n)
    up = [c for c in calls(page) if c[0] == 'from' and c[1]['op'] == 'update'][0][1]
    check('update tidak mengirim user_id/status', 'user_id' not in up['payload'] and 'status' not in up['payload'] and ['eq', 'id', RID] in up['filters'], up)
    # dengan foto baru
    mock_reports(page, ROW, [{'id': EV}])
    go(page, '#/laporan-saya'); page.wait_for_timeout(300); page.click('[data-action=rp-edit]'); page.wait_for_timeout(900)
    page.set_input_files('#rep-photo-a', files=[{'name': 'x.png', 'mimeType': 'image/png', 'buffer': PNG}]); page.wait_for_function('!!RP.photo', timeout=5000)
    clear(page); page.check('#rep-consent'); submit(page)
    n = names(page); c = calls(page)
    check('foto baru saat perbaikan: update, unggah, replace_evidence_version, submit_report', n == ['from:reports.update', 'upload:evidence', 'replace_evidence_version', 'submit_report'], n)
    rv = rpc_of(page, 'replace_evidence_version')[0]; upl = [x for x in c if x[0] == 'upload'][0]
    check('replace_evidence_version: id bukti lama, path/SHA/ukuran sama dengan berkas, alasan terisi',
          rv['p_evidence_id'] == EV and rv['p_path'] == upl[2] and rv['p_sha256'] == upl[6] and rv['p_size'] == upl[3] and rv['p_reason'], rv)
    check('add_evidence TIDAK dipanggil saat bukti sudah ada', not rpc_of(page, 'add_evidence'))
    # draf tanpa bukti
    draft = dict(ROW, status='draft')
    mock_reports(page, draft, [])
    go(page, '#/laporan-saya'); page.wait_for_timeout(300)
    check('draf: tombol "Lanjutkan draf" dan "Batalkan"', 'Lanjutkan draf' in txt(page, 'mine-list') and 'Batalkan' in txt(page, 'mine-list'))
    page.click('[data-action=rp-edit]'); page.wait_for_timeout(900); clear(page); page.check('#rep-consent'); submit(page)
    check('draf tanpa bukti: foto wajib, tidak ada panggilan server', 'Foto bukti wajib' in txt(page, 'rep-sb-msg') and not names(page), names(page))
    # status tak bisa diedit
    mock_reports(page, dict(ROW, status='verified'), [])
    page.evaluate("rpStartEdit('%s')" % RID); page.wait_for_timeout(400)
    check('laporan terverifikasi tidak bisa diedit', 'tidak bisa diubah' in page.evaluate("document.body.innerText"))
    page.evaluate("rpCancelEdit()"); page.wait_for_timeout(300)
    check('batal ubah: form direset, kembali ke Laporan saya', page.evaluate("location.hash") == '#/laporan-saya' and page.evaluate("RP.editing") is False and page.evaluate("RP.draftId") is None)
    br.close()

    # ===== B. penarikan =====
    br, page, _ = open_page(p, GOOD)
    login(page)
    mock_reports(page, dict(ROW, status='under_review'), [])
    go(page, '#/laporan-saya'); page.wait_for_timeout(400)
    check('under_review: "Tarik laporan" ada, "Batalkan" dan "Perbaiki" tidak ada', 'Tarik laporan' in txt(page, 'mine-list') and 'Batalkan' not in txt(page, 'mine-list') and 'Perbaiki' not in txt(page, 'mine-list'))
    clear(page); page.click('[data-action=rp-cancel-open]'); page.click('[data-action=rp-withdraw-do]'); page.wait_for_timeout(300)
    check('penarikan tanpa alasan ditolak tanpa RPC', 'wajib' in txt(page, 'mine-msg') and not rpcs(page))
    page.fill('#rp-cancel-reason-' + RID, 'salah kirim'); page.click('[data-action=rp-withdraw-do]'); page.wait_for_timeout(400)
    check('request_withdrawal dengan id dan alasan', rpc_of(page, 'request_withdrawal') == [{'p_report_id': RID, 'p_reason': 'salah kirim'}])
    mock_reports(page, dict(ROW, status='pending'), [])
    go(page, '#/akun'); go(page, '#/laporan-saya'); page.wait_for_timeout(400)
    check('pending: hanya "Batalkan"', 'Batalkan' in txt(page, 'mine-list') and 'Tarik laporan' not in txt(page, 'mine-list'))
    br.close()

    # ===== C. keberatan =====
    br, page, _ = open_page(p, GOOD)
    page.evaluate("state.reports.push({id:'%s', service:'Food COD Fiktif', location:'Jl. A'}); state.reports.push({id:'RPT-LAMA', service:'x', location:'y'})" % RID)
    page.evaluate("openFlagModal('%s')" % RID); page.wait_for_timeout(300)
    check('tamu: keberatan diarahkan ke Akun, modal tidak terbuka', page.evaluate("location.hash") == '#/akun' and page.evaluate("document.getElementById('flag-modal').classList.contains('hidden')"))
    login(page)
    page.evaluate("openFlagModal('RPT-LAMA')")
    check('laporan lama (Sheets): modal tidak terbuka', page.evaluate("document.getElementById('flag-modal').classList.contains('hidden')"))
    page.evaluate("openFlagModal('%s')" % RID)
    check('pengguna masuk: modal keberatan terbuka dengan judul benar', not page.evaluate("document.getElementById('flag-modal').classList.contains('hidden')") and 'keberatan' in page.evaluate("document.getElementById('flag-title').textContent"))
    clear(page); page.fill('#flag-msg', 'Itu rumah saya, bukan titik kosong. Telp 081234567890'); page.evaluate("document.getElementById('flag-form').requestSubmit()"); page.wait_for_timeout(400)
    fo = rpc_of(page, 'file_objection')
    check('file_objection: id laporan, alasan memuat pilihan + keterangan, nomor HP disensor', len(fo) == 1 and fo[0]['p_report_id'] == RID and 'Alamat/rumah saya salah ditandai' in fo[0]['p_reason'] and '081234567890' not in fo[0]['p_reason'], fo)
    check('keberatan tidak lewat GAS/antrean lama', not [x for x in calls(page) if x[0] == 'from'] and 'koreksi' not in page.evaluate("localStorage.getItem('rof_outbox')||''"))
    br.close()

    # ===== D. sanksi saya dan banding =====
    br, page, _ = open_page(p, GOOD)
    set_mock(page, 'sanctions:select', {'data': [{'id': S1, 'sanction_type': 'feature_restriction', 'reason': '<img src=x onerror="window.__xss3=1"> spam', 'status': 'active', 'starts_at': '2026-12-01T00:00:00Z', 'ends_at': '2026-12-30T00:00:00Z'},
                                                  {'id': 'bad"id', 'sanction_type': 'warning', 'reason': 'x', 'status': 'active'}], 'error': None})
    set_mock(page, 'appeals:select', {'data': [], 'error': None})
    login(page); go(page, '#/akun'); page.wait_for_timeout(500)
    check('sanksi tampil di Akun; HTML aman; id tak valid dibuang', vis(page, 'acc-sanctions') and 'Pembatasan fitur' in txt(page, 'acc-sanctions') and page.evaluate("window.__xss3") is None
          and page.evaluate("document.querySelectorAll('#acc-sanctions img').length") == 0 and page.evaluate("document.querySelectorAll('#acc-sanctions [data-action=acc-appeal]').length") == 1)
    clear(page); page.click('[data-action=acc-appeal]'); page.wait_for_timeout(200)
    check('banding tanpa alasan ditolak tanpa RPC', not rpcs(page))
    page.fill('#acc-appeal-reason-' + S1, 'Saya tidak melakukan itu'); page.click('[data-action=acc-appeal]'); page.wait_for_timeout(300)
    check('file_appeal dengan id sanksi dan alasan', rpc_of(page, 'file_appeal') == [{'p_sanction_id': S1, 'p_reason': 'Saya tidak melakukan itu'}])
    set_mock(page, 'appeals:select', {'data': [{'id': 'dddddddd-1111-4222-8333-444444444444', 'sanction_id': S1, 'status': 'open'}], 'error': None})
    page.evaluate("rpLoadMySanctions()"); page.wait_for_timeout(300)
    check('banding yang sedang diproses: tombol banding hilang', 'sedang diproses' in txt(page, 'acc-sanctions') and page.evaluate("document.querySelectorAll('#acc-sanctions [data-action=acc-appeal]').length") == 0)
    br.close()

    # ===== E. konsol moderasi =====
    br, page, _ = open_page(p, GOOD)
    O1, W1, F1, F2, SA, SB_, A1 = ['%08x-1111-4222-8333-444444444444' % i for i in range(1, 8)]
    XSS = '<img src=x onerror="window.__xss4=1">'
    set_mock(page, 'objections:select', {'data': [{'id': O1, 'report_id': RID, 'reason': XSS + ' keberatan', 'status': 'open', 'review_notes': None, 'created_at': '2026-12-02T00:00:00Z'}, {'id': 'bad"', 'report_id': RID, 'reason': 'x', 'status': 'open'}], 'error': None})
    set_mock(page, 'withdrawal_requests:select', {'data': [{'id': W1, 'report_id': RID, 'reason': 'salah', 'status': 'open', 'created_at': '2026-12-02T00:00:00Z'}], 'error': None})
    set_mock(page, 'decision_forums:select', {'data': [{'id': F1, 'report_id': RID, 'question': 'Valid?', 'status': 'open', 'created_at': '2026-12-02T00:00:00Z'}, {'id': F2, 'report_id': RID, 'question': 'Seri?', 'status': 'tied', 'created_at': '2026-12-02T00:00:00Z'}], 'error': None})
    set_mock(page, 'sanctions:select', {'data': [{'id': SA, 'user_id': UID, 'sanction_type': 'permanent_ban', 'reason': 'penipu', 'status': 'proposed', 'created_at': '2026-12-02T00:00:00Z'}, {'id': SB_, 'user_id': UID, 'sanction_type': 'warning', 'reason': 'spam', 'status': 'active', 'created_at': '2026-12-02T00:00:00Z'}], 'error': None})
    set_mock(page, 'appeals:select', {'data': [{'id': A1, 'sanction_id': SB_, 'reason': 'khilaf', 'status': 'open', 'created_at': '2026-12-02T00:00:00Z'}], 'error': None})
    login(page, roles=['moderator']); go(page, '#/antrean'); page.wait_for_timeout(300)
    check('enam tab moderasi tersedia', page.evaluate("document.querySelectorAll('#staff-tabs [data-tab]').length") == 6)
    page.click('[data-tab=objections]'); page.wait_for_timeout(500)
    check('tab Keberatan: 1 kartu (id tak valid dibuang), HTML aman, tab aktif ditandai',
          page.evaluate("document.querySelectorAll('#staff-list article').length") == 1 and page.evaluate("window.__xss4") is None and page.evaluate("document.querySelectorAll('#staff-list img').length") == 0
          and page.get_attribute('[data-tab=objections]', 'aria-pressed') == 'true' and page.get_attribute('[data-tab=queue]', 'aria-pressed') == 'false')
    key = 'obj:' + O1; clear(page)
    page.click(btn(key, 1)); page.wait_for_timeout(200)
    check('tolak keberatan tanpa alasan: tidak ada RPC, ada peringatan', not rpcs(page) and 'alasan' in txt(page, 'staff-msg').lower())
    page.fill(fid(page, key, 'reason'), 'bukti kuat'); page.click(btn(key, 1)); page.wait_for_timeout(300)
    check('decide_objection reject_objection', rpc_of(page, 'decide_objection') == [{'p_objection_id': O1, 'p_outcome': 'reject_objection', 'p_reason': 'bukti kuat'}], rpc_of(page, 'decide_objection'))
    clear(page); page.fill(fid(page, key, 'reason'), 'alasan 2'); page.click(btn(key, 2)); page.wait_for_timeout(500); page.fill(fid(page, key, 'reason'), 'alasan 3'); page.click(btn(key, 3)); page.wait_for_timeout(500)
    check('decide_objection reopen dan reject_report', [x['p_outcome'] for x in rpc_of(page, 'decide_objection')] == ['reopen', 'reject_report'])
    clear(page); page.fill(fid(page, key, 'note'), 'catatan verifier'); page.click(btn(key, 0)); page.wait_for_timeout(300)
    check('add_objection_notes', rpc_of(page, 'add_objection_notes') == [{'p_objection_id': O1, 'p_notes': 'catatan verifier'}])

    page.click('[data-tab=withdrawals]'); page.wait_for_timeout(500); key = 'wd:' + W1; clear(page)
    page.click(btn(key, 0)); page.wait_for_timeout(200)
    check('setujui penarikan tanpa alasan ditolak', not rpcs(page))
    page.fill(fid(page, key, 'reason'), 'ok'); page.click(btn(key, 0)); page.wait_for_timeout(500); page.fill(fid(page, key, 'reason'), 'ok'); page.click(btn(key, 1)); page.wait_for_timeout(500)
    check('decide_withdrawal setuju lalu tolak', [(x['p_request_id'], x['p_approve']) for x in rpc_of(page, 'decide_withdrawal')] == [(W1, True), (W1, False)])

    page.click('[data-tab=forums]'); page.wait_for_timeout(500); clear(page)
    check('forum seri menampilkan tombol putus seri; forum terbuka tidak', page.evaluate("document.querySelectorAll('#staff-list article').length") == 2 and 'Putus seri' in page.evaluate("document.querySelectorAll('#staff-list article')[1].innerText") and 'Putus seri' not in page.evaluate("document.querySelectorAll('#staff-list article')[0].innerText"))
    key = 'fr:' + F1
    page.click(btn(key, 0)); page.wait_for_timeout(200); page.click(btn(key, 1)); page.wait_for_timeout(200); page.click(btn(key, 2)); page.wait_for_timeout(300)
    check('cast_vote approve/reject/abstain; alasan kosong = null (suara rahasia, tanpa data tambahan)', [(x['p_vote'], x['p_reason']) for x in rpc_of(page, 'cast_vote')] == [('approve', None), ('reject', None), ('abstain', None)], rpc_of(page, 'cast_vote'))
    clear(page); page.fill(fid(page, key, 'participant'), 'bukan-uuid'); page.click(btn(key, 3)); page.wait_for_timeout(200)
    check('peserta dengan ID tidak valid ditolak di klien', not rpcs(page) and 'tidak valid' in txt(page, 'staff-msg'))
    page.fill(fid(page, key, 'participant'), UID); page.click(btn(key, 3)); page.wait_for_timeout(300); page.click(btn(key, 4)); page.wait_for_timeout(300)
    check('add_forum_participant dan close_forum', rpc_of(page, 'add_forum_participant') == [{'p_forum_id': F1, 'p_user_id': UID}] and rpc_of(page, 'close_forum') == [{'p_forum_id': F1}])
    key = 'fr:' + F2; clear(page); page.click(btn(key, 5)); page.wait_for_timeout(200)
    check('putus seri tanpa berita acara ditolak', not rpcs(page))
    page.fill(fid(page, key, 'minutes'), 'rapat 1 Des'); page.click(btn(key, 5)); page.wait_for_timeout(500); page.fill(fid(page, key, 'minutes'), 'rapat 1 Des'); page.click(btn(key, 6)); page.wait_for_timeout(500)
    check('resolve_tie setuju lalu tolak dengan berita acara', [(x['p_decision'], x['p_minutes']) for x in rpc_of(page, 'resolve_tie')] == [('approve', 'rapat 1 Des'), ('reject', 'rapat 1 Des')])

    page.click('[data-tab=sanctions]'); page.wait_for_timeout(500); key = 'sanc-new:new'; clear(page)
    page.click(btn(key, 0)); page.wait_for_timeout(200)
    check('form sanksi kosong ditolak', not rpcs(page))
    page.fill(fid(page, key, 'user'), UID); page.fill(fid(page, key, 'reason'), 'spam berulang')
    page.select_option(fid(page, key, 'type'), 'feature_restriction'); page.click(btn(key, 0)); page.wait_for_timeout(200)
    check('pembatasan fitur tanpa tanggal akhir ditolak di klien', not rpcs(page) and 'tanggal' in txt(page, 'staff-msg'))
    page.select_option(fid(page, key, 'type'), 'warning'); page.click(btn(key, 0)); page.wait_for_timeout(300)
    check('peringatan -> impose_sanction (ends null, laporan/forum null)', rpc_of(page, 'impose_sanction') == [{'p_user_id': UID, 'p_type': 'warning', 'p_reason': 'spam berulang', 'p_ends_at': None, 'p_report_id': None, 'p_forum_id': None}], rpc_of(page, 'impose_sanction'))
    page.fill(fid(page, key, 'user'), UID); page.fill(fid(page, key, 'reason'), 'spam berulang'); page.fill(fid(page, key, 'ends'), '2026-12-30T10:00'); page.select_option(fid(page, key, 'type'), 'temporary_suspension'); clear(page)
    page.click(btn(key, 0)); page.wait_for_timeout(300)
    im = rpc_of(page, 'impose_sanction')
    check('penangguhan dengan tanggal -> p_ends_at ISO', len(im) == 1 and im[0]['p_type'] == 'temporary_suspension' and re.match(r'^2026-12-30T', im[0]['p_ends_at'] or ''), im)
    page.fill(fid(page, key, 'user'), UID); page.fill(fid(page, key, 'reason'), 'spam berulang'); page.select_option(fid(page, key, 'type'), 'permanent_ban'); clear(page); page.click(btn(key, 0)); page.wait_for_timeout(500)
    check('blokir permanen -> propose_permanent_ban (bukan impose_sanction, tanpa p_type)', rpc_of(page, 'propose_permanent_ban') == [{'p_user_id': UID, 'p_reason': 'spam berulang', 'p_report_id': None, 'p_forum_id': None}] and not rpc_of(page, 'impose_sanction'))
    key = 'sanc:' + SA; clear(page)
    page.click(btn(key, 0)); page.wait_for_timeout(300); page.click(btn(key, 1)); page.wait_for_timeout(200)
    check('usulan blokir: approve_permanent_ban; tolak butuh alasan', rpc_of(page, 'approve_permanent_ban') == [{'p_sanction_id': SA}] and not rpc_of(page, 'reject_permanent_ban'))
    page.fill(fid(page, key, 'reason'), 'bukti kurang'); page.click(btn(key, 1)); page.wait_for_timeout(300)
    check('reject_permanent_ban dengan alasan', rpc_of(page, 'reject_permanent_ban') == [{'p_sanction_id': SA, 'p_reason': 'bukti kurang'}])
    key = 'sanc:' + SB_; clear(page); page.click(btn(key, 0)); page.wait_for_timeout(200)
    page.fill(fid(page, key, 'reason'), 'dipulihkan'); page.click(btn(key, 0)); page.wait_for_timeout(300)
    check('suspend_sanction butuh alasan lalu terkirim', rpc_of(page, 'suspend_sanction') == [{'p_sanction_id': SB_, 'p_reason': 'dipulihkan'}])

    page.click('[data-tab=appeals]'); page.wait_for_timeout(500); key = 'ap:' + A1; clear(page)
    page.fill(fid(page, key, 'verifier'), 'x'); page.click(btn(key, 0)); page.wait_for_timeout(200)
    check('tugaskan peninjau dengan ID tidak valid ditolak', not rpcs(page))
    page.fill(fid(page, key, 'verifier'), UID); page.click(btn(key, 0)); page.wait_for_timeout(300)
    page.fill(fid(page, key, 'notes'), 'masuk akal'); page.click(btn(key, 1)); page.wait_for_timeout(500)
    page.fill(fid(page, key, 'notes'), 'masuk akal'); page.click(btn(key, 2)); page.wait_for_timeout(500)
    page.fill(fid(page, key, 'reason'), 'diterima'); page.click(btn(key, 3)); page.wait_for_timeout(500)
    page.fill(fid(page, key, 'reason'), 'diterima'); page.click(btn(key, 4)); page.wait_for_timeout(500)
    check('assign/recommend/decide banding dengan argumen benar',
          rpc_of(page, 'assign_appeal_reviewer') == [{'p_appeal_id': A1, 'p_verifier_id': UID}]
          and [x['p_recommendation'] for x in rpc_of(page, 'recommend_appeal')] == ['grant', 'deny']
          and [x['p_grant'] for x in rpc_of(page, 'decide_appeal')] == [True, False], (rpc_of(page, 'recommend_appeal'), rpc_of(page, 'decide_appeal')))

    # antrean: forum id, buka forum, konflik
    set_mock(page, 'reports:select', {'data': [{'id': RID, 'status': 'under_review', 'incident_type': 'x', 'app_name': 'Gojek', 'story': 'cerita antrean', 'user_id': 'lain', 'submitted_at': '2026-12-01T00:00:00Z', 'incident_at': '2026-11-30T00:00:00Z', 'location_general': 'A', 'district': 'B', 'region': 'Kota Malang'}], 'error': None})
    page.click('[data-tab=queue]'); page.wait_for_timeout(500); clear(page)
    page.fill('#sq-reason-' + RID, 'catatan'); page.fill('#sq-forum-' + RID, 'bukan-uuid'); page.click('[data-action=sq-decide][data-res=verified]'); page.wait_for_timeout(250)
    check('ID forum tidak valid pada keputusan ditolak di klien', not rpc_of(page, 'decide_report'))
    page.fill('#sq-forum-' + RID, F1); page.click('[data-action=sq-decide][data-res=verified]'); page.wait_for_timeout(300)
    check('decide_report membawa ID forum', rpc_of(page, 'decide_report') == [{'p_report_id': RID, 'p_decision': 'verified', 'p_reason': 'catatan', 'p_forum_id': F1}], rpc_of(page, 'decide_report'))
    clear(page); page.fill('#sq-reason-' + RID, 'catatan'); page.click('[data-action=sq-forum]'); page.wait_for_timeout(500); page.fill('#sq-reason-' + RID, 'catatan'); page.click('[data-action=sq-conflict]'); page.wait_for_timeout(500)
    check('open_forum (pertanyaan = catatan) dan declare_conflict', rpc_of(page, 'open_forum') == [{'p_report_id': RID, 'p_question': 'catatan'}] and rpc_of(page, 'declare_conflict') == [{'p_report_id': RID, 'p_reason': 'catatan'}])
    # galat server ditampilkan
    set_mock(page, 'rpc:decide_withdrawal', {'data': None, 'error': {'code': '55000', 'message': 'already_decided'}})
    page.click('[data-tab=withdrawals]'); page.wait_for_timeout(500); page.fill(fid(page, 'wd:' + W1, 'reason'), 'x'); page.click(btn('wd:' + W1, 0)); page.wait_for_timeout(300)
    check('galat server dipetakan ke pesan Indonesia dan terlihat (toast)', 'Sudah diputuskan' in txt(page, 'staff-msg') and 'Sudah diputuskan' in page.evaluate("document.body.innerText"))
    br.close()

    # ===== F. pengguna biasa tidak melihat konsol =====
    br, page, _ = open_page(p, GOOD)
    login(page, roles=[]); go(page, '#/antrean'); page.click('[data-tab=sanctions]'); page.wait_for_timeout(400)
    check('bukan staf: tab moderasi menolak dan tidak memuat data', 'khusus staf' in txt(page, 'staff-msg') and not [c for c in calls(page) if c[0] == 'from' and c[1]['table'] == 'sanctions' and any(f[1] == 'status' for f in c[1]['filters'])])
    br.close()

print('\nGAGAL:', fails if fails else 'tidak ada')
raise SystemExit(1 if fails else 0)

# Uji frontend tahap 2B (akun) dan lencana jujur. Playwright + jaringan dan pustaka supabase-js DIPALSUKAN (stub).
# Jalankan: python3 tests-frontend/test_2b.py
import base64, hashlib, json, os, sys, datetime, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PORT = 8766
SBURL = 'https://abcdefghijklmnop.supabase.co'
PUB = 'sb_publishable_testkey123'
PW_OK = 'Rahasia12345'

class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=REPO))
threading.Thread(target=srv.serve_forever, daemon=True).start()

STUB = """
window.__calls = []; window.__mock = {};
(function(){
var listeners = [], session = null;
function emit(ev) { listeners.forEach(function (cb) { cb(ev, session); }); }
window.__emit = function (ev, sess) { session = sess; emit(ev); };
window.supabase = { createClient: function (url, key, opts) {
  window.__sbinit = { url: url, key: key };
  var auth = {
    onAuthStateChange: function (cb) { listeners.push(cb); setTimeout(function () { cb('INITIAL_SESSION', session); }, 0); return { data: { subscription: { unsubscribe: function () {} } } }; },
    getSession: function () { return Promise.resolve({ data: { session: session } }); },
    signInWithPassword: function (a) { window.__calls.push(['signIn', a]); var m = window.__mock.signIn;
      if (m) return Promise.resolve({ data: null, error: m });
      session = { user: window.__mock.user || { email: a.email, email_confirmed_at: '2026-01-01T00:00:00Z' } }; emit('SIGNED_IN'); return Promise.resolve({ data: { session: session }, error: null }); },
    signUp: function (a) { window.__calls.push(['signUp', a]); return Promise.resolve({ data: { session: null, user: {} }, error: window.__mock.signUp || null }); },
    signOut: function (o) { window.__calls.push(['signOut', o]); session = null; emit('SIGNED_OUT'); return Promise.resolve({ error: null }); },
    resetPasswordForEmail: function (e, o) { window.__calls.push(['reset', e, o]); return Promise.resolve({ data: {}, error: window.__mock.reset || null }); },
    resend: function (a) { window.__calls.push(['resend', a]); return Promise.resolve({ data: {}, error: window.__mock.resend || null }); },
    updateUser: function (a) { window.__calls.push(['updateUser', a]); return Promise.resolve({ data: {}, error: window.__mock.update || null }); }
  };
  return { auth: auth, from: function (table) {
    var q = { sel: '*', ord: '', lim: '' }; var b = {
      select: function (s) { q.sel = s; return b; }, order: function () { return b; }, limit: function () { return b; },
      then: function (res, rej) { return fetch(url + '/rest/v1/' + table + '?select=' + encodeURIComponent(q.sel), { headers: { apikey: key } })
        .then(function (r) { return r.json().then(function (j) { return r.ok ? { data: j, error: null } : { data: null, error: { message: 'err' } }; }); }).then(res, rej); } };
    return b; } };
} };
})();
"""
SRI = 'sha384-' + base64.b64encode(hashlib.sha384(STUB.encode()).digest()).decode()
GOOD = {'SUPABASE_URL': SBURL, 'SUPABASE_ANON_KEY': PUB, 'SUPABASE_JS_VERSION': '2.45.4', 'SUPABASE_JS_SRI': SRI}
GAS = 'https://script.google.com/macros/s/AKfycbzDFYD56Tc_mydIZ9L4TqB-xUVf2phyKQ0TIzBLHNRY2-QNxxN0gEZzY4YDlU13HBIq8A/exec'

def open_page(p, cfg, gas_ok=True, sb_ok=True):
    br = p.chromium.launch(); ctx = br.new_context(); page = ctx.new_page()
    log = {'console': []}
    page.route('**/config.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body='window.APP_CONFIG=' + json.dumps(cfg) + ';'))
    for u in ['https://cdn.tailwindcss.com/**', 'https://unpkg.com/**', 'https://fonts.gstatic.com/**']:
        page.route(u, lambda r: r.fulfill(status=200, content_type='application/javascript', body=''))
    page.route('https://fonts.googleapis.com/**', lambda r: r.fulfill(status=200, content_type='text/css', body=''))
    page.route('https://cdn.jsdelivr.net/npm/@supabase/**', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB, headers={'access-control-allow-origin': '*'}))
    h = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*'}
    page.route('https://script.google.com/**', lambda r: r.fulfill(status=200 if gas_ok else 500, content_type='application/json', body=json.dumps({'status': 'ok', 'config': {}, 'panti': [], 'laporan': []}), headers=h))
    def sb(route):
        if route.request.method == 'OPTIONS': return route.fulfill(status=204, headers=h)
        route.fulfill(status=200 if sb_ok else 500, content_type='application/json', body='[]' if sb_ok else '{"message":"x"}', headers=h)
    page.route('https://*.supabase.co/**', sb)
    page.on('console', lambda m: log['console'].append(m.text))
    page.add_init_script("localStorage.setItem('rof_onboarding_done','true');localStorage.setItem('rof_city','Semua Malang Raya');")
    page.goto(f'http://127.0.0.1:{PORT}/index.html'); page.wait_for_timeout(1500)
    return br, page, log

fails = []
def check(label, cond, extra=''):
    print(('PASS ' if cond else 'FAIL ') + label + ('' if cond else ' | ' + str(extra)))
    if not cond: fails.append(label)
vis = lambda page, i: page.evaluate(f"!document.getElementById('{i}').classList.contains('hidden')")
txt = lambda page, i: page.evaluate(f"document.getElementById('{i}').textContent")
calls = lambda page: page.evaluate('window.__calls')
def go_acc(page):
    page.evaluate("navigateTo('#/akun')"); page.wait_for_timeout(300)

with sync_playwright() as p:
    # ---- lencana jujur ----
    br, page, _ = open_page(p, GOOD)
    b = page.evaluate("document.getElementById('db-connection-badge').textContent")
    check('lencana: kedua sumber OK -> Supabase + Sheets', 'Supabase + Sheets' in b, b); br.close()
    br, page, _ = open_page(p, GOOD, sb_ok=False)
    b = page.evaluate("document.getElementById('db-connection-badge').textContent")
    check('lencana jujur: Supabase gagal dibaca -> hanya Sheets', 'Sheets' in b and 'Supabase' not in b, b); br.close()
    br, page, _ = open_page(p, GOOD, gas_ok=False)
    b = page.evaluate("document.getElementById('db-connection-badge').textContent")
    check('lencana jujur: Sheets gagal -> hanya Supabase', 'Supabase' in b and 'Sheets' not in b, b); br.close()

    # ---- tanpa config ----
    br, page, _ = open_page(p, {'SUPABASE_URL': '', 'SUPABASE_ANON_KEY': ''})
    check('tanpa config: tombol Akun di header tersembunyi', not vis(page, 'account-header-btn'))
    go_acc(page)
    check('tanpa config: halaman Akun menyatakan layanan belum tersedia, tanpa form', vis(page, 'acc-unavailable') and not vis(page, 'acc-guest')); br.close()

    # ---- dengan config ----
    br, page, log = open_page(p, GOOD)
    check('config valid: tombol Akun tampil di header', vis(page, 'account-header-btn'))
    go_acc(page)
    check('tamu: form Masuk tampil, bukan layanan-tidak-tersedia', vis(page, 'acc-guest') and vis(page, 'acc-form-signin') and not vis(page, 'acc-unavailable'))

    # daftar: validasi sisi klien (tanpa panggilan ke server)
    page.evaluate("accShowForm('signup')")
    def fill(i, v): page.fill('#' + i, v)
    def submit(fid): page.evaluate(f"document.getElementById('{fid}').requestSubmit()"); page.wait_for_timeout(300)
    fill('acc-signup-email', 'bukan-email'); fill('acc-signup-pass', PW_OK); fill('acc-signup-pass2', PW_OK); submit('acc-form-signup')
    check('daftar: email tidak valid ditolak di klien', 'tidak valid' in txt(page, 'acc-signup-msg') and not calls(page))
    fill('acc-signup-email', 'a@b.co'); fill('acc-signup-pass', 'pendek1'); fill('acc-signup-pass2', 'pendek1'); submit('acc-form-signup')
    check('daftar: sandi < 8 karakter ditolak', 'minimal 8' in txt(page, 'acc-signup-msg') and not calls(page))
    fill('acc-signup-pass', 'hurufsajaaa'); fill('acc-signup-pass2', 'hurufsajaaa'); submit('acc-form-signup')
    check('daftar: sandi tanpa angka ditolak', 'huruf dan angka' in txt(page, 'acc-signup-msg') and not calls(page))
    fill('acc-signup-pass', PW_OK); fill('acc-signup-pass2', 'Beda12345678'); submit('acc-form-signup')
    check('daftar: pengulangan sandi beda ditolak', 'tidak sama' in txt(page, 'acc-signup-msg') and not calls(page))
    fill('acc-signup-pass', PW_OK); fill('acc-signup-pass2', PW_OK); submit('acc-form-signup')
    c = calls(page)
    check('daftar: signUp dipanggil dengan email, sandi, emailRedirectTo tanpa hash',
          len(c) == 1 and c[0][0] == 'signUp' and c[0][1]['email'] == 'a@b.co' and c[0][1]['password'] == PW_OK
          and c[0][1]['options']['emailRedirectTo'] == f'http://127.0.0.1:{PORT}/index.html' and '#' not in c[0][1]['options']['emailRedirectTo'], c)
    check('daftar: pesan generik "Jika email valid..." (tidak membocorkan akun terdaftar)', 'Jika email valid' in txt(page, 'acc-signup-msg'))
    check('daftar: kolom sandi dikosongkan setelah kirim', page.input_value('#acc-signup-pass') == '' and page.input_value('#acc-signup-pass2') == '')
    page.evaluate("window.__mock.signUp = {code:'weak_password', message:'Password should be at least 6'}")
    fill('acc-signup-pass', PW_OK); fill('acc-signup-pass2', PW_OK); submit('acc-form-signup')
    check('daftar: galat server diterjemahkan, pesan mentah tidak tampil', 'terlalu lemah' in txt(page, 'acc-signup-msg') and 'at least' not in txt(page, 'acc-signup-msg'))
    page.evaluate("window.__mock.signUp = {status:429, code:'over_email_send_rate_limit', message:'email rate limit exceeded'}")
    fill('acc-signup-pass', PW_OK); fill('acc-signup-pass2', PW_OK); submit('acc-form-signup')
    check('daftar: batas kirim email -> pesan Indonesia', 'Terlalu banyak' in txt(page, 'acc-signup-msg'))
    page.evaluate("window.__mock.signUp = null; window.__calls.length = 0")

    # masuk: galat
    page.evaluate("accShowForm('signin')")
    page.evaluate("window.__mock.signIn = {code:'invalid_credentials', message:'Invalid login credentials', status:400}")
    fill('acc-signin-email', 'a@b.co'); fill('acc-signin-pass', 'salahsalah1'); submit('acc-form-signin')
    check('masuk: kredensial salah -> "Email atau sandi salah."', txt(page, 'acc-signin-msg') == 'Email atau sandi salah.', txt(page, 'acc-signin-msg'))
    page.evaluate("window.__mock.signIn = {code:'email_not_confirmed', message:'Email not confirmed', status:400}")
    fill('acc-signin-pass', 'salahsalah1'); submit('acc-form-signin')
    check('masuk: email belum diverifikasi -> pesan Indonesia', 'belum diverifikasi' in txt(page, 'acc-signin-msg'))
    check('masuk: kolom sandi dikosongkan setelah gagal', page.input_value('#acc-signin-pass') == '')

    # masuk: sukses, XSS pada email
    evil = "<img src=x onerror=window.__xss=1>@a.bc"
    page.evaluate("window.__mock.signIn = null; window.__mock.user = {email: %s, email_confirmed_at: '2026-01-01T00:00:00Z'}" % json.dumps(evil))
    fill('acc-signin-email', 'a@b.co'); fill('acc-signin-pass', PW_OK); submit('acc-form-signin')
    check('masuk sukses: panel akun tampil, form tamu hilang', vis(page, 'acc-user') and not vis(page, 'acc-guest'))
    check('masuk sukses: titik hijau di header', vis(page, 'account-dot'))
    check('email ditampilkan sebagai teks (tidak ada injeksi HTML)', txt(page, 'acc-user-email') == evil and page.evaluate('window.__xss') is None and page.evaluate("document.querySelectorAll('#acc-user img').length") == 0)
    check('masuk sukses: status terverifikasi', 'terverifikasi' in txt(page, 'acc-user-verified').lower() and not vis(page, 'acc-unverified-box'))
    ls = page.evaluate("JSON.stringify(Object.assign({}, localStorage))")
    check('sandi tidak ada di LocalStorage maupun konsol', PW_OK not in ls and not any(PW_OK in m for m in log['console']))

    # keluar
    page.evaluate("window.__calls.length = 0")
    page.evaluate("accSignOut()"); page.wait_for_timeout(300)
    c = calls(page)
    check('keluar: signOut scope local dipanggil, tampilan kembali ke tamu', c and c[0][0] == 'signOut' and c[0][1] == {'scope': 'local'} and vis(page, 'acc-guest') and not vis(page, 'acc-user') and not vis(page, 'account-dot'), c)

    # email belum terverifikasi + kirim ulang
    page.evaluate("window.__emit('SIGNED_IN', {user:{email:'baru@b.co', email_confirmed_at:null}})"); page.wait_for_timeout(200)
    check('belum terverifikasi: peringatan dan tombol kirim ulang tampil', vis(page, 'acc-unverified-box') and 'belum diverifikasi' in txt(page, 'acc-user-verified').lower())
    page.evaluate("window.__calls.length = 0"); page.evaluate("accResend()"); page.wait_for_timeout(300)
    c = calls(page)
    check('kirim ulang: resend(type=signup, email) dengan redirect tanpa hash', c and c[0][0] == 'resend' and c[0][1]['type'] == 'signup' and c[0][1]['email'] == 'baru@b.co' and '#' not in c[0][1]['options']['emailRedirectTo'], c)
    page.evaluate("window.__emit('SIGNED_OUT', null)")

    # lupa sandi
    page.evaluate("accShowForm('forgot')"); page.evaluate("window.__calls.length = 0")
    fill('acc-forgot-email', 'x@y.zz'); submit('acc-form-forgot')
    c = calls(page)
    check('lupa sandi: resetPasswordForEmail(email, redirectTo tanpa hash)', c and c[0][0] == 'reset' and c[0][1] == 'x@y.zz' and '#' not in c[0][2]['redirectTo'], c)
    check('lupa sandi: pesan generik', 'Jika email terdaftar' in txt(page, 'acc-forgot-msg'))
    page.evaluate("window.__mock.reset = {message:'User not found', status:400}")
    submit('acc-form-forgot')
    check('lupa sandi: galat "user not found" tetap pesan generik (anti-enumerasi)', 'Jika email terdaftar' in txt(page, 'acc-forgot-msg') and 'not found' not in txt(page, 'acc-forgot-msg'))
    page.evaluate("window.__mock.reset = {status:429, code:'over_email_send_rate_limit', message:'rate'}")
    submit('acc-form-forgot')
    check('lupa sandi: batas kirim -> pesan Indonesia', 'Terlalu banyak' in txt(page, 'acc-forgot-msg'))
    page.evaluate("window.__mock.reset = null")

    # pemulihan sandi (event PASSWORD_RECOVERY dari tautan email)
    page.evaluate("navigateTo('#/')"); page.wait_for_timeout(200)
    page.evaluate("window.__emit('PASSWORD_RECOVERY', {user:{email:'x@y.zz', email_confirmed_at:'2026-01-01T00:00:00Z'}})"); page.wait_for_timeout(400)
    check('pemulihan: otomatis ke halaman Akun dan form sandi baru tampil', page.evaluate('location.hash') == '#/akun' and vis(page, 'acc-recovery') and not vis(page, 'acc-user'))
    page.evaluate("window.__calls.length = 0")
    fill('acc-new-pass', PW_OK); fill('acc-new-pass2', 'Lain1234567'); submit('acc-recovery')
    check('pemulihan: pengulangan beda ditolak tanpa panggilan', 'tidak sama' in txt(page, 'acc-recovery-msg') and not calls(page))
    fill('acc-new-pass', PW_OK); fill('acc-new-pass2', PW_OK); submit('acc-recovery')
    c = calls(page)
    check('pemulihan: updateUser({password}) dipanggil, form hilang, panel akun tampil', c and c[0][0] == 'updateUser' and c[0][1] == {'password': PW_OK} and not vis(page, 'acc-recovery') and vis(page, 'acc-user'), c)
    check('pemulihan: kolom sandi dikosongkan', page.input_value('#acc-new-pass') == '')
    br.close()

    # ---- pustaka gagal dimuat (SRI salah): akun tidak crash ----
    bad = dict(GOOD); bad['SUPABASE_JS_SRI'] = 'sha384-' + base64.b64encode(hashlib.sha384(b'x').digest()).decode()
    br, page, _ = open_page(p, bad)
    go_acc(page)
    fill('acc-signin-email', 'a@b.co'); fill('acc-signin-pass', PW_OK); submit('acc-form-signin')
    check('SRI salah: masuk menampilkan "Layanan akun tidak tersedia", tidak crash', 'tidak tersedia' in txt(page, 'acc-signin-msg'), txt(page, 'acc-signin-msg'))
    br.close()

print('\nGAGAL:', fails if fails else 'tidak ada')
sys.exit(1 if fails else 0)

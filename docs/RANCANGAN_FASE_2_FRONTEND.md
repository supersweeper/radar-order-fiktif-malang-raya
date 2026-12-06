# Fase 2 — Audit `index.html` dan rancangan integrasi Supabase

Status: **DISETUJUI** (keputusan di bagian 3). Tahap 2A diimplementasikan; 2B–2E menyusul.
Dasar: `index.html` (2.728 baris, satu file, skrip inline), `config.js`, `sw.js`, `manifest.webmanifest`, migrasi 0001–0008.

## 1. Temuan audit

### 1.1 Alur yang ada sekarang
| Alur | Cara kerja sekarang | Lokasi |
|---|---|---|
| Baca laporan | `GET` ke Google Apps Script (`syncFromDatabase`), hasil disalin ke LocalStorage `rof_reports` | baris 1315 |
| Kirim laporan | Dibuat dulu di LocalStorage, masuk antrean `rof_outbox`, dikirim ke GAS (`flushOutbox`), foto base64 ikut dalam JSON | 2066, 1123, 1157 |
| Identitas pelapor | Tidak ada akun. Hanya `device_id` acak di LocalStorage | 930 |
| Hapus laporan sendiri | Berdasar `rof_mine` di LocalStorage, minta GAS menghapus | 1784 |
| Koreksi laporan | Antrean ke GAS (`koreksi`) | 1816 |
| Admin | PIN dikirim ke GAS, token di `sessionStorage` | 2413 |
| Panti | Tabel hanya ada di GAS/Sheets; tambah panti lewat GAS | 2262 |
| Aturan (min validasi, hari aktif, batas/jam) | Dari GAS, disimpan di `rof_config` | 2379 |

### 1.2 Pelanggaran terhadap aturan proyek
1. **LocalStorage sebagai sumber kebenaran.** `rof_reports`, `rof_mine`, `rof_outbox`, `rof_photos`, `rof_confirmed` menentukan apa yang "ada". Laporan baru tampil di layar pelapor sebelum server menerimanya.
2. **Batas laporan per jam hanya di klien** (`rof_rate`, `MAX_REPORTS_PER_HOUR`). Bisa dilewati dengan menghapus data situs.
3. **Kepemilikan laporan hanya di klien** (`rof_mine`). Server tidak punya akun untuk dicocokkan.
4. **URL GAS bisa diganti dari Setelan** dan disimpan di LocalStorage (`rof_gas_url`); `downloadStandaloneHtml()` menanam URL itu ke file unduhan.
5. **Foto bukti dikirim sebagai teks base64 dalam JSON**, tanpa bucket privat, tanpa versi, tanpa aturan EV-01..06.

### 1.3 Temuan lain
- **`sw.js` menyimpan semua respons GET ke cache.** Kalau dibiarkan, panggilan `GET` ke `*.supabase.co` (laporan milik sendiri, riwayat, signed URL) ikut tersimpan di perangkat dan bisa muncul untuk akun lain di perangkat yang sama. Harus dikecualikan sebelum satu pun panggilan Supabase ditambahkan.
- `confirmReport()` sudah kosong (tombol "Valid +1" sudah dihentikan di Fase 0). Tidak ada yang perlu dimigrasi.
- Semua data yang dirender sudah melewati `escapeHtml`/`clean`; pola ini dipertahankan.
- `config.js` sudah ada dan dimuat sebelum skrip utama; `SUPABASE_URL`/`SUPABASE_ANON_KEY` masih kosong.
- Deteksi duplikat hanya dari data lokal (`normText(location)` + kecamatan). SRS menyatakan duplikasi tidak boleh hanya berdasar lokasi; deteksi sebenarnya ada di sisi verifier (`duplicate_indications`).

### 1.4 Kesenjangan model data (form lama vs tabel `reports`)
| Form/objek lama | Kolom baru | Catatan |
|---|---|---|
| `city` | `region` | Nilai sama (3 wilayah) |
| `kecamatan` | `district` | |
| `location` (≤160) | `location_general` | |
| `service` (4 pilihan) | `service_category` / `incident_type` | **Perlu keputusan** pemetaan |
| `app` (termasuk "Lainnya") | `app_name` | |
| `modus` (≤600) | `story` | DB wajib 20–700 karakter; form lama tidak punya batas bawah |
| `loss` | `loss_amount` | |
| `lat`, `lng` | `lat`, `lng` | Presisi (K-04) |
| *(tidak ada)* | `incident_at` | **Wajib** untuk status selain draf; form lama tidak menanyakan waktu kejadian |
| `account` (akun tersensor) | *(tidak ada kolom)* | Usul: dihapus dari laporan |
| `risk` (dihitung klien) | *(tidak ada kolom)* | Usul: hanya petunjuk di UI, tidak disimpan |
| `confirmations`, `status` teks Indonesia | `status` enum | `public_reports` hanya berisi `verified` |
| 2 foto base64 | tabel `evidences` + bucket `evidence` | Lewat RPC `add_evidence` |

## 2. Rancangan

### 2.1 Prinsip
- Server (Supabase) satu-satunya sumber kebenaran. LocalStorage hanya untuk preferensi tampilan: `rof_city`, `rof_kecamatan`, `rof_driver_apps`, `rof_onboarding_done`, `rof_theme`.
- Hanya kunci anon/publishable di frontend. Kewenangan (siapa boleh apa) tetap di RLS dan RPC; tombol yang disembunyikan hanya kenyamanan.
- Pustaka klien `supabase-js` dengan versi dipatok dan SRI (lihat keputusan D4).
- GAS tidak dimatikan di Fase 2 (sesuai rencana migrasi: dimatikan di Fase 6).

### 2.2 Tahap implementasi (satu PR per tahap, uji sebelum lanjut)
- **2A — Dasar.** Muat `supabase-js`; modul klien yang membaca `APP_CONFIG` dan menolak kunci `sb_secret_`/service_role; `sw.js` mengecualikan `*.supabase.co` dan menaikkan versi cache; bila `config.js` kosong, aplikasi tetap berjalan seperti sekarang. Feed publik dibaca dari `public_reports` (sesuai D1).
- **2B — Akun.** Daftar, masuk, keluar, lupa sandi; pesan "verifikasi email dulu"; header menampilkan status akun. `device_id` tidak lagi dipakai sebagai identitas.
- **2C — Laporan saya.** Form baru (tambah waktu kejadian, batas 20 karakter cerita): simpan draf → unggah 2 foto ke bucket privat → `add_evidence` → `submit_report`. Gagal unggah = laporan tetap draf dan tidak tampak lengkap. Daftar laporan sendiri dengan status dan riwayat; tombol batalkan (`cancel_report`, alasan wajib). Pemetaan galat server ke pesan Indonesia (termasuk `P0002` yang muncul sebagai HTTP 500).
- **2D — Pembersihan.** Hapus jalur tulis laporan ke GAS (`lapor`, `hapus`, antrean foto, `rof_rate`, `rof_mine`, `rof_photos`). Panti dan admin PIN tetap di GAS sampai fase masing-masing.

### 2.3 Di luar Fase 2
Antrean verifier/moderator, forum, sanksi/banding, panel admin berbasis peran, direktori panti di Supabase, migrasi data Sheets, dan mematikan GAS.

### 2.4 Pengujian
- Skrip `smoketest.html` yang sudah ada dipertahankan sebagai uji API.
- Uji klien lewat Playwright di sandbox untuk alur yang tidak butuh jaringan ke Supabase (render, validasi form, pesan galat); alur nyata (daftar, unggah, kirim) diuji di project Supabase milik Anda dan saya laporkan mana yang lulus dan mana yang tidak bisa diuji.

## 3. Keputusan (disetujui pemilik repo)
- **D1 = (a) gabung.** Feed = laporan Terverifikasi dari Supabase + laporan lama dari Apps Script (hanya baca) sampai migrasi Fase 6. Id yang sama: Supabase menang.
- **D2 = (a) antrean staf minimal di Fase 2** (tahap **2E**), dengan catatan pemilik: panel sementara harus bisa meloloskan dan memverifikasi laporan baru. Aturan database tidak diubah: *verifier* memeriksa dan merekomendasikan, *moderator* (akun lain) memutuskan, satu akun satu peran. Jadi panel memakai dua akun staf. Pelonggaran khusus Admin Utama TIDAK dipilih (pertanyaan tidak dijawab; diasumsikan tanpa perubahan aturan). Bila nanti diinginkan, itu keputusan tertulis dan migrasi 0009 tersendiri.
- **D3 = setuju.** Antrean kirim offline untuk laporan dihapus (tahap 2C/2D).
- **D4 = `supabase-js` dipatok + SRI.** Dimuat dinamis hanya bila `config.js` lengkap; SRI wajib (tanpa SRI yang valid pustaka tidak dimuat).
- **D5 = setuju dengan perubahan:** waktu kejadian wajib; kolom "akun tersensor" dan skor risiko tidak disimpan. Batas cerita **tetap 20–700 karakter** (sama dengan database; form lama 600 dinaikkan ke 700).
- **D6.** Pemilik mengisi `config.js` (URL, publishable key, SRI) setelah 2A digabung; panduan di `PANDUAN_DEPLOY.md`.

## 4. Tahap 2E (tambahan dari D2): antrean staf minimal
Verifier: daftar laporan Pending, `start_review`, temuan/duplikasi, `submit_review` atau `return_for_revision`. Moderator: laporan dengan rekomendasi, `decide_report`. Tampilan hanya muncul untuk akun berperan; kewenangan tetap dijaga RLS dan RPC. Menggantikan fungsi panel PIN Apps Script untuk laporan baru; panel PIN tetap untuk data lama dan panti sampai Fase 6.

## 5. Tahap 2B (akun): keputusan teknis dan batasan
- **Alur tautan email: implicit (bawaan supabase-js), bukan PKCE.** Tautan verifikasi dan atur-ulang-sandi harus berfungsi walau dibuka di peramban lain (mis. Gmail di HP membuka tautan di peramban bawaan). PKCE menyimpan *code verifier* di peramban yang meminta, sehingga gagal bila tautan dibuka di tempat lain. Konsekuensi: token ada sebentar di fragmen URL (`#access_token=...`); `supabase-js` membacanya lalu menghapusnya. Router hash aplikasi mengabaikan fragmen yang tidak dikenal (jatuh ke Beranda) dan tidak menulis ulang hash sebelum klien memprosesnya. `emailRedirectTo`/`redirectTo` sengaja TANPA hash (`origin + pathname`) dan harus cocok dengan Redirect URLs di Supabase.
- **Pesan anti-enumerasi.** Daftar dan lupa sandi memberi pesan yang sama untuk email terdaftar maupun tidak; galat mentah server tidak pernah ditampilkan (dipetakan ke pesan Indonesia).
- **Sandi:** minimal 8, maksimal 72 karakter (batas bcrypt), wajib huruf dan angka (diperiksa di klien; Supabase menegakkan panjang minimum yang diatur di dashboard). Sandi tidak disimpan/dicatat; kolom dikosongkan setelah dipakai.
- **Sesi** dikelola `supabase-js` (LocalStorage standar Supabase, per peramban). Keluar memakai `scope: local`.
- **Lencana jujur:** header menyebut "Supabase" hanya bila pembacaan terakhir dari Supabase berhasil.
- **Pengaturan Supabase yang diperlukan** (lihat `PANDUAN_DEPLOY.md`): Confirm email aktif; panjang sandi minimum 8; SMTP kustom untuk pemakaian nyata karena SMTP bawaan Supabase hanya mengirim beberapa email per jam.
- **Belum dicakup:** peran/profil di UI, penegakan suspensi/ban saat login (Auth Hook), Auth Hook blacklist saat daftar. Ini fase berikutnya.

# Panduan Deploy

## Hosting saat ini
Situs statis (GitHub Pages, ada `.nojekyll`). Tidak ada build step.

1. Repo → Settings → Pages → Deploy from branch → `main` / root.
2. Buka `https://<user>.github.io/radar-order-fiktif-malang-raya/`.

## Konfigurasi
Edit `config.js` (publik):

```js
window.APP_CONFIG = { SUPABASE_URL: "https://xxxx.supabase.co", SUPABASE_ANON_KEY: "<anon/publishable key>" };
```

- Hanya URL dan **anon/publishable key**. Keduanya memang publik; keamanan data dijaga RLS.
- **Jangan** memasukkan `service_role` key ke `config.js`, `index.html`, atau repo. Kunci itu hanya untuk Supabase Edge Function.
- `.env.example` mendokumentasikan nama variabel untuk migrasi ke build step di masa depan.

## Database (Supabase)
Jalankan file di `supabase/migrations/` **berurutan** lewat SQL Editor atau `supabase db push`.
`supabase_schema.sql` lama sudah *deprecated*; jangan dijalankan untuk proyek baru.

Status: `0001` (enum), `0002` (profil, peran, audit log), `0003` (laporan, riwayat, transisi status), `0004` (bukti, versi bukti, bucket privat `evidence`; butuh Storage aktif), `0005` (pemeriksaan verifier, duplikasi, penarikan, keberatan, konflik kepentingan), `0006` (forum keputusan, peserta, suara), `0007` (sanksi, banding, blacklist privat, pembatasan akun), `0008` (view publik `public_reports`, pengerasan hak, indeks). `0009` (saklar sementara: Admin Utama dapat memverifikasi; default mati, lihat bagian di bawah). Uji asap di Supabase asli: `docs/UJI_ASAP_SUPABASE.md`. Laporan akhir: `docs/LAPORAN_AKHIR_FASE_1.md` (lihat `docs/RANCANGAN_DB_FASE_1.md`).

**Pepper blacklist (WAJIB sebelum blokir permanen dipakai).** Fingerprint email di `blacklist_entries` dibuat dengan HMAC-SHA256 memakai rahasia `blacklist_pepper` dari Supabase Vault. Aktifkan Vault, lalu buat rahasia acak panjang (min. 16 karakter) di SQL Editor, **jangan** menyimpannya di repo: `select vault.create_secret('<string-acak-panjang>', 'blacklist_pepper');`. Tanpa pepper, `approve_permanent_ban` gagal tertutup (tidak ada yang berubah). Mengganti pepper membuat fingerprint lama tidak cocok lagi; catat dan simpan pepper dengan aman.

**Jika proyek Anda pernah menjalankan `supabase_schema.sql` lama:** `0002` akan berhenti dengan pesan jelas bila menemukan tabel `public.reports` lama, tanpa mengubah data apa pun. Ekspor datanya lalu ganti nama tabel lama sebelum melanjutkan.

**Admin Utama pertama:** daftarkan akun biasa, verifikasi emailnya, lalu jalankan `supabase/bootstrap_admin.example.sql` (dengan UUID akun itu) sekali di SQL Editor. Penunjukan peran berikutnya lewat `public.admin_set_role()`.

**Rahasia:** `service_role` key tidak boleh ada di repo atau frontend. Rantai hash audit (`public.verify_audit_chain()`) hanya *mendeteksi* perubahan; simpan `head_hash`-nya secara berkala di tempat di luar database.

### Menjalankan pengujian database (lokal)
```bash
bash supabase/tests/run.sh
```
Membuat klaster PostgreSQL sementara (butuh `initdb`, `pg_ctl`, `psql`, `pgbench`), memasang stub Supabase, menjalankan migrasi dua kali, semua tes, uji guard skema lama, dan uji konkurensi audit. **Tidak menyentuh project Supabase Anda.** Pengujian ini tidak menggantikan uji asap di Supabase asli (Auth, Storage, PostgREST).

## Mode sementara: Admin Utama dapat memverifikasi (migrasi 0009)
Keputusan pemilik repo: untuk sementara Admin Utama boleh memeriksa dan memutuskan laporan (menggantikan dua akun verifier + moderator). Ini **melonggarkan** pemisahan tugas SRS, karena itu dibuat sebagai saklar yang **default mati**, dapat dicabut tanpa migrasi, dan setiap perubahannya tercatat di audit log.

- Yang diizinkan saat menyala: `start_review`, `submit_review`, `return_for_revision`, `decide_report`. Satu akun boleh memeriksa dan memutuskan laporan yang sama. Riwayat laporan mencatat peran `admin_utama`.
- Tetap berlaku: laporan milik Admin Utama sendiri tidak bisa ia verifikasi; konflik yang dinyatakan; alasan dan rekomendasi wajib. Keberatan, penarikan, forum, dan sanksi tidak berubah.
- Menyalakan (SQL Editor; ganti UUID dengan akun Admin Utama dan tulis alasan sungguhan):
```sql
select set_config('request.jwt.claim.sub', '00000000-0000-0000-0000-000000000000', false);
set role authenticated;
select public.admin_set_verification_mode(true, 'Sementara: belum ada verifier dan moderator');
reset role;
```
- Mematikan: sama, dengan `false` dan alasan pencabutan. Laporan yang sedang Under Review dengan rekomendasi Admin Utama tetap menunggu moderator.
- Memeriksa status: `select enabled, reason, changed_at from private.system_flags;` (SQL Editor) atau `public.verification_mode()` (petugas).
- Uji: `bash supabase/tests/run.sh` (tahap 8 di `supabase/tests/80_stage8.test.sql`). Belum dijalankan di Supabase asli.

## Menghubungkan frontend ke Supabase (Fase 2, tahap 2A)
Frontend membaca laporan Terverifikasi dari view `public_reports` bila `config.js` terisi. Kosong = perilaku lama (hanya Apps Script/lokal).
1. Dashboard Supabase, tombol **Connect** atau **Project Settings → API Keys**: salin **Project URL** dan **Publishable key** (`sb_publishable_...` atau kunci `anon`). **Jangan** salin `secret`/`service_role`: kode menolaknya.
2. Isi `SRI` pustaka klien. Hitung langsung dari file CDN (Windows, buka cmd lalu tempel SATU baris ini):
```
powershell -NoProfile -Command "$b=(New-Object Net.WebClient).DownloadData('https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.js'); 'sha384-'+[Convert]::ToBase64String([Security.Cryptography.SHA384]::Create().ComputeHash($b))"
```
   Hasilnya berawalan `sha384-`; salin seluruhnya ke `SUPABASE_JS_SRI`. Ganti versi hanya bersama SRI-nya (ubah versi di URL dan di `SUPABASE_JS_VERSION`).
3. Edit `config.js` (`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JS_SRI`), commit, tunggu GitHub Pages memperbarui situs.
4. Di Supabase **Authentication → URL Configuration**: Site URL dan Redirect URLs ke alamat GitHub Pages situs.
Gejala bila salah: lencana header tetap "Online Sheets" saja dan konsol browser menampilkan pesan `[Supabase] ...` yang menyebut sebabnya.

## Akun pengguna (Fase 2, tahap 2B)
Halaman **Akun** (`#/akun`, ikon orang di header) tampil bila Supabase terkonfigurasi. Atur di dashboard Supabase:
1. **Authentication → Sign In / Providers → Email**: *Confirm email* **aktif** (SRS mewajibkan verifikasi email sebelum mengirim laporan; database juga menolak kiriman dari email belum terverifikasi). *Minimum password length* **8** atau lebih.
2. **Authentication → URL Configuration**: Site URL dan Redirect URLs sudah diisi (lihat bagian Supabase di atas); tautan email kembali ke alamat situs tanpa `#`.
3. **Batas email:** SMTP bawaan Supabase hanya mengirim beberapa email per jam untuk seluruh proyek, jadi pendaftaran, verifikasi ulang, dan atur ulang sandi bisa tertahan ("Terlalu banyak percobaan"). Untuk pemakaian nyata, pasang SMTP kustom di **Authentication → Emails → SMTP Settings** (penyedia email transaksional mana pun).
4. Akun pertama Admin Utama tetap dibuat sesuai bagian bootstrap di atas.

## Status saat ini (Fase 0, 2A, 2B)
Frontend MEMBACA dari Supabase (feed publik) dan punya halaman Akun (daftar, masuk, keluar, lupa sandi) bila `config.js` lengkap; pelaporan, panti, dan admin PIN masih lewat Apps Script/lokal. Mode lokal (LocalStorage) dan Google Apps Script masih berjalan, dengan perubahan:
- Hanya laporan berstatus **Terverifikasi** yang tampil di feed, statistik, dan peta.
- Laporan tanpa GPS/pin tidak muncul di peta (koordinat tidak lagi diacak).
- Tombol "Valid (+1)" anonim dihapus.
- Baris Google Sheets tanpa kolom `Status` kini dianggap *belum terverifikasi*. **Isi kolom `Status` = `Terverifikasi` pada baris yang sudah Anda periksa**, atau laporan lama tidak akan tampil.

## Kapan Google Apps Script boleh dimatikan
Setelah: (1) data Sheets termigrasi ke Supabase dan divalidasi, (2) pelaporan dan bukti berjalan di Supabase (Fase 2-3), (3) tidak ada klien yang masih memakai `gasUrl`.

// Konfigurasi PUBLIK untuk frontend. Aman dikomit karena anon/publishable key
// memang dirancang terbuka dan dilindungi oleh Row Level Security.
//
// DILARANG mengisi service_role key, secret key (sb_secret_...), atau rahasia apa pun di file ini.
// Kode menolak kunci rahasia dan tidak akan menghubungi Supabase bila terdeteksi.
//
// Kosongkan SUPABASE_URL dan SUPABASE_ANON_KEY untuk memakai perilaku lama (tanpa Supabase).
window.APP_CONFIG = {
  SUPABASE_URL: "https://dmpbmzpjjfyynpoekzpw.supabase.co",
  SUPABASE_ANON_KEY: "sb_publishable_kPro2stgtf2Tm6m_MEyajg_nB4ObAsr",   // publishable key

  // Pustaka klien dimuat dari CDN dengan versi dipatok dan pemeriksaan integritas (SRI).
  // Tanpa SRI yang cocok, pustaka tidak dimuat. Cara mengisi: lihat PANDUAN_DEPLOY.md.
  SUPABASE_JS_VERSION: "2.45.4",
  SUPABASE_JS_SRI: "sha384-0w2KAL2YHP6wKOkUDzkCDGgVvfmHnj02DHeQ6XcHOgTfFsGyonKOpShMH1x6nk9o"      // contoh: sha384-xxxxxxxx...
};

-- Tahap 8 (migrasi 0009): Admin Utama dapat memverifikasi saat saklar menyala. Memakai fixture Tahap 1-7.
-- HANYA UNTUK PENGUJIAN LOKAL.
select t.logout();

-- ===== 1. Struktur dan hak =====
select t.ok((select enabled from private.system_flags where key = 'admin_utama_may_verify') = false,
            'saklar admin_utama_may_verify DEFAULT MATI');
select t.ok(not has_table_privilege('authenticated', 'private.system_flags', 'select,insert,update,delete,truncate')
        and not has_table_privilege('anon', 'private.system_flags', 'select,insert,update,delete,truncate')
        and not has_table_privilege('service_role', 'private.system_flags', 'select,insert,update,delete,truncate'),
        'system_flags: tidak ada akses API (authenticated, anon, service_role)');
select t.ok(not has_function_privilege('anon', 'public.admin_set_verification_mode(boolean,text)', 'execute')
        and not has_function_privilege('anon', 'public.verification_mode()', 'execute')
        and has_function_privilege('authenticated', 'public.admin_set_verification_mode(boolean,text)', 'execute')
        and has_function_privilege('authenticated', 'public.verification_mode()', 'execute')
        and not has_function_privilege('authenticated', 'private.admin_may_verify()', 'execute')
        and not has_function_privilege('authenticated', 'private.staff_roles(public.app_role[])', 'execute'),
        'RPC saklar hanya authenticated; fungsi internal tertutup');
select t.ok((select count(*) from pg_proc where proname in ('decide_report', 'start_review', 'submit_review', 'return_for_revision')
                and pronamespace = 'public'::regnamespace) = 4,
            'tidak ada versi ganda RPC verifikasi (masing-masing satu)');
select t.throws($q$insert into private.system_flags (key, enabled) values ('lain', true)$q$, '23514', 'kunci saklar di luar daftar ditolak');
select t.throws($q$update private.system_flags set enabled = true$q$, 'hanya dapat diubah', 'saklar tidak bisa diubah langsung');
select t.throws($q$delete from private.system_flags$q$, 'tidak boleh dihapus', 'saklar tidak bisa dihapus');
select t.throws($q$truncate private.system_flags$q$, 'TRUNCATE ditolak', 'saklar tidak bisa di-truncate');
select t.ok((select enabled from private.system_flags where key = 'admin_utama_may_verify') = false, 'saklar tetap mati setelah percobaan langsung');

-- ===== 2. Saklar MATI: perilaku lama utuh =====
select t.pend('s8_off', t.ua());
select t.login(t.uad());
select t.throws(format($q$select public.start_review(%L)$q$, t.rid('s8_off')), 'forbidden', 'saklar mati: Admin Utama TIDAK bisa start_review');
select t.throws(format($q$select public.decide_report(%L, 'verified', 'coba', null)$q$, t.rid('s8_off')), 'forbidden', 'saklar mati: Admin Utama TIDAK bisa decide_report');
select t.throws(format($q$select public.return_for_revision(%L, 'coba')$q$, t.rid('s8_off')), 'forbidden', 'saklar mati: Admin Utama TIDAK bisa return_for_revision');
select t.throws($q$select public.submit_review(gen_random_uuid(), 'recommend_verified', 'coba')$q$, 'forbidden', 'saklar mati: Admin Utama TIDAK bisa submit_review');
select t.ok(public.verification_mode() = false, 'verification_mode() = false untuk Admin Utama saat mati');
select t.logout();

-- regresi: alur dua orang tetap jalan
select t.login(t.uv());
select public.start_review(t.rid('s8_off')) as rv_off \gset
select public.submit_review(:'rv_off'::uuid, 'recommend_verified', 'Rekomendasi uji tahap 8');
select t.ok(public.verification_mode() = false, 'verification_mode() = false untuk verifier');
select t.logout();
select t.login(t.um());
select public.decide_report(t.rid('s8_off'), 'verified', 'Keputusan moderator uji', null);
select t.logout();
select t.ok((select status from public.reports where id = t.rid('s8_off')) = 'verified', 'regresi: verifier + moderator tetap bisa memverifikasi');
select t.ok((select array_agg(actor_role order by id) from public.report_histories
              where report_id = t.rid('s8_off') and new_status in ('under_review', 'verified')) = array['verifier', 'moderator'],
            'regresi: riwayat mencatat peran verifier dan moderator');

-- ===== 3. Mengatur saklar =====
select t.login(t.ua());
select t.throws($q$select public.admin_set_verification_mode(true, 'coba')$q$, 'forbidden', 'user biasa tidak bisa mengubah saklar');
select t.throws($q$select public.verification_mode()$q$, 'forbidden', 'user biasa tidak bisa membaca status saklar');
select t.logout();
select t.login(t.uv());
select t.throws($q$select public.admin_set_verification_mode(true, 'coba')$q$, 'forbidden', 'verifier tidak bisa mengubah saklar');
select t.logout();
select t.login(t.um());
select t.throws($q$select public.admin_set_verification_mode(true, 'coba')$q$, 'forbidden', 'moderator tidak bisa mengubah saklar');
select t.logout();
select t.anon();
select t.throws($q$select public.admin_set_verification_mode(true, 'coba')$q$, 'permission denied', 'anon tidak bisa memanggil saklar');
select t.logout();
select t.login(t.uad());
select t.throws($q$select public.admin_set_verification_mode(true, null)$q$, 'reason_required', 'alasan wajib (null)');
select t.throws($q$select public.admin_set_verification_mode(true, '   ')$q$, 'reason_required', 'alasan wajib (kosong)');
select t.throws($q$select public.admin_set_verification_mode(null, 'alasan')$q$, 'invalid_value', 'nilai saklar wajib diisi');
select t.throws($q$select public.admin_set_verification_mode(false, 'sudah mati')$q$, 'no_change', 'tidak ada perubahan ditolak');
select public.admin_set_verification_mode(true, 'Sementara: Admin Utama memverifikasi sampai ada verifier dan moderator');
select t.ok(public.verification_mode() = true, 'saklar menyala oleh Admin Utama');
select t.throws($q$select public.admin_set_verification_mode(true, 'lagi')$q$, 'no_change', 'menyalakan dua kali ditolak');
select t.logout();
select t.ok((select enabled and changed_by = t.uad() and reason like 'Sementara%' from private.system_flags where key = 'admin_utama_may_verify'),
            'saklar tercatat: enabled, changed_by, alasan');
select t.ok(exists (select 1 from public.audit_logs where action = 'settings.admin_verify_mode' and actor_id = t.uad()
                       and (old_data->>'enabled')::boolean = false and (new_data->>'enabled')::boolean = true
                       and reason like 'Sementara%'),
            'perubahan saklar tercatat di audit log (lama, baru, alasan, aktor)');
select t.login(t.uv());
select t.ok(public.verification_mode() = true, 'petugas (verifier) dapat membaca status saklar');
select t.logout();

-- ===== 4. Saklar MENYALA: Admin Utama memverifikasi sendirian =====
select t.pend('s8_a1', t.ua());
select t.login(t.uad());
select public.start_review(t.rid('s8_a1')) as rv_a1 \gset
select t.ok((select status from public.reports where id = t.rid('s8_a1')) = 'under_review', 'Admin Utama dapat start_review (saklar menyala)');
select t.throws(format($q$select public.decide_report(%L, 'verified', 'terburu-buru', null)$q$, t.rid('s8_a1')), 'recommendation_required', 'rekomendasi tetap wajib sebelum keputusan (juga untuk Admin Utama)');
select t.throws(format($q$select public.submit_review(%L, 'recommend_verified', '')$q$, :'rv_a1'), 'reason_required', 'catatan review tetap wajib');
select public.submit_review(:'rv_a1'::uuid, 'recommend_verified', 'Bukti sesuai, direkomendasikan Verified');
select t.throws(format($q$select public.decide_report(%L, 'verified', '', null)$q$, t.rid('s8_a1')), 'reason_required', 'alasan keputusan tetap wajib');
select public.decide_report(t.rid('s8_a1'), 'verified', 'Disetujui Admin Utama (mode sementara)', null);
select t.logout();
select t.ok((select status = 'verified' and verified_at is not null from public.reports where id = t.rid('s8_a1')),
            'satu akun Admin Utama memeriksa DAN memutuskan: status Verified, verified_at terisi');
select t.ok((select array_agg(actor_role order by id) from public.report_histories
              where report_id = t.rid('s8_a1') and new_status in ('under_review', 'verified')) = array['admin_utama', 'admin_utama'],
            'riwayat mencatat peran sebenarnya: admin_utama');
select t.ok((select count(*) from public.report_histories where report_id = t.rid('s8_a1') and actor_id = t.uad()) = 2,
            'riwayat mencatat aktor (Admin Utama) pada kedua transisi');
select t.anon();
select t.ok(t.count(format('select 1 from public.public_reports where id = %L', t.rid('s8_a1'))) = 1,
            'laporan yang diverifikasi Admin Utama tampil di view publik');
select t.logout();

-- jalur revisi dan penolakan
select t.pend('s8_a2', t.ua());
select t.pend('s8_a3', t.ub());
select t.login(t.uad());
select public.start_review(t.rid('s8_a2')) as rv_a2 \gset
select public.return_for_revision(t.rid('s8_a2'), 'Foto kurang jelas, mohon unggah ulang');
select t.logout();
select t.ok((select status from public.reports where id = t.rid('s8_a2')) = 'needs_revision'
        and (select actor_role from public.report_histories where report_id = t.rid('s8_a2') and new_status = 'needs_revision') = 'admin_utama',
            'Admin Utama dapat meminta revisi; peran tercatat admin_utama');
select t.login(t.uad());
select public.start_review(t.rid('s8_a3')) as rv_a3 \gset
select public.submit_review(:'rv_a3'::uuid, 'recommend_rejected', 'Bukti tidak mendukung');
select public.decide_report(t.rid('s8_a3'), 'rejected', 'Ditolak: bukti tidak mendukung', null);
select t.logout();
select t.ok((select status from public.reports where id = t.rid('s8_a3')) = 'rejected', 'Admin Utama dapat menolak laporan');

-- pemeriksa lain + Admin Utama memutus (dua orang) tetap sah
select t.pend('s8_a4', t.ub());
select t.login(t.uv());
select public.start_review(t.rid('s8_a4')) as rv_a4 \gset
select public.submit_review(:'rv_a4'::uuid, 'recommend_verified', 'Rekomendasi verifier');
select t.logout();
select t.login(t.uad());
select public.decide_report(t.rid('s8_a4'), 'verified', 'Disetujui Admin Utama atas rekomendasi verifier', null);
select t.logout();
select t.ok((select status from public.reports where id = t.rid('s8_a4')) = 'verified', 'rekomendasi verifier lain + keputusan Admin Utama sah');

-- ===== 5. Batasan yang TETAP berlaku =====
-- laporan milik Admin Utama sendiri
select t.pend('s8_own', t.uad());
select t.login(t.uad());
select t.throws(format($q$select public.start_review(%L)$q$, t.rid('s8_own')), 'conflict_of_interest', 'Admin Utama tidak bisa memeriksa laporannya sendiri');
select t.throws(format($q$select public.decide_report(%L, 'verified', 'sendiri', null)$q$, t.rid('s8_own')), 'conflict_of_interest', 'Admin Utama tidak bisa memutuskan laporannya sendiri');
select t.logout();
-- konflik yang dinyatakan
select t.pend('s8_conf', t.ub());
select t.login(t.uad());
select public.declare_conflict(t.rid('s8_conf'), 'Kenal dengan pelapor');
select t.throws(format($q$select public.start_review(%L)$q$, t.rid('s8_conf')), 'conflict_of_interest', 'konflik yang dinyatakan tetap memblokir Admin Utama');
select t.logout();
-- peran lain tidak ikut longgar
select t.pend('s8_roles', t.ub());
select t.login(t.um());
select t.throws(format($q$select public.start_review(%L)$q$, t.rid('s8_roles')), 'forbidden', 'moderator tetap tidak bisa start_review (saklar menyala)');
select t.logout();
select t.login(t.uv());
select public.start_review(t.rid('s8_roles')) as rv_roles \gset
select public.submit_review(:'rv_roles'::uuid, 'recommend_verified', 'Rekomendasi');
select t.throws(format($q$select public.decide_report(%L, 'verified', 'verifier memutus', null)$q$, t.rid('s8_roles')), 'forbidden', 'verifier tetap tidak bisa decide_report (saklar menyala)');
select t.logout();
select t.login(t.ua());
select t.throws(format($q$select public.start_review(%L)$q$, t.rid('s8_roles')), 'forbidden', 'user biasa tetap tidak bisa start_review');
select t.logout();
-- pemisahan tugas bagi non-admin tetap: pemeriksa yang kemudian menjadi moderator tidak boleh memutus laporan yang ia periksa
select t.pend('s8_swap', t.ub());
select t.login(t.v2());
select public.start_review(t.rid('s8_swap')) as rv_swap \gset
select public.submit_review(:'rv_swap'::uuid, 'recommend_verified', 'Rekomendasi verifier kedua');
select t.logout();
select t.login(t.uad());
select public.admin_set_role(t.v2(), 'moderator', 'uji pemisahan tugas tahap 8');
select t.logout();
select t.login(t.v2());
select t.throws(format($q$select public.decide_report(%L, 'verified', 'memutus pemeriksaannya sendiri', null)$q$, t.rid('s8_swap')), 'conflict_of_interest', 'non-admin tidak boleh memeriksa DAN memutuskan laporan yang sama (pemisahan tugas tetap)');
select t.logout();
select t.login(t.uad());
select public.admin_set_role(t.v2(), 'verifier', 'kembalikan peran uji tahap 8');
select t.logout();
-- cakupan: keberatan dan penarikan tidak ikut dilonggarkan
select t.login(t.uad());
select t.throws(format($q$select public.decide_withdrawal(gen_random_uuid(), true, 'x')$q$), 'forbidden', 'cakupan: decide_withdrawal tetap khusus moderator');
select t.throws(format($q$select public.decide_objection(gen_random_uuid(), 'accept', 'x')$q$), 'forbidden', 'cakupan: decide_objection tetap khusus moderator');
select t.logout();

-- ===== 6. Saklar dimatikan kembali =====
-- rekomendasi Admin Utama yang menggantung saat saklar dimatikan
select t.pend('s8_hang', t.ua());
select t.login(t.uad());
select public.start_review(t.rid('s8_hang')) as rv_hang \gset
select public.submit_review(:'rv_hang'::uuid, 'recommend_verified', 'Rekomendasi sebelum saklar dimatikan');
select public.admin_set_verification_mode(false, 'Verifier dan moderator sudah aktif; mode sementara dicabut');
select t.throws(format($q$select public.start_review(%L)$q$, t.rid('s8_conf')), 'forbidden', 'setelah dimatikan: Admin Utama kembali tidak bisa start_review');
select t.throws(format($q$select public.decide_report(%L, 'verified', 'terlambat', null)$q$, t.rid('s8_hang')), 'forbidden', 'setelah dimatikan: Admin Utama tidak bisa memutus review yang menggantung');
select t.logout();
select t.ok((select status from public.reports where id = t.rid('s8_hang')) = 'under_review', 'laporan menggantung tetap Under Review (menunggu moderator)');
select t.login(t.um());
select public.decide_report(t.rid('s8_hang'), 'verified', 'Diputus moderator setelah mode sementara dicabut', null);
select t.logout();
select t.ok((select status from public.reports where id = t.rid('s8_hang')) = 'verified'
        and (select actor_role from public.report_histories where report_id = t.rid('s8_hang') and new_status = 'verified') = 'moderator',
            'moderator dapat melanjutkan laporan yang diperiksa Admin Utama; peran tercatat moderator');
select t.ok(exists (select 1 from public.audit_logs where action = 'settings.admin_verify_mode' and (new_data->>'enabled')::boolean = false
                       and reason like 'Verifier dan moderator%'),
            'pencabutan saklar tercatat di audit log');
select t.ok((select count(*) from public.audit_logs where action = 'settings.admin_verify_mode') = 2, 'tepat dua catatan perubahan saklar (nyala, mati)');

-- ===== 7. Integritas =====
select t.login(t.uad());
select t.ok((select ok from public.verify_audit_chain()), 'rantai audit utuh setelah skenario tahap 8');
select t.logout();
select t.summary();

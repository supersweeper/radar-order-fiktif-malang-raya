-- 0009: Fase 1 Tahap 8 - Admin Utama dapat memverifikasi laporan (SEMENTARA, bersaklar).
-- Dasar: keputusan pemilik repo (Fase 2): "untuk sementara, admin utama dapat memverifikasi order fiktif".
-- Ini MELONGGARKAN pemisahan tugas verifier/moderator (docs/RANCANGAN_DB_FASE_1.md, D6) khusus Admin Utama.
--
-- Rancangan (sengaja kecil dan dapat dicabut):
--  * Saklar 'admin_utama_may_verify' di private.system_flags, DEFAULT MATI. Dinyalakan/dimatikan hanya oleh
--    Admin Utama lewat public.admin_set_verification_mode(enabled, alasan); setiap perubahan masuk audit log.
--  * Saat menyala, Admin Utama boleh: start_review, submit_review, return_for_revision, decide_report.
--    Satu akun boleh memeriksa DAN memutuskan laporan yang sama.
--  * TETAP berlaku: laporan milik Admin Utama sendiri tidak bisa ia periksa/putuskan (has_conflict), konflik
--    yang dinyatakan, alasan wajib, rekomendasi wajib sebelum keputusan, riwayat dan audit.
--  * Riwayat laporan mencatat peran sebenarnya ('admin_utama'), bukan 'verifier'/'moderator'.
--  * TIDAK dicakup: keberatan, penarikan, forum, sanksi (tetap sesuai aturan sebelumnya).
-- Prasyarat: 0001-0008. Idempoten.

-- ---------------------------------------------------------------------------
-- 1. Saklar (schema private: tidak terekspos API)
-- ---------------------------------------------------------------------------
create table if not exists private.system_flags (
  key        text primary key,
  enabled    boolean not null default false,
  reason     text,
  changed_by uuid references public.profiles (id) on delete restrict,
  changed_at timestamptz not null default now(),
  constraint system_flags_key_known check (key in ('admin_utama_may_verify'))
);
alter table private.system_flags enable row level security;
revoke all on private.system_flags from public, anon, authenticated, service_role;
insert into private.system_flags (key, enabled) values ('admin_utama_may_verify', false) on conflict (key) do nothing;

create or replace function private.system_flags_guard()
returns trigger language plpgsql set search_path = '' as $$
begin
  if tg_op = 'DELETE' then
    raise exception 'system_flags tidak boleh dihapus' using errcode = '55000';
  end if;
  if tg_op = 'UPDATE' and coalesce(current_setting('app.flag_change', true), '') <> 'on' then
    raise exception 'saklar hanya dapat diubah lewat admin_set_verification_mode' using errcode = '55000';
  end if;
  return new;
end $$;
drop trigger if exists system_flags_guard_trg on private.system_flags;
create trigger system_flags_guard_trg before update or delete on private.system_flags
  for each row execute function private.system_flags_guard();

create or replace function private.system_flags_no_truncate()
returns trigger language plpgsql set search_path = '' as $$
begin
  raise exception 'TRUNCATE ditolak: system_flags' using errcode = '55000';
end $$;
drop trigger if exists system_flags_no_truncate_trg on private.system_flags;
create trigger system_flags_no_truncate_trg before truncate on private.system_flags
  for each statement execute function private.system_flags_no_truncate();

create or replace function private.admin_may_verify()
returns boolean language sql stable security definer set search_path = '' as $$
  select coalesce((select f.enabled from private.system_flags f where f.key = 'admin_utama_may_verify'), false)
$$;

-- Menambahkan admin_utama ke daftar peran hanya bila saklar menyala (dan hanya untuk aksi verifier/moderator).
create or replace function private.staff_roles(p_base public.app_role[])
returns public.app_role[] language sql stable security definer set search_path = '' as $$
  select case when private.admin_may_verify() then p_base || array['admin_utama']::public.app_role[] else p_base end
$$;

-- ---------------------------------------------------------------------------
-- 2. RPC saklar (hanya Admin Utama) dan pembacaan status (petugas)
-- ---------------------------------------------------------------------------
create or replace function public.admin_set_verification_mode(p_enabled boolean, p_reason text)
returns void language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid()); v_old boolean;
begin
  if v_uid is null or not private.has_role(array['admin_utama']::public.app_role[]) then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  if p_enabled is null then raise exception 'invalid_value' using errcode = '22023'; end if;
  if p_reason is null or btrim(p_reason) = '' then raise exception 'reason_required' using errcode = '22023'; end if;
  select enabled into v_old from private.system_flags where key = 'admin_utama_may_verify' for update;
  if v_old = p_enabled then raise exception 'no_change' using errcode = '55000'; end if;
  perform set_config('app.flag_change', 'on', true);
  update private.system_flags
     set enabled = p_enabled, reason = btrim(p_reason), changed_by = v_uid, changed_at = now()
   where key = 'admin_utama_may_verify';
  perform set_config('app.flag_change', 'off', true);
  perform private.write_audit('settings.admin_verify_mode', 'system_flags', 'admin_utama_may_verify', btrim(p_reason),
    jsonb_build_object('enabled', v_old), jsonb_build_object('enabled', p_enabled));
end $$;

create or replace function public.verification_mode()
returns boolean language plpgsql stable security definer set search_path = '' as $$
begin
  if (select auth.uid()) is null or not private.is_staff() then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  return private.admin_may_verify();
end $$;

-- ---------------------------------------------------------------------------
-- 3. Fungsi yang diubah (salinan versi sebelumnya + perubahan bertanda staff_roles / admin_may_verify)
-- ---------------------------------------------------------------------------
create or replace function private.transition_report(
  p_report_id uuid, p_new public.report_status, p_reason text, p_as text, p_action text)
returns void language plpgsql security definer set search_path = '' as $$
declare
  r        public.reports;
  v_reason text := nullif(btrim(coalesce(p_reason, '')), '');
  v_role   text := case when p_as in ('verifier', 'moderator')
                         and private.current_app_role() = 'admin_utama'::public.app_role
                        then 'admin_utama' else p_as end;
begin
  select * into r from public.reports where id = p_report_id for update;
  if not found then
    raise exception 'report_not_found' using errcode = 'P0002';
  end if;
  if not (p_as = any (private.report_transition_kinds(r.status, p_new))) then
    raise exception 'invalid_transition: % -> % (oleh %)', r.status, p_new, p_as using errcode = '55000';
  end if;
  if v_reason is null then
    raise exception 'reason_required' using errcode = '22023';
  end if;

  perform set_config('app.report_transition', 'on', true);
  update public.reports
     set status       = p_new,
         submitted_at = case when p_new = 'pending'  then now() else submitted_at end,
         verified_at  = case when p_new = 'verified' then now() else verified_at end
   where id = p_report_id;
  insert into public.report_histories (report_id, actor_id, actor_role, old_status, new_status, action, reason)
  values (p_report_id, (select auth.uid()), v_role, r.status, p_new, p_action, v_reason);
  perform set_config('app.report_transition', 'off', true);
end $$;

create or replace function public.start_review(p_report_id uuid)
returns uuid language plpgsql security definer set search_path = '' as $$
declare
  v_uid uuid := (select auth.uid()); r public.reports; o public.verification_reviews;
  v_cycle timestamptz; v_id uuid;
begin
  r := private.lock_report_for_staff(p_report_id, private.staff_roles(array['verifier']::public.app_role[]));
  if r.status = 'pending' then
    perform private.transition_report(p_report_id, 'under_review', 'Pemeriksaan dimulai oleh verifier', 'verifier', 'review_started');
  elsif r.status = 'under_review' then
    select * into o from public.verification_reviews where report_id = p_report_id and result = 'in_progress';
    if found then
      if not private.has_conflict(p_report_id, o.verifier_id) then
        raise exception 'review_in_progress' using errcode = '55000';
      end if;
      -- Verifier sebelumnya menyatakan konflik: review dilepas agar tidak buntu.
      perform set_config('app.review_close', 'on', true);
      update public.verification_reviews set result = 'abandoned', reviewed_at = now() where id = o.id;
      perform set_config('app.review_close', 'off', true);
    end if;
    v_cycle := private.last_review_cycle_start(p_report_id);
    if exists (select 1 from public.verification_reviews
                where report_id = p_report_id and result in ('recommend_verified', 'recommend_rejected')
                  and reviewed_at > v_cycle) then
      raise exception 'review_already_completed' using errcode = '55000';
    end if;
  else
    raise exception 'invalid_transition: review tidak dapat dimulai pada status %', r.status using errcode = '55000';
  end if;
  insert into public.verification_reviews (report_id, verifier_id) values (p_report_id, v_uid) returning id into v_id;
  perform private.write_audit('review.started', 'verification_reviews', v_id::text, null, null,
    jsonb_build_object('report_id', p_report_id, 'verifier_id', v_uid));
  return v_id;
end $$;

create or replace function public.submit_review(p_review_id uuid, p_result text, p_notes text)
returns void language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid()); v public.verification_reviews;
begin
  if v_uid is null or not private.has_role(private.staff_roles(array['verifier']::public.app_role[])) then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  select * into v from public.verification_reviews where id = p_review_id for update;
  if not found or v.verifier_id <> v_uid then raise exception 'review_not_found' using errcode = 'P0002'; end if;
  if v.result <> 'in_progress' then raise exception 'review_closed' using errcode = '55000'; end if;
  if private.has_conflict(v.report_id, v_uid) then raise exception 'conflict_of_interest' using errcode = '42501'; end if;
  if p_result is null or p_result not in ('recommend_verified', 'recommend_rejected') then
    raise exception 'invalid_result' using errcode = '22023';
  end if;
  if p_notes is null or btrim(p_notes) = '' then raise exception 'reason_required' using errcode = '22023'; end if;
  perform set_config('app.review_close', 'on', true);
  update public.verification_reviews set result = p_result, notes = p_notes, reviewed_at = now() where id = p_review_id;
  perform set_config('app.review_close', 'off', true);
  perform private.write_audit('review.submitted', 'verification_reviews', p_review_id::text, p_notes, null,
    jsonb_build_object('report_id', v.report_id, 'result', p_result));
end $$;

create or replace function public.return_for_revision(p_report_id uuid, p_reason text)
returns void language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid()); r public.reports; o public.verification_reviews;
begin
  r := private.lock_report_for_staff(p_report_id, private.staff_roles(array['verifier']::public.app_role[]));
  select * into o from public.verification_reviews
   where report_id = p_report_id and result = 'in_progress' and verifier_id = v_uid for update;
  if not found then raise exception 'review_not_found' using errcode = 'P0002'; end if;
  perform private.transition_report(p_report_id, 'needs_revision', p_reason, 'verifier', 'revision_requested');
  perform set_config('app.review_close', 'on', true);
  update public.verification_reviews set result = 'needs_revision', reviewed_at = now(),
         notes = coalesce(notes, p_reason) where id = o.id;
  perform set_config('app.review_close', 'off', true);
end $$;

create or replace function public.decide_report(
  p_report_id uuid, p_decision text, p_reason text, p_forum_id uuid default null)
returns void language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid()); r public.reports; v public.verification_reviews; f public.decision_forums;
begin
  r := private.lock_report_for_staff(p_report_id, private.staff_roles(array['moderator']::public.app_role[]));
  if p_decision not in ('verified', 'rejected') then raise exception 'invalid_result' using errcode = '22023'; end if;
  if r.status <> 'under_review' then
    raise exception 'invalid_transition: % -> %', r.status, p_decision using errcode = '55000';
  end if;
  select * into v from public.verification_reviews where report_id = p_report_id
   order by started_at desc, id desc limit 1;
  if not found or v.result not in ('recommend_verified', 'recommend_rejected')
     or v.reviewed_at <= coalesce(private.last_review_cycle_start(p_report_id), '-infinity') then
    raise exception 'recommendation_required: belum ada rekomendasi verifier pada siklus pemeriksaan ini' using errcode = '55000';
  end if;
  -- Pemisahan tugas: pemeriksa dan pemutus harus orang berbeda, KECUALI Admin Utama saat mode verifikasi menyala.
  if v.verifier_id = v_uid and not (private.has_role(array['admin_utama']::public.app_role[]) and private.admin_may_verify()) then
    raise exception 'conflict_of_interest' using errcode = '42501';
  end if;
  if p_forum_id is not null then
    select * into f from public.decision_forums where id = p_forum_id;
    if not found or f.report_id <> p_report_id then raise exception 'forum_not_found' using errcode = 'P0002'; end if;
    if f.status <> 'closed' then raise exception 'forum_not_closed' using errcode = '55000'; end if;
    if (f.decision = 'approve') <> (p_decision = 'verified') then
      raise exception 'forum_decision_mismatch: keputusan tidak sama dengan hasil forum' using errcode = '55000';
    end if;
    perform private.write_audit('report.forum_referenced', 'reports', p_report_id::text, p_reason, null,
      jsonb_build_object('forum_id', p_forum_id, 'forum_decision', f.decision));
  end if;
  perform private.transition_report(p_report_id, p_decision::public.report_status, p_reason, 'moderator',
    case p_decision when 'verified' then 'decided_verified' else 'decided_rejected' end);
end $$;

-- ---------------------------------------------------------------------------
-- 4. Hak fungsi (hak default Supabase pada fungsi baru dicabut; fungsi yang diganti mempertahankan hak lamanya)
-- ---------------------------------------------------------------------------
revoke all on function private.system_flags_guard(), private.system_flags_no_truncate(),
  private.admin_may_verify(), private.staff_roles(public.app_role[]) from public, anon, authenticated, service_role;
revoke all on function public.admin_set_verification_mode(boolean, text), public.verification_mode()
  from public, anon, authenticated, service_role;
grant execute on function public.admin_set_verification_mode(boolean, text), public.verification_mode() to authenticated;

-- HAPUS DATA UJI (laporan percobaan) dari Supabase.  Jalankan di SQL Editor sebagai postgres.
-- PERINGATAN: ini menghapus PERMANEN laporan terpilih beserta turunannya (riwayat, bukti, pemeriksaan, dst.).
-- Hanya untuk data percobaan. Jangan dipakai pada laporan nyata: riwayat dan bukti dirancang append-only.
-- Yang TIDAK disentuh: audit_logs (append-only berantai hash; rantainya tetap utuh), akun, peran.
-- File foto di bucket 'evidence' TIDAK bisa dihapus lewat SQL (Supabase melarangnya); hapus lewat dashboard (langkah 3).

-- ========== LANGKAH 1: lihat dulu, pilih id laporan uji ==========
select r.id, r.status, r.created_at, u.email as pelapor, left(r.story, 60) as cerita
from public.reports r
left join auth.users u on u.id = r.user_id
order by r.created_at desc;

-- Berkas foto milik laporan-laporan itu (catat untuk langkah 3):
select r.id as report_id, v.private_file_path
from public.reports r
join public.evidences e on e.report_id = r.id
join public.evidence_versions v on v.evidence_id = e.id
order by r.created_at desc;

-- ========== LANGKAH 2: SIMULASI, lalu hapus sungguhan ==========
-- a) Ganti isi v_ids dengan id laporan uji, dipisah koma, di dalam kurung kurawal. Contoh:
--      '{11111111-2222-4333-8444-555555555555,99999999-2222-4333-8444-555555555555}'
-- b) Biarkan v_dry := true dan jalankan. Akan muncul galat "SIMULASI ..." berisi jumlah baris per tabel;
--    itu NORMAL (semua dibatalkan, tidak ada yang terhapus).
-- c) Bila jumlahnya sesuai harapan, ubah v_dry := false dan jalankan sekali lagi.
do $do$
declare
  v_ids   text[]  := '{GANTI-ID-1,GANTI-ID-2}';
  v_dry   boolean := true;
  nodes   jsonb   := '[]'::jsonb;
  n       jsonb;
  c       record;
  pk      text;
  pkvals  text[];
  i       int := 0;
  cnt     bigint;
  summary text := '';
  tabs    text[] := '{}';
  t       text;
begin
  if v_ids is null or cardinality(v_ids) = 0 or v_ids::text like '%GANTI%' then
    raise exception 'Isi v_ids dengan id laporan uji dulu.';
  end if;
  if (select count(*) from public.reports where id::text = any (v_ids)) <> cardinality(v_ids) then
    raise exception 'Ada id yang tidak ditemukan di public.reports. Periksa kembali.';
  end if;

  -- 1. Telusuri semua tabel yang bergantung (lewat foreign key) pada laporan terpilih, tingkat demi tingkat.
  nodes := jsonb_build_array(jsonb_build_object('tab', 'public.reports', 'delcol', 'id', 'delvals', to_jsonb(v_ids),
                                                'pkcol', 'id', 'pkvals', to_jsonb(v_ids), 'depth', 0));
  while i < jsonb_array_length(nodes) loop
    n := nodes -> i;
    i := i + 1;
    if (n ->> 'depth')::int >= 6 then continue; end if;
    for c in
      select con.conrelid::regclass::text as child, att.attname::text as fkcol,
             (select a2.attname::text from pg_index ix join pg_attribute a2 on a2.attrelid = ix.indrelid and a2.attnum = ix.indkey[0]
               where ix.indrelid = con.conrelid and ix.indisprimary and ix.indnatts = 1) as childpk
      from pg_constraint con
      join pg_attribute att on att.attrelid = con.conrelid and att.attnum = con.conkey[1]
      where con.contype = 'f' and con.confrelid = (n ->> 'tab')::regclass and cardinality(con.conkey) = 1
        and con.confkey[1] = (select a3.attnum from pg_attribute a3 where a3.attrelid = con.confrelid and a3.attname = (n ->> 'pkcol'))
        and con.conrelid::regclass::text not in ('public.profiles')
    loop
      pk := c.childpk;
      execute format('select coalesce(array_agg(%s::text), ''{}'') from %s where %I::text = any ($1)',
                     coalesce(quote_ident(pk), 'ctid'), c.child, c.fkcol)
         into pkvals using (select array_agg(x) from jsonb_array_elements_text(n -> 'pkvals') x);
      if cardinality(pkvals) > 0 then
        nodes := nodes || jsonb_build_array(jsonb_build_object('tab', c.child, 'delcol', c.fkcol, 'delvals', n -> 'pkvals',
                                            'pkcol', pk, 'pkvals', to_jsonb(pkvals), 'depth', (n ->> 'depth')::int + 1));
      end if;
    end loop;
  end loop;

  -- 2. Hapus dari yang paling dalam ke laporan; trigger "append-only" dimatikan sementara pada tabel terkait
  --    (DDL ikut transaksi: bila apa pun gagal atau ini simulasi, semuanya dibatalkan).
  select array_agg(distinct x ->> 'tab') into tabs from jsonb_array_elements(nodes) x;
  foreach t in array tabs loop
    execute format('alter table %s disable trigger user', t);
  end loop;
  for i in reverse jsonb_array_length(nodes) - 1 .. 0 loop
    n := nodes -> i;
    execute format('delete from %s where %I::text = any ($1)', n ->> 'tab', n ->> 'delcol')
       using (select array_agg(x) from jsonb_array_elements_text(n -> 'delvals') x);
    get diagnostics cnt = row_count;
    if cnt > 0 then summary := summary || (n ->> 'tab') || '=' || cnt || '; '; end if;
  end loop;
  foreach t in array tabs loop
    execute format('alter table %s enable trigger user', t);
  end loop;

  if v_dry then
    raise exception 'SIMULASI (tidak ada yang dihapus). Akan terhapus: %', summary;
  end if;
  raise notice 'TERHAPUS: %', summary;
end
$do$;

-- ========== LANGKAH 3: hapus berkas foto (lewat dashboard) ==========
-- Dashboard Supabase -> Storage -> bucket "evidence" -> buka folder bernama id laporan -> pilih berkas -> Delete.
-- (Daftar path ada di hasil query kedua pada langkah 1. Catat SEBELUM menjalankan langkah 2.)

-- ========== LANGKAH 4: periksa ==========
-- select count(*) from public.reports;   -- harus berkurang sesuai jumlah yang dihapus
-- select count(*) from pg_trigger where tgrelid::regclass::text like 'public.%' and tgenabled = 'D';  -- harus 0

#!/usr/bin/env bash
# Menjalankan seluruh pengujian database pada klaster PostgreSQL SEMENTARA (bukan Supabase asli).
# Langkah: stub -> migrasi (dua kali, uji idempoten) -> tes *.test.sql -> guard skema lama -> uji konkurensi audit.
# Butuh binary PostgreSQL 14+ (initdb, pg_ctl, psql, pgbench). Tidak menyentuh database lain.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MIG="$HERE/../migrations"
PGBIN="${PGBIN:-$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)}"
PORT="${PGPORT_TEST:-54329}"
DIR="$(mktemp -d /var/tmp/rof_pg.XXXXXX)"
PSQL=("$PGBIN/psql" -h "$DIR" -p "$PORT" -U postgres -X -q -v ON_ERROR_STOP=1)

as_pg() { if [ "$(id -u)" = 0 ]; then su postgres -c "$*"; else bash -c "$*"; fi; }

cleanup() {
  as_pg "$PGBIN/pg_ctl -D $DIR/data -m immediate stop" >/dev/null 2>&1 || true
  rm -rf "$DIR"
}
trap cleanup EXIT

chmod 755 "$DIR"; [ "$(id -u)" = 0 ] && chown postgres "$DIR"
as_pg "$PGBIN/initdb -D $DIR/data -U postgres -A trust >/dev/null"
as_pg "$PGBIN/pg_ctl -D $DIR/data -o '-p $PORT -k $DIR -c listen_addresses=' -l $DIR/log -w start >/dev/null"

newdb() {
  "$PGBIN/createdb" -h "$DIR" -p "$PORT" -U postgres "$1"
  "${PSQL[@]}" -d "$1" -f "$HERE/00_stubs.sql" -f "$HERE/01_helpers.sql"
}
apply_migrations() { for f in "$MIG"/*.sql; do PGOPTIONS="-c client_min_messages=warning" "${PSQL[@]}" -d "$1" -1 -f "$f"; done; }

echo "== 1. Migrasi pada DB kosong (putaran 1)"
newdb rof_test
apply_migrations rof_test
echo "== 2. Migrasi diulang (idempoten, putaran 2)"
apply_migrations rof_test

echo "== 3. Tes"
for t in "$HERE"/[1-9]*.test.sql; do
  echo "-- $(basename "$t")"
  set +e
  "${PSQL[@]}" -d rof_test -f "$t" >"$DIR/out.txt" 2>&1
  rc=$?
  set -e
  grep -E 'PASS|FAIL|RINGKASAN|ERROR' "$DIR/out.txt" || true
  [ "$rc" = 0 ] || { echo "!! $(basename "$t") GAGAL (kode $rc)"; exit 1; }
done

echo "== 4. Guard: skema lama terdeteksi, migrasi harus berhenti tanpa merusak data"
newdb rof_guard
"${PSQL[@]}" -d rof_guard -c "create table public.reports(id uuid primary key, story text); insert into public.reports values (gen_random_uuid(),'data lama');"
"${PSQL[@]}" -d rof_guard -1 -f "$MIG/0001_enums.sql"
if "${PSQL[@]}" -d rof_guard -1 -f "$MIG/0002_foundation.sql" 2>"$DIR/guard.err"; then
  echo "!! migrasi TIDAK berhenti pada skema lama"; exit 1
fi
grep -q "Migrasi dihentikan" "$DIR/guard.err" || { echo "!! pesan guard tidak ditemukan"; cat "$DIR/guard.err"; exit 1; }
[ "$("${PSQL[@]}" -d rof_guard -Atc "select count(*) from public.reports")" = 1 ] || { echo "!! data lama berubah"; exit 1; }
[ "$("${PSQL[@]}" -d rof_guard -Atc "select to_regclass('public.profiles') is null")" = t ] || { echo "!! migrasi parsial tertinggal"; exit 1; }
echo "PASS  guard skema lama: migrasi berhenti, data lama utuh, tidak ada sisa parsial"

echo "== 4b. Backfill: akun yang sudah ada sebelum migrasi mendapat profil"
newdb rof_backfill
"${PSQL[@]}" -d rof_backfill -c "insert into auth.users(id,email) values ('00000000-0000-0000-0000-0000000000f1','lama@example.test');"
apply_migrations rof_backfill
[ "$("${PSQL[@]}" -d rof_backfill -Atc "select count(*) from public.profiles where id='00000000-0000-0000-0000-0000000000f1'")" = 1 ] || { echo "!! backfill profil gagal"; exit 1; }
echo "PASS  backfill profil untuk akun lama"

echo "== 4c. Skrip maintenance/hapus_data_uji.sql (simulasi, hapus sebagian, hapus semua)"
DO_SQL="$(sed -n '/^do \$do\$/,/^\$do\$;/p' "$HERE/../maintenance/hapus_data_uji.sql")"
q() { "${PSQL[@]}" -d rof_test -Atc "$1"; }
cnt_all() { q "select (select count(*) from public.reports)||'/'||(select count(*) from public.report_histories)||'/'||(select count(*) from public.evidences)||'/'||(select count(*) from public.evidence_versions)||'/'||(select count(*) from public.verification_reviews)"; }
run_do() { printf '%s\n' "$DO_SQL" | sed "s/'{GANTI-ID-1,GANTI-ID-2}'/'{$1}'/; s/v_dry   boolean := true/v_dry   boolean := $2/" | "${PSQL[@]}" -d rof_test -f - 2>&1 || true; }
ALL_IDS="$(q "select string_agg(id::text, ',') from public.reports")"
SUB_ID="$(q "select id from public.reports where status in ('cancelled','draft','rejected') order by created_at limit 1")"
[ -n "$SUB_ID" ] || SUB_ID="$(q "select id from public.reports order by created_at limit 1")"
B_ALL="$(cnt_all)"; B_AUD="$(q 'select count(*) from public.audit_logs')"
OUT="$(run_do "$SUB_ID" true)"
echo "$OUT" | grep -q "SIMULASI" || { echo "!! simulasi tidak menghasilkan galat SIMULASI: $OUT"; exit 1; }
[ "$(cnt_all)" = "$B_ALL" ] || { echo "!! simulasi mengubah data"; exit 1; }
[ "$(q "select count(*) from pg_trigger where tgrelid::regclass::text like 'public.%' and tgenabled = 'D'")" = 0 ] || { echo "!! trigger tertinggal nonaktif setelah simulasi"; exit 1; }
echo "PASS  simulasi: melapor jumlah, data dan trigger tidak berubah"
OUT="$(run_do "$SUB_ID" false)"
echo "$OUT" | grep -q "TERHAPUS" || { echo "!! hapus sebagian gagal: $OUT"; exit 1; }
[ "$(q "select count(*) from public.reports where id = '$SUB_ID'")" = 0 ] || { echo "!! laporan terpilih masih ada"; exit 1; }
[ "$(q "select count(*) from public.reports")" = "$(( $(echo "$B_ALL" | cut -d/ -f1) - 1 ))" ] || { echo "!! laporan lain ikut terhapus"; exit 1; }
echo "PASS  hapus sebagian: hanya laporan terpilih (dan turunannya) yang hilang"
ALL_IDS="$(q "select string_agg(id::text, ',') from public.reports")"
OUT="$(run_do "$ALL_IDS" false)"
echo "$OUT" | grep -q "TERHAPUS" || { echo "!! hapus semua gagal: $OUT"; exit 1; }
[ "$(cnt_all)" = "0/0/0/0/0" ] || { echo "!! sisa data: $(cnt_all)"; exit 1; }
ORPH="$(q "select count(*) from public.report_histories h left join public.reports r on r.id = h.report_id where r.id is null")"
[ "$ORPH" = 0 ] || { echo "!! yatim"; exit 1; }
[ "$(q 'select count(*) from public.audit_logs')" -ge "$B_AUD" ] || { echo "!! audit_logs berkurang"; exit 1; }
[ "$(q "select count(*) from pg_trigger where tgrelid::regclass::text like 'public.%' and tgenabled = 'D'")" = 0 ] || { echo "!! trigger tertinggal nonaktif"; exit 1; }
echo "PASS  hapus semua: tabel turunan kosong, audit_logs tidak berkurang, semua trigger aktif kembali"
OUT="$(run_do "00000000-0000-0000-0000-00000000dead" false)"
echo "$OUT" | grep -q "tidak ditemukan" || { echo "!! id tak dikenal tidak ditolak: $OUT"; exit 1; }
echo "PASS  id yang tidak ada ditolak"

echo "== 5. Konkurensi audit: 8 klien x 60 transaksi, lalu rantai harus utuh"
cat > "$DIR/audit.pgb" <<'SQL'
select private.write_audit('bench.event', 'bench', '1', null, null, null);
SQL
"$PGBIN/pgbench" -h "$DIR" -p "$PORT" -U postgres -n -c 8 -j 4 -t 60 -f "$DIR/audit.pgb" rof_test >/dev/null
RES="$("${PSQL[@]}" -d rof_test -Atc "select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-0000000000a5',false) is not null; select ok||'/'||checked from (select * from public.verify_audit_chain()) v" 2>&1 | tail -1)"
echo "verify_audit_chain (sebagai admin uji): $RES"
case "$RES" in true/*) echo "PASS  rantai audit utuh setelah penulisan konkuren";; *) echo "!! rantai audit rusak/tidak terbaca"; exit 1;; esac

echo "== SELESAI: semua tahap lulus"

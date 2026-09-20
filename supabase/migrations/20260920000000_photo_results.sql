-- Photo delivery is independent of the desktop contact database.
-- Only the server's secret key may write to this private bucket.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('photo-results', 'photo-results', false, 6291456, array['image/jpeg'])
on conflict (id) do update set
  public = false,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

-- One fixed device is expected at the event. This DB counter is atomic across
-- Edge Function instances, unlike an in-memory rate limiter.
create table if not exists public.photo_upload_rate_limits (
  device_id text not null,
  window_start timestamptz not null,
  request_count integer not null check (request_count > 0),
  primary key (device_id, window_start)
);
alter table public.photo_upload_rate_limits enable row level security;
revoke all on public.photo_upload_rate_limits from anon, authenticated;

create or replace function public.consume_photo_upload_quota(p_device_id text)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
  accepted_count integer;
begin
  if p_device_id is null or length(p_device_id) > 64 then
    return false;
  end if;
  insert into public.photo_upload_rate_limits (device_id, window_start, request_count)
  values (p_device_id, date_trunc('minute', now()), 1)
  on conflict (device_id, window_start) do update
    set request_count = public.photo_upload_rate_limits.request_count + 1
    where public.photo_upload_rate_limits.request_count < 12
  returning request_count into accepted_count;
  return accepted_count is not null;
end;
$$;
revoke all on function public.consume_photo_upload_quota(text) from public, anon, authenticated;
grant execute on function public.consume_photo_upload_quota(text) to service_role;

-- Reading Storage metadata is safe here; object deletion happens only through
-- the Storage API in photo-cleanup. Hourly runs start at 47h so a healthy
-- schedule normally removes files before their 48h anniversary.
create or replace function public.list_expired_photo_results(p_limit integer default 100)
returns table(name text)
language sql
security definer
set search_path = ''
as $$
  select object.name
  from storage.objects as object
  where object.bucket_id = 'photo-results'
    and object.name ~ '^downloads/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}[.]jpg$'
    and object.created_at <= now() - interval '47 hours'
  order by object.created_at, object.name
  limit least(greatest(coalesce(p_limit, 100), 1), 1000);
$$;
revoke all on function public.list_expired_photo_results(integer) from public, anon, authenticated;
grant execute on function public.list_expired_photo_results(integer) to service_role;

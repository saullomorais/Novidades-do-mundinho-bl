-- Novidades do Mundinho BL: estrutura do painel administrativo
-- Execute no SQL Editor do Supabase.
create extension if not exists pgcrypto;

create table if not exists public.site_admins (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);
alter table public.site_admins enable row level security;
drop policy if exists "Admins can read own admin record" on public.site_admins;
create policy "Admins can read own admin record" on public.site_admins
 for select to authenticated using (user_id = auth.uid());

create table if not exists public.site_content (
 id uuid primary key default gen_random_uuid(),
 type text not null check (type in ('post','news','agenda')),
 title text not null,
 summary text,
 image_url text,
 source_url text,
 country text,
 category text,
 release_date date,
 platform text,
 status text not null default 'draft' check (status in ('draft','published')),
 created_by uuid references auth.users(id),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 published_at timestamptz
);
alter table public.site_content enable row level security;
drop policy if exists "Public can read published site content" on public.site_content;
create policy "Public can read published site content" on public.site_content
 for select to anon, authenticated using (status = 'published');
drop policy if exists "Admins can manage site content" on public.site_content;
create policy "Admins can manage site content" on public.site_content
 for all to authenticated
 using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

-- Configurações gerais do site: identidade, cores, textos e editorias visíveis.
create table if not exists public.site_settings (
  id text primary key check (id = 'main'),
  settings jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);
alter table public.site_settings enable row level security;
drop policy if exists "Public can read site settings" on public.site_settings;
create policy "Public can read site settings" on public.site_settings
 for select to anon, authenticated using (true);
drop policy if exists "Admins can manage site settings" on public.site_settings;
create policy "Admins can manage site settings" on public.site_settings
 for all to authenticated
 using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

grant select on public.site_settings to anon, authenticated;
grant insert, update, delete on public.site_settings to authenticated;

create table if not exists public.site_overrides (
 source_url text primary key,
 image_url text,
 title text,
 summary text,
 hidden boolean not null default false,
 updated_at timestamptz not null default now()
);
alter table public.site_overrides enable row level security;
drop policy if exists "Public can read editorial overrides" on public.site_overrides;
create policy "Public can read editorial overrides" on public.site_overrides
 for select to anon, authenticated using (true);
drop policy if exists "Admins can manage editorial overrides" on public.site_overrides;
create policy "Admins can manage editorial overrides" on public.site_overrides
 for all to authenticated
 using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

insert into storage.buckets (id,name,public,file_size_limit,allowed_mime_types)
values ('site-media','site-media',true,8388608,array['image/jpeg','image/png','image/webp','image/gif'])
on conflict (id) do update set public=true,file_size_limit=8388608,allowed_mime_types=excluded.allowed_mime_types;

drop policy if exists "Public can view site media" on storage.objects;
create policy "Public can view site media" on storage.objects for select to anon,authenticated using (bucket_id='site-media');
drop policy if exists "Admins can upload site media" on storage.objects;
create policy "Admins can upload site media" on storage.objects for insert to authenticated
 with check (bucket_id='site-media' and exists(select 1 from public.site_admins a where a.user_id=auth.uid()));
drop policy if exists "Admins can update site media" on storage.objects;
create policy "Admins can update site media" on storage.objects for update to authenticated
 using (bucket_id='site-media' and exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (bucket_id='site-media' and exists(select 1 from public.site_admins a where a.user_id=auth.uid()));
drop policy if exists "Admins can delete site media" on storage.objects;
create policy "Admins can delete site media" on storage.objects for delete to authenticated
 using (bucket_id='site-media' and exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

-- Depois de criar seu usuário em Authentication > Users, execute:
-- insert into public.site_admins(user_id)
-- select id from auth.users where email = 'SEU_EMAIL_AQUI'
-- on conflict (user_id) do nothing;

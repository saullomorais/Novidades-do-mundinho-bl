-- Permissões da área Premiação do Novidades do Mundinho BL
-- Execute no SQL Editor do Supabase do projeto.

create or replace function public.is_site_admin()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (select 1 from public.site_admins where user_id = auth.uid());
$$;

grant execute on function public.is_site_admin() to authenticated;

grant select, insert, update, delete on public.awards to authenticated;
grant select on public.awards to anon, authenticated;
grant select, insert, update, delete on public.award_categories to authenticated;
grant select on public.award_categories to anon, authenticated;
grant select, insert, update, delete on public.award_nominees to authenticated;
grant select on public.award_nominees to anon, authenticated;

alter table public.awards enable row level security;
alter table public.award_categories enable row level security;
alter table public.award_nominees enable row level security;

drop policy if exists "Public can read published awards" on public.awards;
create policy "Public can read published awards" on public.awards
for select to anon, authenticated using (status in ('open', 'closed'));

drop policy if exists "Site admins manage awards" on public.awards;
create policy "Site admins manage awards" on public.awards
for all to authenticated using (public.is_site_admin()) with check (public.is_site_admin());

drop policy if exists "Public can read categories of published awards" on public.award_categories;
create policy "Public can read categories of published awards" on public.award_categories
for select to anon, authenticated using (
  exists (select 1 from public.awards a where a.id = award_categories.award_id and a.status in ('open', 'closed'))
);

drop policy if exists "Site admins manage award categories" on public.award_categories;
create policy "Site admins manage award categories" on public.award_categories
for all to authenticated using (public.is_site_admin()) with check (public.is_site_admin());

drop policy if exists "Public can read nominees of published awards" on public.award_nominees;
create policy "Public can read nominees of published awards" on public.award_nominees
for select to anon, authenticated using (
  exists (
    select 1 from public.award_categories c
    join public.awards a on a.id = c.award_id
    where c.id = award_nominees.category_id and a.status in ('open', 'closed')
  )
);

drop policy if exists "Site admins manage award nominees" on public.award_nominees;
create policy "Site admins manage award nominees" on public.award_nominees
for all to authenticated using (public.is_site_admin()) with check (public.is_site_admin());

-- Configuração das ferramentas administrativas de Creators Brasil e Premiação
-- Execute este arquivo uma única vez no SQL Editor do Supabase. Pode ser reexecutado.

alter table public.site_content
  add column if not exists creator_handle text;

create table if not exists public.awards (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  edition text not null,
  description text,
  status text not null default 'draft' check (status in ('draft','open','closed')),
  starts_at timestamptz,
  ends_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.award_categories (
  id uuid primary key default gen_random_uuid(),
  award_id uuid not null references public.awards(id) on delete cascade,
  name text not null,
  description text,
  position integer not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists public.award_nominees (
  id uuid primary key default gen_random_uuid(),
  category_id uuid not null references public.award_categories(id) on delete cascade,
  name text not null,
  detail text,
  image_url text,
  position integer not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists public.award_votes (
  id uuid primary key default gen_random_uuid(),
  category_id uuid not null references public.award_categories(id) on delete cascade,
  nominee_id uuid not null references public.award_nominees(id) on delete cascade,
  voter_token text not null,
  created_at timestamptz not null default now(),
  constraint award_votes_one_per_category unique(category_id, voter_token)
);

alter table public.awards enable row level security;
alter table public.award_categories enable row level security;
alter table public.award_nominees enable row level security;
alter table public.award_votes enable row level security;

drop policy if exists "Public can read published awards" on public.awards;
create policy "Public can read published awards" on public.awards
 for select to anon, authenticated using (status in ('open','closed'));
drop policy if exists "Admins can manage awards" on public.awards;
create policy "Admins can manage awards" on public.awards
 for all to authenticated
 using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

drop policy if exists "Public can read published award categories" on public.award_categories;
create policy "Public can read published award categories" on public.award_categories
 for select to anon, authenticated using (
  exists(select 1 from public.awards a where a.id=award_id and a.status in ('open','closed'))
 );
drop policy if exists "Admins can manage award categories" on public.award_categories;
create policy "Admins can manage award categories" on public.award_categories
 for all to authenticated
 using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

drop policy if exists "Public can read published nominees" on public.award_nominees;
create policy "Public can read published nominees" on public.award_nominees
 for select to anon, authenticated using (
  exists(select 1 from public.award_categories c join public.awards a on a.id=c.award_id
         where c.id=category_id and a.status in ('open','closed'))
 );
drop policy if exists "Admins can manage nominees" on public.award_nominees;
create policy "Admins can manage nominees" on public.award_nominees
 for all to authenticated
 using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

grant select on public.awards, public.award_categories, public.award_nominees to anon, authenticated;
grant insert, update, delete on public.awards, public.award_categories, public.award_nominees to authenticated;

create or replace function public.get_award_results(p_award_id uuid)
returns table(nominee_id uuid, total_votes bigint)
language sql
security definer
set search_path = public
as $$
 select n.id, count(v.id)::bigint
 from public.award_nominees n
 join public.award_categories c on c.id=n.category_id
 left join public.award_votes v on v.nominee_id=n.id
 where c.award_id=p_award_id
 group by n.id;
$$;

create or replace function public.cast_award_vote(
 p_category_id uuid,
 p_nominee_id uuid,
 p_voter_token text
)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare
 v_open boolean;
begin
 if p_voter_token is null or length(p_voter_token) < 16 or length(p_voter_token) > 200 then
  raise exception 'Identificador de votação inválido.';
 end if;

 select exists(
  select 1 from public.award_categories c
  join public.awards a on a.id=c.award_id
  where c.id=p_category_id and a.status='open'
 ) into v_open;
 if not v_open then
  raise exception 'Esta votação não está aberta.';
 end if;

 if not exists(select 1 from public.award_nominees n
               where n.id=p_nominee_id and n.category_id=p_category_id) then
  raise exception 'Indicado inválido para esta categoria.';
 end if;

 insert into public.award_votes(category_id,nominee_id,voter_token)
 values(p_category_id,p_nominee_id,p_voter_token)
 on conflict(category_id,voter_token) do nothing;

 return found;
end;
$$;

grant execute on function public.get_award_results(uuid) to anon, authenticated;
grant execute on function public.cast_award_vote(uuid,uuid,text) to anon, authenticated;

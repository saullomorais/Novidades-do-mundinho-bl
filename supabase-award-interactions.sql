-- Interações públicas nas publicações da Premiação
-- Execute este arquivo no SQL Editor do Supabase.

create table if not exists public.award_post_comments (
  id uuid primary key default gen_random_uuid(),
  nominee_id uuid not null references public.award_nominees(id) on delete cascade,
  author_name text not null check (char_length(author_name) between 2 and 40),
  body text not null check (char_length(body) between 1 and 1200),
  voter_token text not null,
  is_hidden boolean not null default false,
  created_at timestamptz not null default now()
);
create index if not exists award_post_comments_nominee_created_idx
  on public.award_post_comments(nominee_id, created_at desc);

create table if not exists public.award_post_likes (
  id uuid primary key default gen_random_uuid(),
  nominee_id uuid not null references public.award_nominees(id) on delete cascade,
  voter_token text not null,
  created_at timestamptz not null default now(),
  constraint award_post_likes_one_per_visitor unique(nominee_id, voter_token)
);
create index if not exists award_post_likes_nominee_idx
  on public.award_post_likes(nominee_id);

alter table public.award_post_comments enable row level security;
alter table public.award_post_likes enable row level security;
revoke all on public.award_post_comments from anon, authenticated;
revoke all on public.award_post_likes from anon, authenticated;

create or replace function public.get_award_post_comments(p_nominee_id uuid)
returns table(id uuid, author_name text, body text, created_at timestamptz)
language sql security definer set search_path=public as $$
  select c.id,c.author_name,c.body,c.created_at
  from public.award_post_comments c
  join public.award_nominees n on n.id=c.nominee_id
  join public.award_categories cat on cat.id=n.category_id
  join public.awards a on a.id=cat.award_id
  where c.nominee_id=p_nominee_id and not c.is_hidden
    and a.status in ('open','closed')
  order by c.created_at desc limit 100;
$$;

create or replace function public.post_award_post_comment(
  p_nominee_id uuid, p_author_name text, p_body text, p_voter_token text
) returns uuid language plpgsql security definer set search_path=public as $$
declare v_id uuid; v_name text; v_body text;
begin
  v_name:=btrim(coalesce(p_author_name,'')); v_body:=btrim(coalesce(p_body,''));
  if char_length(v_name)<2 or char_length(v_name)>40 then
    raise exception 'O apelido precisa ter entre 2 e 40 caracteres.';
  end if;
  if char_length(v_body)<1 or char_length(v_body)>1200 then
    raise exception 'O comentário precisa ter até 1200 caracteres.';
  end if;
  if p_voter_token is null or char_length(p_voter_token)<16 or char_length(p_voter_token)>200 then
    raise exception 'Identificador inválido. Atualize a página e tente novamente.';
  end if;
  if not exists (
    select 1 from public.award_nominees n
    join public.award_categories cat on cat.id=n.category_id
    join public.awards a on a.id=cat.award_id
    where n.id=p_nominee_id and a.status in ('open','closed')
  ) then raise exception 'Esta publicação não está disponível para comentários.'; end if;
  if exists(select 1 from public.award_post_comments c
    where c.voter_token=p_voter_token and c.created_at>now()-interval '30 seconds') then
    raise exception 'Espere 30 segundos antes de comentar novamente.';
  end if;
  insert into public.award_post_comments(nominee_id,author_name,body,voter_token)
  values(p_nominee_id,v_name,v_body,p_voter_token) returning id into v_id;
  return v_id;
end;
$$;

create or replace function public.toggle_award_post_like(p_nominee_id uuid,p_voter_token text)
returns table(liked boolean,total_likes bigint)
language plpgsql security definer set search_path=public as $$
declare v_liked boolean;
begin
  if p_voter_token is null or char_length(p_voter_token)<16 or char_length(p_voter_token)>200 then
    raise exception 'Identificador inválido. Atualize a página e tente novamente.';
  end if;
  if not exists (
    select 1 from public.award_nominees n
    join public.award_categories cat on cat.id=n.category_id
    join public.awards a on a.id=cat.award_id
    where n.id=p_nominee_id and a.status in ('open','closed')
  ) then raise exception 'Esta publicação não está disponível.'; end if;
  delete from public.award_post_likes
    where nominee_id=p_nominee_id and voter_token=p_voter_token;
  if found then v_liked:=false;
  else
    insert into public.award_post_likes(nominee_id,voter_token) values(p_nominee_id,p_voter_token)
    on conflict(nominee_id,voter_token) do nothing;
    v_liked:=true;
  end if;
  return query select v_liked,count(*) from public.award_post_likes where nominee_id=p_nominee_id;
end;
$$;

create or replace function public.get_award_post_like_state(p_nominee_id uuid,p_voter_token text)
returns table(liked boolean,total_likes bigint)
language sql security definer set search_path=public as $$
  select exists(select 1 from public.award_post_likes l
    where l.nominee_id=p_nominee_id and l.voter_token=p_voter_token),
    (select count(*) from public.award_post_likes l where l.nominee_id=p_nominee_id);
$$;

revoke all on function public.get_award_post_comments(uuid) from public;
revoke all on function public.post_award_post_comment(uuid,text,text,text) from public;
revoke all on function public.toggle_award_post_like(uuid,text) from public;
revoke all on function public.get_award_post_like_state(uuid,text) from public;
grant execute on function public.get_award_post_comments(uuid) to anon,authenticated;
grant execute on function public.post_award_post_comment(uuid,text,text,text) to anon,authenticated;
grant execute on function public.toggle_award_post_like(uuid,text) to anon,authenticated;
grant execute on function public.get_award_post_like_state(uuid,text) to anon,authenticated;
notify pgrst,'reload schema';

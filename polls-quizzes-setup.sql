-- Enquetes e quizzes do Novidades do Mundinho BL
-- Execute uma vez no SQL Editor do Supabase. Pode ser reexecutado.

create table if not exists public.site_polls (
 id uuid primary key default gen_random_uuid(),
 title text not null,
 question text not null,
 description text,
 image_url text,
 options jsonb not null default '[]'::jsonb,
 status text not null default 'draft' check (status in ('draft','published','closed')),
 starts_at timestamptz,
 ends_at timestamptz,
 created_by uuid references auth.users(id),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);

create table if not exists public.site_poll_votes (
 id uuid primary key default gen_random_uuid(),
 poll_id uuid not null references public.site_polls(id) on delete cascade,
 option_id text not null,
 voter_token text not null,
 created_at timestamptz not null default now(),
 constraint site_poll_one_vote unique(poll_id,voter_token)
);

create table if not exists public.site_quizzes (
 id uuid primary key default gen_random_uuid(),
 title text not null,
 description text,
 image_url text,
 questions jsonb not null default '[]'::jsonb,
 status text not null default 'draft' check (status in ('draft','published','closed')),
 created_by uuid references auth.users(id),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);

create table if not exists public.site_quiz_attempts (
 id uuid primary key default gen_random_uuid(),
 quiz_id uuid not null references public.site_quizzes(id) on delete cascade,
 answers jsonb not null default '[]'::jsonb,
 score integer not null default 0,
 total integer not null default 0,
 voter_token text,
 created_at timestamptz not null default now()
);

alter table public.site_polls enable row level security;
alter table public.site_poll_votes enable row level security;
alter table public.site_quizzes enable row level security;
alter table public.site_quiz_attempts enable row level security;

drop policy if exists "Public can read published polls" on public.site_polls;
create policy "Public can read published polls" on public.site_polls
 for select to anon, authenticated using (status='published' and (starts_at is null or starts_at<=now()) and (ends_at is null or ends_at>=now()));
drop policy if exists "Admins manage polls" on public.site_polls;
create policy "Admins manage polls" on public.site_polls
 for all to authenticated using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

drop policy if exists "Admins manage poll votes" on public.site_poll_votes;
create policy "Admins manage poll votes" on public.site_poll_votes
 for all to authenticated using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

drop policy if exists "Admins manage quizzes" on public.site_quizzes;
create policy "Admins manage quizzes" on public.site_quizzes
 for all to authenticated using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

drop policy if exists "Admins manage quiz attempts" on public.site_quiz_attempts;
create policy "Admins manage quiz attempts" on public.site_quiz_attempts
 for all to authenticated using (exists(select 1 from public.site_admins a where a.user_id=auth.uid()))
 with check (exists(select 1 from public.site_admins a where a.user_id=auth.uid()));

grant select on public.site_polls to anon, authenticated;
grant select,insert,update,delete on public.site_polls, public.site_poll_votes, public.site_quizzes, public.site_quiz_attempts to authenticated;

create or replace function public.get_site_poll_results(p_poll_id uuid)
returns table(option_id text, total_votes bigint)
language sql security definer set search_path=public
as $$
 select v.option_id, count(*)::bigint
 from public.site_poll_votes v
 join public.site_polls p on p.id=v.poll_id
 where v.poll_id=p_poll_id and p.status in ('published','closed')
 group by v.option_id;
$$;

create or replace function public.cast_site_poll_vote(p_poll_id uuid,p_option_id text,p_voter_token text)
returns boolean
language plpgsql security definer set search_path=public
as $$
declare v_options jsonb;
begin
 if p_voter_token is null or length(p_voter_token)<16 or length(p_voter_token)>200 then
  raise exception 'Identificador de voto inválido.';
 end if;
 select options into v_options from public.site_polls
 where id=p_poll_id and status='published'
 and (starts_at is null or starts_at<=now()) and (ends_at is null or ends_at>=now());
 if v_options is null then raise exception 'Esta enquete não está aberta.'; end if;
 if not exists(select 1 from jsonb_array_elements(v_options) o where o->>'id'=p_option_id) then
  raise exception 'Opção inválida para esta enquete.';
 end if;
 insert into public.site_poll_votes(poll_id,option_id,voter_token)
 values(p_poll_id,p_option_id,p_voter_token)
 on conflict(poll_id,voter_token) do nothing;
 if not found then raise exception 'Você já votou nesta enquete.'; end if;
 return true;
end;
$$;

create or replace function public.get_site_quizzes()
returns table(id uuid,title text,description text,image_url text,questions jsonb)
language sql security definer set search_path=public
as $$
 select q.id,q.title,q.description,q.image_url,
  coalesce((select jsonb_agg(jsonb_build_object(
   'question',item->>'question',
   'options',item->'options',
   'explanation',item->>'explanation'
  ) order by ord)
  from jsonb_array_elements(q.questions) with ordinality as x(item,ord)), '[]'::jsonb)
 from public.site_quizzes q where q.status='published';
$$;

create or replace function public.submit_site_quiz(p_quiz_id uuid,p_answers jsonb,p_voter_token text)
returns table(score integer,total integer,feedback jsonb)
language plpgsql security definer set search_path=public
as $$
declare v_questions jsonb; v_item jsonb; v_answer jsonb; v_score integer:=0; v_total integer:=0; v_feedback jsonb:='[]'::jsonb; v_index integer:=0; v_correct integer;
begin
 select questions into v_questions from public.site_quizzes where id=p_quiz_id and status='published';
 if v_questions is null then raise exception 'Este quiz não está disponível.'; end if;
 if jsonb_typeof(p_answers)<>'array' then raise exception 'Respostas inválidas.'; end if;
 for v_item in select value from jsonb_array_elements(v_questions) loop
  v_answer:=p_answers->v_index;
  v_correct:=coalesce((v_item->>'correctIndex')::integer,-1);
  if v_answer is not null and (v_answer->>'choiceIndex') ~ '^[0-9]+$' and (v_answer->>'choiceIndex')::integer=v_correct then
   v_score:=v_score+1;
  end if;
  v_feedback:=v_feedback||jsonb_build_array(jsonb_build_object(
   'correct',v_correct,
   'explanation',coalesce(v_item->>'explanation','')
  ));
  v_total:=v_total+1;
  v_index:=v_index+1;
 end loop;
 insert into public.site_quiz_attempts(quiz_id,answers,score,total,voter_token)
 values(p_quiz_id,p_answers,v_score,v_total,p_voter_token);
 return query select v_score,v_total,v_feedback;
end;
$$;

grant execute on function public.get_site_poll_results(uuid) to anon,authenticated;
grant execute on function public.cast_site_poll_vote(uuid,text,text) to anon,authenticated;
grant execute on function public.get_site_quizzes() to anon,authenticated;
grant execute on function public.submit_site_quiz(uuid,jsonb,text) to anon,authenticated;

notify pgrst, 'reload schema';

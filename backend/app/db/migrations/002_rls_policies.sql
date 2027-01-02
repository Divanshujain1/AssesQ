-- Owner: P1. Supabase clients never receive grading_vault rows.
alter table users enable row level security; alter table courses enable row level security;
alter table enrolments enable row level security; alter table assignments enable row level security;
alter table submissions enable row level security; alter table grading_vault enable row level security;

create or replace function app_current_user_id() returns uuid language sql stable as $$ select auth.uid() $$;
create or replace function app_is_faculty_of(p_course uuid) returns boolean language sql stable as $$ select exists(select 1 from courses c where c.id=p_course and c.owner_id=auth.uid()) $$;
create policy courses_same_institution on courses for select using (institution_id = (select institution_id from users where id=auth.uid()));
create policy enrolments_course_scope on enrolments for select using (student_id=auth.uid() or app_is_faculty_of(course_id));
create policy assignments_course_scope on assignments for select using (exists(select 1 from courses c where c.id=course_id and c.institution_id=(select institution_id from users where id=auth.uid())));
create policy submissions_peer_isolation on submissions for select using (student_id=auth.uid() or app_is_faculty_of(assignment_id));
create policy grading_vault_no_client_select on grading_vault for select using (false);
revoke all on grading_vault from anon, authenticated;


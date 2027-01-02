-- Safe synthetic data is intentionally optional and uses deterministic UUIDs.
insert into users(id, email, role, institution_id) values
('00000000-0000-0000-0000-000000000001','faculty@example.invalid','faculty','00000000-0000-0000-0000-000000000010'),
('00000000-0000-0000-0000-000000000002','student1@example.invalid','student','00000000-0000-0000-0000-000000000010'),
('00000000-0000-0000-0000-000000000003','student2@example.invalid','student','00000000-0000-0000-0000-000000000010')
on conflict (id) do nothing;
insert into courses(id, institution_id, owner_id, code, name) values
('00000000-0000-0000-0000-000000000020','00000000-0000-0000-0000-000000000010','00000000-0000-0000-0000-000000000001','DEMO-101','Synthetic Demo Course') on conflict (id) do nothing;
insert into enrolments(course_id, student_id) values
('00000000-0000-0000-0000-000000000020','00000000-0000-0000-0000-000000000002'),
('00000000-0000-0000-0000-000000000020','00000000-0000-0000-0000-000000000003') on conflict do nothing;


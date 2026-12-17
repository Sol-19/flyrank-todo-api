-- Stage 4: queries run by hand against tasks.db in DB Browser for SQLite (Execute SQL tab).
-- Starting point: the three seeded tasks, with task 1 marked done through PUT /tasks/1.

SELECT * FROM tasks;
-- 3 rows: (1, Buy milk, 1), (2, Read the SQLite docs, 0), (3, Push week 3 to GitHub, 0)

SELECT * FROM tasks WHERE done = 1;
-- 1 row: (1, Buy milk, 1) - only the completed task

SELECT COUNT(*) FROM tasks;
-- 3

UPDATE tasks SET done = 1;
-- 3 rows affected - GET /tasks right after shows every task as "done": true, no restart needed

DELETE FROM tasks WHERE done = 1;
-- 3 rows affected - GET /tasks now returns [] because the API reads the same file

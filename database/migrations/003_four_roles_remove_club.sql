-- SportSync: replace Team with Coach and remove club profile data.
-- BACK UP sportsync_v2 before running this migration.
-- Review Team accounts before running: this migration converts legacy Team
-- login rows to Student so their user IDs, passwords and booking history survive.
-- Export users.club_name first if you need an archival copy.

USE sportsync_v2;

START TRANSACTION;

-- Map legacy Team logins to Student before removing Team from the ENUM.
UPDATE users
SET user_role = 'Student'
WHERE user_role = 'Team';

COMMIT;

-- MySQL DDL implicitly commits. Run only after the backup and the Team review.
ALTER TABLE users
  MODIFY COLUMN user_role
    ENUM('Student', 'Coach', 'Faculty', 'Administrator')
    NOT NULL;

-- Club data is explicitly retired from the application.
ALTER TABLE users
  DROP COLUMN club_name;

-- Verify the final four-role set and confirm that club_name is gone.
SHOW COLUMNS FROM users LIKE 'user_role';
SHOW COLUMNS FROM users LIKE 'club_name';
SELECT user_role, COUNT(*) AS account_count
FROM users
GROUP BY user_role
ORDER BY user_role;

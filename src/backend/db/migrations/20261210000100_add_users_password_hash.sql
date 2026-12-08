-- migrate:up
-- Salted password hash written by the application (scrypt, see app/security.py). The plain password
-- is never stored. NULL means the account has no password and cannot sign in with one.
ALTER TABLE users ADD COLUMN password_hash TEXT;

-- migrate:down
ALTER TABLE users DROP COLUMN password_hash;

-- Run once as the postgres superuser on the server:
--   sudo -u postgres psql -v pw="'CHOOSE_PASSWORD'" -f deploy/create-dev-db.sql
CREATE ROLE lucknow_dev LOGIN PASSWORD :pw;
CREATE DATABASE lucknow_events_dev OWNER lucknow_dev;

-- Runs once, when the Postgres volume is first created.
-- One server, two databases: "atlas" for the app, "langfuse" for Langfuse.
CREATE DATABASE atlas;
CREATE DATABASE langfuse;

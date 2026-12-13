\getenv reader_password READER_PASSWORD
CREATE ROLE dashboard LOGIN PASSWORD :'reader_password';

CREATE TABLE activity (
    steam_id text NOT NULL,
    player text NOT NULL,
    status text NOT NULL,
    game_id text,
    game text,
    started_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL,
    PRIMARY KEY (steam_id, started_at),
    CHECK (ends_at > started_at)
);
CREATE INDEX activity_end ON activity (ends_at);

CREATE VIEW timeline AS
SELECT steam_id, player, status, game_id, game, started_at,
       least(ends_at, now()) AS ended_at,
       extract(epoch FROM least(ends_at, now()) - started_at) AS seconds
FROM activity WHERE started_at < now();
GRANT SELECT ON timeline TO dashboard;
\getenv tracker_password TRACKER_PASSWORD
CREATE ROLE tracker LOGIN PASSWORD :'tracker_password';
GRANT SELECT, INSERT, UPDATE ON activity TO tracker;

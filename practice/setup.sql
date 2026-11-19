CREATE TABLE requests (id INTEGER PRIMARY KEY, team TEXT, created_at TEXT, latency_ms INTEGER, success INTEGER, cost REAL);
INSERT INTO requests VALUES
(1,'support','2026-10-01',100,1,0.01),
(2,'support','2026-10-01',300,0,0.03),
(3,'hr','2026-10-01',200,1,0.02),
(4,'hr','2026-10-02',400,1,0.04),
(5,'support','2026-10-02',200,1,0.02),
(6,'hr','2026-10-02',600,0,0.06);

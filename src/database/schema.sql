PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS data_versions(
 id INTEGER PRIMARY KEY,source TEXT NOT NULL,patch_version TEXT NOT NULL,region TEXT NOT NULL,
 sample_scope TEXT NOT NULL,updated_at TEXT NOT NULL,completeness TEXT NOT NULL,authorization TEXT NOT NULL,
 is_demo INTEGER NOT NULL CHECK(is_demo IN(0,1)),
 UNIQUE(source,patch_version,region,sample_scope,updated_at,is_demo));
CREATE TABLE IF NOT EXISTS champions(
 version_id INTEGER REFERENCES data_versions(id),champion_id TEXT,name TEXT NOT NULL,title TEXT,aliases TEXT,roles TEXT,tags TEXT,icon_path TEXT,
 PRIMARY KEY(version_id,champion_id),UNIQUE(version_id,name)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS augments(
 version_id INTEGER REFERENCES data_versions(id),augment_id TEXT,name TEXT NOT NULL,description TEXT,rarity TEXT,tags TEXT,icon_path TEXT,patch_version TEXT,is_active INTEGER,
 PRIMARY KEY(version_id,augment_id),UNIQUE(version_id,name)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS champion_stats(
 version_id INTEGER,champion_id TEXT,stage INTEGER,win_rate REAL NOT NULL CHECK(win_rate BETWEEN 0 AND 1),pick_rate REAL,game_count INTEGER,
 patch_version TEXT,region TEXT,sample_scope TEXT,source TEXT,updated_at TEXT,
 PRIMARY KEY(version_id,champion_id,stage),FOREIGN KEY(version_id,champion_id) REFERENCES champions) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS augment_stats(
 version_id INTEGER,champion_id TEXT,stage INTEGER,augment_id TEXT,win_rate REAL NOT NULL CHECK(win_rate BETWEEN 0 AND 1),pick_rate REAL CHECK(pick_rate BETWEEN 0 AND 1),game_count INTEGER CHECK(game_count>0),
 patch_version TEXT,region TEXT,sample_scope TEXT,source TEXT,updated_at TEXT,
 PRIMARY KEY(version_id,champion_id,stage,augment_id),FOREIGN KEY(version_id,champion_id,stage) REFERENCES champion_stats,FOREIGN KEY(version_id,augment_id) REFERENCES augments) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS by_augment ON augment_stats(version_id,augment_id,stage);
CREATE TABLE IF NOT EXISTS augment_synergies(
 version_id INTEGER,champion_id TEXT,augment_a_id TEXT,augment_b_id TEXT,patch_version TEXT,stage INTEGER,selection_order TEXT,synergy_score REAL,win_rate REAL,game_count INTEGER,synergy_description TEXT,source TEXT,
 PRIMARY KEY(version_id,champion_id,stage,augment_a_id,augment_b_id,selection_order),FOREIGN KEY(version_id,champion_id) REFERENCES champions,FOREIGN KEY(version_id,augment_a_id) REFERENCES augments,FOREIGN KEY(version_id,augment_b_id) REFERENCES augments) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS learned_names(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, confirmed INTEGER NOT NULL DEFAULT 0 CHECK(confirmed IN(0,1)));
CREATE TABLE IF NOT EXISTS learned_aliases(
 token TEXT PRIMARY KEY, entry INTEGER NOT NULL REFERENCES learned_names ON DELETE CASCADE) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS learned_by_entry ON learned_aliases(entry);
CREATE TABLE IF NOT EXISTS sightings(
 entry INTEGER REFERENCES learned_names ON DELETE CASCADE, fingerprint BLOB NOT NULL,
 observed TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, source TEXT NOT NULL, confidence REAL NOT NULL,
 PRIMARY KEY(entry,fingerprint)) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS card_text(
 entry INTEGER PRIMARY KEY REFERENCES learned_names ON DELETE CASCADE,
 rarity TEXT, tags TEXT, effect TEXT, quality REAL NOT NULL);

CREATE TABLE IF NOT EXISTS equipment_builds(
 version_id INTEGER REFERENCES data_versions(id) ON DELETE CASCADE, champion_id TEXT,
 builds TEXT, weapons TEXT, PRIMARY KEY(version_id,champion_id));

-- Ids are 16 bytes, big endian. Places and assets are the text that tl-ledger defines.
CREATE TABLE tx (
    seq INTEGER PRIMARY KEY,
    id BLOB NOT NULL UNIQUE
) STRICT;

CREATE TABLE entry (
    seq INTEGER NOT NULL,
    n INTEGER NOT NULL,
    owner BLOB NOT NULL,
    place TEXT NOT NULL,
    asset TEXT NOT NULL,
    amount INTEGER NOT NULL,
    PRIMARY KEY (seq, n)
) STRICT, WITHOUT ROWID;

CREATE INDEX entry_owner ON entry (owner, seq);

CREATE TABLE balance (
    owner BLOB NOT NULL,
    place TEXT NOT NULL,
    asset TEXT NOT NULL,
    amount INTEGER NOT NULL,
    PRIMARY KEY (owner, place, asset)
) STRICT, WITHOUT ROWID;

CREATE TABLE record (
    kind TEXT NOT NULL,
    key TEXT NOT NULL,
    value BLOB NOT NULL,
    PRIMARY KEY (kind, key)
) STRICT;

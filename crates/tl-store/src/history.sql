-- Old changes give up their entries for daily totals. Their ids stay, so nothing can be paid twice.
-- `digest` stands in for entries that are gone, to tell a repeat from a different change.
ALTER TABLE tx ADD COLUMN digest BLOB;

-- The first change of each day, days counted from 1970. Changes before the first row belong to it.
CREATE TABLE day (
    day INTEGER PRIMARY KEY,
    seq INTEGER NOT NULL
) STRICT;

-- What came to and went from an owner in changes that gave up their entries.
CREATE TABLE day_total (
    owner BLOB NOT NULL,
    day INTEGER NOT NULL,
    what TEXT NOT NULL,
    came INTEGER NOT NULL,
    went INTEGER NOT NULL,
    changes INTEGER NOT NULL,
    PRIMARY KEY (owner, day, what)
) STRICT, WITHOUT ROWID;

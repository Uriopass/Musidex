import os
import struct
import sqlite3 as sqlite
import sys
import traceback

import musicnn

conn = sqlite.connect(os.environ.get("DB_LOCATION", "storage/db.db"), timeout=30)

conn.execute("PRAGMA foreign_keys = ON;")
conn.commit()


def has_embedding(id):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(1) FROM tags WHERE music_id=? AND key='full_embedding';", (id,))
    return cur.fetchone()[0] == 1


def is_too_long(id):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(1) FROM tags WHERE music_id=? AND key='duration' AND integer>30*60;", (id,))
    return cur.fetchone()[0] == 1


def vecToBlob(v):
    # native-endian float32, what the daemon reads back (f32::from_ne_bytes)
    return b"".join(struct.pack("f", val) for val in v)


names = []
ids = []

for tag in conn.execute("SELECT * FROM tags WHERE key='local_mp3';"):
    id = tag[0]
    value = tag[2]
    if has_embedding(id):
        continue
    if is_too_long(id):
        continue
    names.append("storage/" + str(value))
    ids.append(id)

for id, name in zip(ids, names):
    try:
        blob = vecToBlob(musicnn.embed(name))
    except Exception:
        # Mark the song as done with no vector, otherwise one undecodable file makes the
        # daemon relaunch this script (and TensorFlow) every few seconds forever.
        print("failed computing embedding for", id, name, file=sys.stderr)
        traceback.print_exc()
        blob = None

    print("inserting embedding for", id, name)
    conn.execute("INSERT INTO tags (music_id, key, vector) VALUES (?, 'full_embedding', ?);", (id, blob))
    conn.commit()

conn.close()
